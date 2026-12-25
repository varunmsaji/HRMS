#!/usr/bin/env python3
"""Email an HRMS operations alert. Standard library only, so it runs on the VPS host itself.

Two callers:
  * infra/monitoring/hrms_monitor.sh pipes its JSON report on stdin (HRMS_ALERT_COMMAND) when a check
    fails, and once more when everything passes again. One mail per run, saying what is new: each
    distinct error (event, type, page) is remembered on its own, so a second bug is mailed although the
    first is still being reported. The same one is repeated only after ALERT_REPEAT_HOURS. A condition
    that ends (a container is back) is mailed as recovered; a one-off error is not, because "no new error
    for 7 minutes" does not mean it is fixed. At most ALERT_MAX_PER_HOUR mails go out: what is over the
    limit is kept for the next mail (exit code 75), except a critical check that has just started to fail.
  * systemd's hrms-alert@.service pipes a unit's recent journal with --subject when that unit fails
    (e.g. the backup). Always sent.

Configuration: /etc/hrms-alerts/smtp.env (root, 600), KEY=VALUE lines:
  ALERT_SMTP_HOST=smtp.gmail.com  ALERT_SMTP_PORT=587  ALERT_SMTP_USER=<gmail address>
  ALERT_SMTP_PASSWORD=<Google app password>  ALERT_TO=<recipient>  ALERT_REPEAT_HOURS=6
  ALERT_MAX_PER_HOUR=6
Docs: docs/deployment/BACKUPS_GOOGLE_DRIVE.md ("Alerts").
"""

from __future__ import annotations  # the host may have an older Python than the app

import argparse
import json
import os
import re
import smtplib
import socket
import sys
import time
from email.message import EmailMessage
from pathlib import Path
from typing import NamedTuple

CONFIG = Path(os.environ.get("HRMS_ALERT_CONFIG", "/etc/hrms-alerts/smtp.env"))
STATE = Path(os.environ.get("HRMS_ALERT_STATE", "/var/lib/hrms-alerts/last-monitor-alert.json"))


def load_config() -> dict[str, str]:
    cfg: dict[str, str] = {}
    for line in CONFIG.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            cfg[key.strip()] = value.strip().strip('"').strip("'")
    for key in ("ALERT_SMTP_USER", "ALERT_SMTP_PASSWORD", "ALERT_TO"):
        if not cfg.get(key):
            raise SystemExit(f"{CONFIG}: {key} is not set")
    return cfg


HOUR = 3600.0
DEFERRED = 75  # EX_TEMPFAIL: something is still to be mailed, call again on the next run
MAX_SHOWN = 5
MAX_HELD = 50
#: Crash reports are accepted without a login, so their text must not decide who is mailed.
UNTRUSTED_CHECKS = {"client_crashes"}


class Plan(NamedTuple):
    """`state` is to be saved once the mail (if any) was accepted; `subject` is None for no mail.
    `retry` is saved before sending: by the next run a one-off error has left the log window, so a
    mail that was not accepted must be remembered here or it is lost."""

    subject: str | None
    body: str
    state: dict
    deferred: bool
    retry: dict


def _clean(value: object) -> str:
    """Log values are data: no line breaks, no links, nothing long."""
    return re.sub(r"[^A-Za-z0-9_.:/{}$ -]", "?", str(value)).replace("://", ":/ /")[:160]


def _describe(example: dict) -> str:
    text = f"{_clean(example.get('error') or example.get('event', '?'))}"
    if example.get("where"):
        text += f" on {_clean(example['where'])}"
    text += f" ({_clean(example.get('service', '?'))}, {_clean(example.get('event', '?'))})"
    if example.get("count", 1) > 1:
        text += f", {int(example['count'])} times"
    if example.get("reference"):
        text += f", reference {_clean(example['reference'])}"
    return text


