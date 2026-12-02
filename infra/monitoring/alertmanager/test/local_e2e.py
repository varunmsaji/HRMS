"""End-to-end check of the alert path on loopback, with NO external destination.

Starts real Prometheus and real Alertmanager (docker, host network, loopback ports 19090/19093),
a synthetic metrics target (19100) and a stub webhook receiver (19099), then drives the scenarios
the operator cares about and prints one JSON report. It needs docker and the two images; it sends
nothing off this machine. Exit code 0 only when every scenario passed.

    python local_e2e.py            # prints the report
    python local_e2e.py --keep     # leave the containers running afterwards (for a look)

Two deliberate differences from production, so the scenarios take seconds, not hours:
* every rule's `for:` is rewritten to 0m (the real `for:` values are checked by promtool in
  ../../prometheus/alerts.test.yml);
* Prometheus scrapes and evaluates every 3 s and Alertmanager groups after 2-5 s.
The rule expressions, labels, routing and inhibition are the committed ones, unchanged.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
AM_DIR = HERE.parent
PROM_DIR = AM_DIR.parent / "prometheus"
PROM_IMAGE = "quay.io/prometheus/prometheus:latest"
AM_IMAGE = "quay.io/prometheus/alertmanager:v0.27.0"
STUB, TARGET, PROM, AM = 19099, 19100, 19090, 19093
NAMES = ("hrms-e2e-prometheus", "hrms-e2e-alertmanager")


def http(method: str, url: str, data: bytes | None = None) -> object:
    req = urllib.request.Request(url, data=data, method=method)
    with urllib.request.urlopen(req, timeout=10) as r:  # noqa: S310 - loopback only
        body = r.read()
    return json.loads(body) if body else {}


def wait_for(what: str, predicate, timeout: float = 60.0, step: float = 1.0):  # type: ignore[no-untyped-def]
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            last = predicate()
            if last:
                return last
        except Exception as exc:  # noqa: BLE001
            last = repr(exc)
        time.sleep(step)
    raise AssertionError(f"timed out waiting for {what} (last: {str(last)[:200]})")


def metrics_text(**series: str) -> str:
    """Exposition text for the synthetic target; each keyword is a full series line."""
    return "\n".join(series.values()) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    work = Path(tempfile.mkdtemp(prefix="hrms-e2e-"))
    work.chmod(0o755)  # the containers run as `nobody` and must be able to read the config
    procs: list[subprocess.Popen] = []
    report: dict[str, object] = {"scenarios": {}}
    ok = True

    def scenario(name: str, fn) -> None:  # type: ignore[no-untyped-def]
        nonlocal ok
        try:
            report["scenarios"][name] = {"passed": True, **(fn() or {})}  # type: ignore[index]
        except Exception as exc:  # noqa: BLE001
            ok = False
            report["scenarios"][name] = {"passed": False, "error": str(exc)}  # type: ignore[index]

    try:
        # ---- configuration: committed rules and routing, only timings changed for the test
        rules = (PROM_DIR / "alerts.yml").read_text()
        (work / "alerts.yml").write_text(re.sub(r"for: \d+[smh]", "for: 0m", rules))
        (work / "prometheus.yml").write_text(
            f"""global: {{scrape_interval: 3s, evaluation_interval: 3s}}
rule_files: [/etc/p/alerts.yml]
alerting:
  alertmanagers:
    - static_configs: [{{targets: ["127.0.0.1:{AM}"]}}]
scrape_configs:
  - job_name: hrms-api
    static_configs: [{{targets: ["127.0.0.1:{TARGET}"]}}]