def _signals(report: dict) -> list[tuple[str, str, str, bool, str]]:
    """What is wrong now, as (key, check, severity, is a lasting condition, description)."""
    examples: dict[str, list[dict]] = {}
    for example in report.get("examples") or []:
        examples.setdefault(example.get("check", "?"), []).append(example)
    signals: dict[str, tuple[str, str, str, bool, str]] = {}
    for check in report.get("checks", []):
        if check.get("ok"):
            continue
        name = _clean(check.get("name", "?"))
        severity = check.get("severity", "high")
        numbers = f"{name}: {_clean(check.get('value'))} (limit {_clean(check.get('threshold'))})"
        found = examples.get(name, [])
        if name in UNTRUSTED_CHECKS or not found:
            lines = [numbers, *(f"      {_describe(e)}" for e in found[:MAX_SHOWN])]
            lasting = check.get("kind", "state") == "state" and not found
            signals.setdefault(name, (name, name, severity, lasting, "\n".join(lines)))
            continue
        for example in found:
            key = "|".join(str(example.get(k)) for k in ("service", "event", "error", "where"))
            signals.setdefault(key, (key, name, severity, False, _describe(example)))
    return list(signals.values())


def _numbers(value: object) -> dict[str, float]:
    items = value.items() if isinstance(value, dict) else ()
    return {k: float(v) for k, v in items if isinstance(v, (int, float))}


def plan_mail(report: dict, state: dict, *, now: float, repeat_hours: float, max_per_hour: int) -> Plan:
    """Decides whether this run sends a mail. Pure: reads and writes nothing."""
    told = {k: t for k, t in _numbers(state.get("signals")).items() if now - t < repeat_hours * HOUR}
    open_checks = _numbers(state.get("open"))
    raw_sent, raw_held = state.get("sent"), state.get("held")
    sent = [t for t in raw_sent if now - t < HOUR] if isinstance(raw_sent, list) else []
    held: dict[str, dict] = dict(raw_held) if isinstance(raw_held, dict) else {}

    signals = _signals(report)
    lasting_now = {key for key, _check, _severity, lasting, _text in signals if lasting}
    recovered = sorted(set(open_checks) - lasting_now)
    for name in recovered:
        told.pop(name, None)  # failing again later is news
    new = [s for s in signals if s[0] not in told]
    for key, check, severity, lasting, text in new:
        if key in held or len(held) < MAX_HELD:
            held[key] = {"check": check, "severity": severity, "lasting": lasting, "text": text}

    urgent = any(severity == "critical" and check not in _recent(state, now) for _k, check, severity, _l, _t in new)
    keep = {"signals": told, "open": open_checks, "sent": sent, "checks": _recent(state, now)}
    if not held and not recovered:
        return Plan(None, "", {**keep, "held": {}}, False, {})
    if len(sent) >= max_per_hour and not urgent:
        return Plan(None, "", {**keep, "held": held}, True, {})

    retry = {**keep, "held": held}
    # Held back until now, and over in the meantime: say so, and treat the next failure as news.
    over = {k for k, h in held.items() if h["lasting"] and k not in lasting_now}
    shown = {k: {**h, "text": h["text"] + ", recovered since"} if k in over else h for k, h in held.items()}
    subject, body = _write_mail(report, shown, recovered, len(signals) - len(new), repeat_hours)
    still_open = {k: t for k, t in open_checks.items() if k in lasting_now}
    return Plan(
        subject,
        body,
        {
            "signals": {**told, **dict.fromkeys(set(held) - over, now)},
            "open": {**still_open, **{k: now for k, h in held.items() if h["lasting"] and k in lasting_now}},
            "sent": [*sent, now],
            "held": {},
            "checks": {**_recent(state, now), **{h["check"]: now for h in held.values()}},
        },
        False,
        retry,
    )


def _recent(state: dict, now: float) -> dict[str, float]:
    """Checks named in a mail during the last hour."""
    return {name: t for name, t in _numbers(state.get("checks")).items() if now - t < HOUR}