"""
        )
        am = (AM_DIR / "alertmanager.yml").read_text()
        am = am.replace("group_wait: 30s", "group_wait: 2s").replace("group_interval: 5m", "group_interval: 5s")
        am = am.replace("group_wait: 10s", "group_wait: 2s").replace("repeat_interval: 4h", "repeat_interval: 1h")
        (work / "alertmanager.yml").write_text(am)
        for f in work.iterdir():
            f.chmod(0o644)
        metrics = work / "metrics.txt"
        healthy = metrics_text(
            tick="hrms_automation_tick_age_seconds 60",
            done="hrms_automation_completion_age_seconds 60",
            idle='hrms_automation_continuing_idle_seconds{template="MISSING_PUNCH"} 300',
            oldest='hrms_automation_continuing_oldest_seconds{template="MISSING_PUNCH"} 3000',
            n='hrms_automation_continuing_sweeps{template="MISSING_PUNCH"} 1',
        )
        metrics.write_text(healthy)

        # ---- start everything on loopback
        procs.append(subprocess.Popen([sys.executable, str(HERE / "alert_stub.py"), "--port", str(STUB)]))
        procs.append(subprocess.Popen([sys.executable, str(HERE / "synthetic_target.py"), "--file", str(metrics), "--port", str(TARGET)]))
        for n in NAMES:
            subprocess.run(["docker", "rm", "-f", n], capture_output=True)
        subprocess.run(
            ["docker", "run", "-d", "--name", NAMES[1], "--network", "host", "-v", f"{work}/alertmanager.yml:/etc/a/alertmanager.yml:ro",
             AM_IMAGE, "--config.file=/etc/a/alertmanager.yml", f"--web.listen-address=127.0.0.1:{AM}", "--cluster.listen-address=", "--storage.path=/tmp/am"],
            check=True, capture_output=True)
        subprocess.run(
            ["docker", "run", "-d", "--name", NAMES[0], "--network", "host", "-v", f"{work}:/etc/p:ro",
             PROM_IMAGE, "--config.file=/etc/p/prometheus.yml", f"--web.listen-address=127.0.0.1:{PROM}", "--storage.tsdb.path=/tmp/pd"],
            check=True, capture_output=True)
        wait_for("alertmanager", lambda: http("GET", f"http://127.0.0.1:{AM}/api/v2/status"))
        wait_for("prometheus target", lambda: any(t["health"] == "up" for t in http("GET", f"http://127.0.0.1:{PROM}/api/v1/targets")["data"]["activeTargets"]))  # type: ignore[index]

        def firing(name: str):  # type: ignore[no-untyped-def]
            alerts = http("GET", f"http://127.0.0.1:{PROM}/api/v1/alerts")["data"]["alerts"]  # type: ignore[index]
            return [a for a in alerts if a["labels"]["alertname"] == name and a["state"] == "firing"]

        def received():  # type: ignore[no-untyped-def]
            return http("GET", f"http://127.0.0.1:{STUB}/received")["received"]  # type: ignore[index]

        def notified(name: str, status: str = "firing"):  # type: ignore[no-untyped-def]
            hits = []
            for payload in received():
                for a in payload.get("alerts", []):
                    if a["labels"].get("alertname") == name and a["status"] == status:
                        hits.append((payload, a))
            return hits

        def reset() -> None:
            http("DELETE", f"http://127.0.0.1:{STUB}/received")

        # ---- scenarios
        def rules_load() -> dict:
            groups = http("GET", f"http://127.0.0.1:{PROM}/api/v1/rules")["data"]["groups"]  # type: ignore[index]
            auto = next(g for g in groups if g["name"] == "hrms-automation")
            names = {r["name"] for r in auto["rules"]}
            need = {"AutomationRuleErrors", "AutomationSweepExpiredUnfinished", "AutomationContinuationStalled", "AutomationContinuationLong",
                    "AutomationWorkersNotCompleting", "AutomationCompletionMissing", "AutomationRunTooLong", "AutomationExcessiveRetries", "AutomationLeaseLost", "AutomationRunsDeferred"}
            assert need <= names, need - names
            assert all(r["health"] == "ok" for r in auto["rules"]), [r["name"] for r in auto["rules"] if r["health"] != "ok"]
            return {"automation_rules": len(names)}

        def am_connected() -> dict:
            ams = http("GET", f"http://127.0.0.1:{PROM}/api/v1/alertmanagers")["data"]["activeAlertmanagers"]  # type: ignore[index]
            assert ams, "Prometheus has no active Alertmanager"
            return {"alertmanagers": len(ams)}

        def healthy_is_silent() -> dict:
            time.sleep(12)
            alerts = http("GET", f"http://127.0.0.1:{PROM}/api/v1/alerts")["data"]["alerts"]  # type: ignore[index]
            auto = [a["labels"]["alertname"] for a in alerts if a["labels"]["alertname"].startswith("Automation")]
            assert not auto, auto
            assert not received(), "the receiver was notified of a healthy system"
            return {"firing": len(alerts)}

        def fires_and_is_delivered() -> dict:
            reset()
            metrics.write_text(healthy.replace("continuing_idle_seconds{template=\"MISSING_PUNCH\"} 300", "continuing_idle_seconds{template=\"MISSING_PUNCH\"} 4000"))
            wait_for("prometheus firing", lambda: firing("AutomationContinuationStalled"))
            hits = wait_for("webhook delivery", lambda: notified("AutomationContinuationStalled"))
            payload, alert = hits[0]
            assert payload["groupLabels"] == {"alertname": "AutomationContinuationStalled", "template": "MISSING_PUNCH"}, payload["groupLabels"]
            assert alert["labels"]["severity"] == "high" and alert["labels"]["template"] == "MISSING_PUNCH"
            assert "runbook" in alert["annotations"]
            text = json.dumps(payload)
            assert not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", text), "an identifier reached the receiver"
            return {"group_labels": payload["groupLabels"]}

        def groups_by_template() -> dict:
            # No reset: MISSING_PUNCH was notified in the previous scenario and is still firing, so
            # it is (rightly) not sent again; a second template that starts firing now must arrive
            # as its OWN notification, not merged into the first group.
            two = healthy.replace('idle_seconds{template="MISSING_PUNCH"} 300', 'idle_seconds{template="MISSING_PUNCH"} 4000')
            two += 'hrms_automation_continuing_idle_seconds{template="PENDING_APPROVAL"} 5000\n'
            metrics.write_text(two)
            hits = wait_for("second template delivered", lambda: [h for h in notified("AutomationContinuationStalled") if h[0]["groupLabels"].get("template") == "PENDING_APPROVAL"])
            payload, _ = hits[0]
            assert {a["labels"]["template"] for a in payload["alerts"]} == {"PENDING_APPROVAL"}, "two templates were merged into one notification"
            return {"group_labels": payload["groupLabels"]}

        def inhibition() -> dict:
            reset()
            metrics.write_text(metrics_text(
                tick="hrms_automation_tick_age_seconds 2400",
                done="hrms_automation_completion_age_seconds 2400",
                idle='hrms_automation_continuing_idle_seconds{template="MISSING_PUNCH"} 4000'))
            wait_for("tick stale delivered", lambda: notified("AutomationTickStale"))
            wait_for("symptoms firing in prometheus", lambda: firing("AutomationCompletionStale") and firing("AutomationContinuationStalled"))
            time.sleep(10)
            assert not notified("AutomationCompletionStale"), "a symptom was delivered although its cause was firing"
            assert not notified("AutomationContinuationStalled"), "a symptom was delivered although its cause was firing"
            alerts = http("GET", f"http://127.0.0.1:{AM}/api/v2/alerts")
            states = {a["labels"]["alertname"]: a["status"]["state"] for a in alerts}  # type: ignore[union-attr]
            assert states.get("AutomationTickStale") == "active", states
            assert states.get("AutomationContinuationStalled") == "suppressed", states
            assert states.get("AutomationCompletionStale") == "suppressed", states
            return {"states": states}

        def worker_vs_scheduler() -> dict:
            reset()
            metrics.write_text(metrics_text(
                tick="hrms_automation_tick_age_seconds 60",
                done="hrms_automation_completion_age_seconds 2400"))
            hits = wait_for("worker alert delivered", lambda: notified("AutomationWorkersNotCompleting"))
            assert hits[0][1]["labels"]["severity"] == "high"
            assert not notified("AutomationTickStale"), "the scheduler was blamed for a worker fault"
            return {}

        def resolved_is_told() -> dict:
            reset()
            metrics.write_text(healthy)
            wait_for("resolved delivered", lambda: notified("AutomationWorkersNotCompleting", "resolved"), timeout=90)
            return {}

        # ---- Beta hardening F-1 (completion missing) and F-2 (cross-company inhibition)
        FORBIDDEN_KEYS = {"company_id", "company", "rule_id", "rule", "employee_id", "employee", "user_id", "user", "email", "notification_id"}
        # `job` and `instance` are the scrape target Prometheus adds to a series that is not aggregated
        # (a host:port, never a tenant); everything else must be one of the bounded rule labels.
        ALLOWED_AUTOMATION_KEYS = {"alertname", "severity", "service", "template", "job", "instance"}
        UUID_OR_EMAIL = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[\w.+-]+@[\w-]+\.[\w.]+")
        base = metrics_text(tick="hrms_automation_tick_age_seconds 60", probe="hrms_jobs_probe_up 1")

        def am_states() -> dict:
            alerts = http("GET", f"http://127.0.0.1:{AM}/api/v2/alerts")
            return {(a["labels"]["alertname"], a["labels"].get("template", "")): a["status"]["state"] for a in alerts}  # type: ignore[union-attr]

        def settle(text: str) -> None:
            """Write `text`, wait until no automation alert fires, let Alertmanager finish, then forget."""
            metrics.write_text(text)
            wait_for("no automation alert firing", lambda: not [a for a in http("GET", f"http://127.0.0.1:{PROM}/api/v1/alerts")["data"]["alerts"] if a["labels"]["alertname"].startswith("Automation") and a["state"] == "firing"], timeout=60)  # type: ignore[index]
            time.sleep(8)
            reset()

        def audit(payloads: list) -> int:
            """No tenant, person or notification identifier in any automation label, key or text."""
            seen = 0
            for payload in payloads:
                assert not UUID_OR_EMAIL.search(json.dumps(payload)), "an identifier reached the receiver"
                for a in payload.get("alerts", []):
                    if not a["labels"].get("alertname", "").startswith("Automation"):
                        continue
                    seen += 1
                    assert not (set(a["labels"]) & FORBIDDEN_KEYS), a["labels"]
                    assert set(a["labels"]) <= ALLOWED_AUTOMATION_KEYS, a["labels"]
            return seen

        def count(name: str, status: str = "firing") -> int:
            return len(notified(name, status))

        def completion_missing_lifecycle() -> dict:
            # T2 (series absent, probe up, tick fresh), T7 (one notification however often it is
            # evaluated), T4 (resolves when the gauge returns) and T8 (a start-up is silent).
            settle(base + "hrms_automation_completion_age_seconds 60\n")
            metrics.write_text(metrics_text(probe="hrms_jobs_probe_up 1"))  # T8: tick and completion both absent
            time.sleep(12)
            assert not firing("AutomationCompletionMissing"), "fresh start: Missing fired with the tick absent"
            assert not notified("AutomationCompletionMissing")
            metrics.write_text(base + "hrms_automation_completion_age_seconds 60\n")  # T8: both arrive
            time.sleep(9)
            assert not firing("AutomationCompletionMissing") and not notified("AutomationCompletionMissing")
            metrics.write_text(base)  # T2: the completion key has expired; ticks stay fresh
            wait_for("missing firing", lambda: firing("AutomationCompletionMissing"))
            hits = wait_for("missing delivered", lambda: notified("AutomationCompletionMissing"))
            assert not firing("AutomationCompletionStale"), "the comparison rule fired on an absent series"
            assert hits[0][1]["labels"]["severity"] == "high" and "runbook" in hits[0][1]["annotations"]
            time.sleep(21)  # T7: at least six more evaluations while it stays missing
            assert count("AutomationCompletionMissing") == 1, count("AutomationCompletionMissing")
            assert audit(received()) >= 1
            reset()
            metrics.write_text(base + "hrms_automation_completion_age_seconds 60\n")  # T4: it recovers after expiry
            wait_for("missing resolved", lambda: notified("AutomationCompletionMissing", "resolved"), timeout=90)
            assert count("AutomationCompletionMissing", "resolved") == 1
            return {"notifications_while_missing": 1}

        def stale_completion_still_alerts() -> dict:
            # T1 and T3 end to end: the key exists but is old; recovery before expiry resolves it.
            settle(base + "hrms_automation_completion_age_seconds 60\n")
            metrics.write_text(base + "hrms_automation_completion_age_seconds 3000\n")
            wait_for("stale delivered", lambda: notified("AutomationWorkersNotCompleting"))
            assert not firing("AutomationCompletionMissing"), "Missing fired while the gauge exists"
            assert not notified("AutomationCompletionMissing")
            reset()
            metrics.write_text(base + "hrms_automation_completion_age_seconds 60\n")
            wait_for("stale resolved", lambda: notified("AutomationWorkersNotCompleting", "resolved"), timeout=90)
            assert not notified("AutomationCompletionMissing")
            return {}

        def nothing_queued_explains_missing() -> dict:
            settle(base + "hrms_automation_completion_age_seconds 60\n")
            metrics.write_text(base + "hrms_automation_last_tick_companies_queued 0\n")
            wait_for("both firing", lambda: firing("AutomationNothingQueued") and firing("AutomationCompletionMissing"))
            time.sleep(10)
            states = am_states()
            assert states.get(("AutomationNothingQueued", "")) == "active", states
            assert states.get(("AutomationCompletionMissing", "")) == "suppressed", states
            assert not notified("AutomationCompletionMissing"), "a symptom was delivered although its cause was firing"
            return {"states": {f"{k[0]}": v for k, v in states.items()}}

        def counter(name: str, template: str, value: int, **extra: str) -> str:
            labels = ",".join([f'template="{template}"'] + [f'{k}="{v}"' for k, v in extra.items()])
            return f"{name}{{{labels}}} {value}\n"

        def f2_series(value_dead: int, value_failed: int, value_errors: int) -> str:
            out = base + "hrms_automation_completion_age_seconds 60\n"
            for t in ("MISSING_PUNCH", "PENDING_APPROVAL"):
                dead = value_dead if t == "MISSING_PUNCH" else 0  # only company A's MISSING_PUNCH is dead
                failed = value_failed if t == "MISSING_PUNCH" else 0
                out += counter("hrms_automation_sweeps_total", t, dead, status="DEAD")
                out += counter("hrms_automation_sweeps_total", t, failed, status="FAILED")
                out += counter("hrms_automation_rule_errors_total", t, value_errors, category="unexpected")
            return out

        def dead_does_not_hide_another_companys_errors() -> dict:
            # I1, I2, I4, I5. Company A's MISSING_PUNCH check is DEAD; company B independently has
            # rule exceptions (and failing sweeps) for the SAME template. Metrics carry no company,
            # so both arrive as one template: neither may be inhibited by the DEAD alert.
            settle(f2_series(0, 0, 0))
            metrics.write_text(f2_series(0, 0, 0))
            time.sleep(7)
            metrics.write_text(f2_series(1, 5, 5))
            for name, template in (("AutomationSweepDead", "MISSING_PUNCH"), ("AutomationRuleErrors", "MISSING_PUNCH"),
                                   ("AutomationSweepsFailing", "MISSING_PUNCH"), ("AutomationRuleErrors", "PENDING_APPROVAL")):
                wait_for(f"{name}/{template} delivered", lambda n=name, t=template: [h for h in notified(n) if h[1]["labels"].get("template") == t])
            time.sleep(8)
            states = am_states()
            for key in (("AutomationSweepDead", "MISSING_PUNCH"), ("AutomationRuleErrors", "MISSING_PUNCH"),
                        ("AutomationSweepsFailing", "MISSING_PUNCH"), ("AutomationRuleErrors", "PENDING_APPROVAL")):
                assert states.get(key) == "active", (key, states)
            assert ("AutomationSweepDead", "PENDING_APPROVAL") not in states  # a different template is independent
            assert audit(received()) >= 4
            return {"states": {f"{k[0]}/{k[1]}": v for k, v in states.items()}}

        def scheduler_cause_still_suppresses_with_dead_active() -> dict:
            # I3: the DEAD alert no longer inhibits anything, but the scheduler cause still does.
            # No settle: the counters from the previous scenario are still inside the 1 h `increase`
            # window (a counter cannot be taken back), so DEAD, failing and errors are still firing.
            reset()
            metrics.write_text(
                metrics_text(tick="hrms_automation_tick_age_seconds 2400", probe="hrms_jobs_probe_up 1",
                             done="hrms_automation_completion_age_seconds 2400",
                             idle='hrms_automation_continuing_idle_seconds{template="MISSING_PUNCH"} 4000')
                + f2_series(1, 5, 5).split("hrms_automation_completion_age_seconds 60\n", 1)[1])
            wait_for("tick stale delivered", lambda: notified("AutomationTickStale"))
            wait_for("symptoms firing", lambda: firing("AutomationCompletionStale") and firing("AutomationContinuationStalled"))
            time.sleep(10)
            states = am_states()
            assert states.get(("AutomationTickStale", "")) == "active", states
            assert states.get(("AutomationCompletionStale", "")) == "suppressed", states
            assert states.get(("AutomationContinuationStalled", "MISSING_PUNCH")) == "suppressed", states
            assert states.get(("AutomationSweepDead", "MISSING_PUNCH")) == "active", states
            assert states.get(("AutomationRuleErrors", "MISSING_PUNCH")) == "active", states
            return {"states": {f"{k[0]}/{k[1]}": v for k, v in states.items()}}

        def alertmanager_restart_while_missing() -> dict:
            # T5: restart Alertmanager while the alert is active; it returns to active and does not storm.
            settle(base + "hrms_automation_completion_age_seconds 60\n")
            metrics.write_text(base)
            wait_for("missing delivered", lambda: notified("AutomationCompletionMissing"))
            before = count("AutomationCompletionMissing")
            assert before == 1, before
            subprocess.run(["docker", "restart", NAMES[1]], check=True, capture_output=True)
            wait_for("alertmanager back", lambda: http("GET", f"http://127.0.0.1:{AM}/api/v2/status"), timeout=60)
            wait_for("active again", lambda: am_states().get(("AutomationCompletionMissing", "")) == "active", timeout=120)
            time.sleep(15)
            after = count("AutomationCompletionMissing")
            assert after <= before + 1, f"notification storm after the restart: {before} -> {after}"
            time.sleep(15)
            assert count("AutomationCompletionMissing") == after, "notifications kept coming after the restart"
            return {"notifications_before": before, "notifications_after_restart": after}

        def prometheus_reload_and_restart_while_missing() -> dict:
            # T6: rule reload (SIGHUP) and a full Prometheus restart; the alert is re-evaluated from
            # the scrape, stays one alert, and does not produce a second notification group.
            before = count("AutomationCompletionMissing")
            assert firing("AutomationCompletionMissing")
            subprocess.run(["docker", "kill", "-s", "HUP", NAMES[0]], check=True, capture_output=True)
            time.sleep(10)
            assert firing("AutomationCompletionMissing"), "the alert disappeared on a rule reload"
            subprocess.run(["docker", "restart", NAMES[0]], check=True, capture_output=True)
            wait_for("prometheus back", lambda: urllib.request.urlopen(f"http://127.0.0.1:{PROM}/-/ready", timeout=5).status == 200, timeout=60)  # noqa: S310
            wait_for("firing again after restart", lambda: firing("AutomationCompletionMissing"), timeout=90)
            time.sleep(20)
            after = count("AutomationCompletionMissing")
            assert after <= before + 1, f"notification storm after the restart: {before} -> {after}"
            assert am_states().get(("AutomationCompletionMissing", "")) == "active"
            return {"notifications_before": before, "notifications_after": after}

        def receiver_failure_is_observable() -> dict:
            def failed_total() -> float:
                # Requests the receiver refused (each retried by Alertmanager); a notification that
                # never gets through at all is alertmanager_notifications_failed_total.
                text = urllib.request.urlopen(f"http://127.0.0.1:{AM}/metrics", timeout=10).read().decode()  # noqa: S310
                found = re.findall(r'^alertmanager_notification_requests_failed_total\{integration="webhook"\} ([0-9.e+]+)$', text, re.M)
                return sum(float(v) for v in found)
            before = failed_total()
            reset()
            http("POST", f"http://127.0.0.1:{STUB}/fail?n=2", b"")
            metrics.write_text(metrics_text(
                tick="hrms_automation_tick_age_seconds 60",
                done="hrms_automation_completion_age_seconds 60",
                idle='hrms_automation_continuing_idle_seconds{template="PROBATION_ENDING"} 5000'))
            wait_for("failed delivery counted", lambda: failed_total() > before, timeout=60)
            hits = wait_for("delivered after the receiver recovered", lambda: notified("AutomationContinuationStalled"), timeout=120)
            return {"failed_notifications": failed_total() - before, "delivered_after_retry": len(hits) > 0}

        def routing_and_config() -> dict:
            base = ["docker", "run", "--rm", "--entrypoint", "amtool", "-v", f"{AM_DIR}:/c", AM_IMAGE]
            chk = subprocess.run(base + ["check-config", "/c/alertmanager.yml"], capture_output=True, text=True)
            assert chk.returncode == 0, chk.stderr
            for sev, want in (("critical", "operator"), ("high", "operator"), ("warning", "operator")):
                out = subprocess.run(base + ["config", "routes", "test", "--config.file=/c/alertmanager.yml", f"severity={sev}", "alertname=X"], capture_output=True, text=True)
                assert out.stdout.strip() == want, (sev, out.stdout, out.stderr)
            return {}

        for name, fn in (
            ("prometheus_loads_every_automation_rule", rules_load),
            ("prometheus_is_connected_to_alertmanager", am_connected),
            ("healthy_system_sends_nothing", healthy_is_silent),
            ("firing_alert_reaches_the_receiver_with_bounded_labels", fires_and_is_delivered),
            ("alerts_are_grouped_per_template", groups_by_template),
            ("a_cause_suppresses_its_symptoms", inhibition),
            ("worker_failure_is_not_blamed_on_the_scheduler", worker_vs_scheduler),
            ("recovery_is_told_as_resolved", resolved_is_told),
            ("f1_completion_missing_lifecycle_t2_t4_t7_t8", completion_missing_lifecycle),
            ("f1_stale_completion_still_alerts_t1_t3", stale_completion_still_alerts),
            ("f1_nothing_queued_explains_missing", nothing_queued_explains_missing),
            ("f1_alertmanager_restart_while_missing_t5", alertmanager_restart_while_missing),
            ("f1_prometheus_reload_and_restart_while_missing_t6", prometheus_reload_and_restart_while_missing),
            # last of the F-2 pair: their counters stay inside the 1 h window, so nothing may settle after
            ("f2_dead_does_not_hide_another_companys_errors", dead_does_not_hide_another_companys_errors),
            ("f2_scheduler_cause_still_suppresses_its_symptoms", scheduler_cause_still_suppresses_with_dead_active),
            ("receiver_failure_is_counted_and_then_retried", receiver_failure_is_observable),
            ("config_validates_and_routes", routing_and_config),
        ):
            scenario(name, fn)
    finally:
        if not args.keep:
            for n in NAMES:
                subprocess.run(["docker", "rm", "-f", n], capture_output=True)
            for p in procs:
                p.terminate()
            shutil.rmtree(work, ignore_errors=True)
    report["passed"] = ok
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