def _write_mail(
    report: dict, held: dict[str, dict], recovered: list[str], known: int, repeat_hours: float
) -> tuple[str, str]:
    lines = [f"Host: {socket.gethostname()}", f"At: {_clean(report.get('checked_at', '?'))} (UTC)", ""]
    names = sorted({h["check"] for h in held.values()})
    if held:
        worst = "CRITICAL" if any(h["severity"] == "critical" for h in held.values()) else "HIGH"
        if all(h["severity"] == "medium" for h in held.values()):
            worst = "MEDIUM"
        subject = f"[HRMS {worst}] {', '.join(names)[:150]}"
        # Worst first, so the few that are shown are the ones that matter.
        order = {"critical": 0, "high": 1}
        shown = sorted(held.values(), key=lambda h: order.get(h["severity"], 2))
        lines += ["What broke:", *(f"  - {h['text']}" for h in shown[:MAX_SHOWN])]
        if len(shown) > MAX_SHOWN:
            lines.append(f"  - and {len(shown) - MAX_SHOWN} more")
        lines.append("")
    else:
        subject = f"[HRMS RECOVERED] {', '.join(recovered)[:150]}"
    if recovered:
        lines += [f"Recovered: {', '.join(recovered)}", ""]
    if known:
        lines += [f"Still failing, already mailed: {known}", ""]
    if held:
        lines += [
            "Find it: platform console > Logs, search the ERR- reference.",
            "What to do per check: docs/operations/ALERTS_AND_RUNBOOKS.md",
            f"The same problem is not mailed again for {repeat_hours:g} h. A different one is.",
        ]
    return subject, "\n".join(lines) + "\n"


def load_state() -> dict:
    try:
        state = json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def save_state(state: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    fresh = STATE.with_suffix(".tmp")
    fresh.write_text(json.dumps(state))
    fresh.replace(STATE)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--subject", help="send stdin as a plain alert with this subject")
    parser.add_argument("--test", action="store_true", help="send a test message")
    args = parser.parse_args()
    cfg = load_config()
    plan: Plan | None = None

    if args.test:
        subject = f"[HRMS] Test alert from {socket.gethostname()}"
        body = "Alert email from the HRMS VPS works. No action needed."
    elif args.subject:
        subject, body = args.subject, sys.stdin.read()[-20000:]
    else:
        raw = sys.stdin.read()
        try:
            report = json.loads(raw)
        except ValueError:
            subject, body = f"[HRMS ALERT] monitor output on {socket.gethostname()}", raw[-20000:]
        else:
            plan = plan_mail(
                report,
                load_state(),
                now=time.time(),
                repeat_hours=float(cfg.get("ALERT_REPEAT_HOURS", "6")),
                max_per_hour=int(cfg.get("ALERT_MAX_PER_HOUR", "6")),
            )
            if plan.subject is None:
                save_state(plan.state)
                outcome = "held_hourly_limit" if plan.deferred else "nothing_new"
                print(json.dumps({"alert_email": outcome}), file=sys.stderr)
                return DEFERRED if plan.deferred else 0
            subject, body = plan.subject, plan.body
            try:
                save_state(plan.retry)
            except OSError as error:  # the mail matters more
                print(json.dumps({"alert_state": f"not_saved: {type(error).__name__}"}), file=sys.stderr)

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{cfg.get('ALERT_FROM_NAME', 'HRMS VPS alerts')} <{cfg['ALERT_SMTP_USER']}>"
    message["To"] = cfg["ALERT_TO"]
    message.set_content(body)
    with smtplib.SMTP(cfg.get("ALERT_SMTP_HOST", "smtp.gmail.com"), int(cfg.get("ALERT_SMTP_PORT", "587")), timeout=20) as smtp:
        smtp.starttls()
        smtp.login(cfg["ALERT_SMTP_USER"], cfg["ALERT_SMTP_PASSWORD"])
        smtp.send_message(message)
    if plan is not None:
        save_state(plan.state)
    print('{"alert_email":"sent"}', file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
