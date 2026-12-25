"""`infra/monitoring/hrms_notify_email.py`: what is mailed, when, and what the mail says."""

import importlib.util
import io
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "infra" / "monitoring" / "hrms_notify_email.py"
HOUR = 3600.0


@pytest.fixture
def notify() -> ModuleType:
    spec = importlib.util.spec_from_file_location("hrms_notify_email", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _report(
    *checks: tuple[str, str], examples: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    return {
        "ok": not checks,
        "checked_at": "2026-12-25T06:00:00Z",
        "failing": [name for name, _ in checks],
        "checks": [
            {"name": n, "ok": False, "value": 1, "threshold": 0, "severity": sev}
            for n, sev in checks
        ],
        "examples": examples or [],
    }


def _example(error: str, where: str = "GET /v1/x", check: str = "error_events", **more: Any) -> Any:
    return {
        "check": check,
        "service": "api",
        "event": "db_error",
        "error": error,
        "where": where,
        "reference": "ERR-1A2B3C4D",
        "count": 1,
        **more,
    }


def _errors(*examples: dict[str, Any]) -> dict[str, Any]:
    return _report(("error_events", "high"), examples=list(examples))


class Clock:
    """Runs the planner the way the monitor does, carrying the state from run to run."""

    def __init__(self, notify: ModuleType, limit: int = 100) -> None:
        self.notify, self.limit, self.state = notify, limit, {}
        self.now = 1_000_000.0

    def run(self, report: dict[str, Any], after: float = 300) -> Any:
        self.now += after
        plan = self.notify.plan_mail(
            report, self.state, now=self.now, repeat_hours=6, max_per_hour=self.limit
        )
        self.state = json.loads(json.dumps(plan.state))
        return plan


def test_the_mail_says_what_broke_and_where(notify: ModuleType) -> None:
    plan = Clock(notify).run(
        _errors(_example("KeyError", "GET /v1/payroll/pay-runs/{id}", count=4))
    )
    for part in ("KeyError", "GET /v1/payroll/pay-runs/{id}", "ERR-1A2B3C4D", "4 times"):
        assert part in plan.body
    assert "error_events" in plan.subject and "HIGH" in plan.subject


def test_a_different_error_is_mailed_although_the_same_check_is_failing(notify: ModuleType) -> None:
    clock = Clock(notify)
    assert clock.run(_errors(_example("KeyError"))).subject
    assert clock.run(_errors(_example("KeyError"))).subject is None
    second = clock.run(_errors(_example("KeyError"), _example("TypeError")))
    assert second.subject and "TypeError" in second.body
    assert clock.run(_errors(_example("KeyError", "POST /v1/y"))).subject


def test_the_same_error_is_repeated_after_the_wait(notify: ModuleType) -> None:
    clock = Clock(notify)
    clock.run(_errors(_example("KeyError")))
    assert clock.run(_errors(_example("KeyError")), after=5 * HOUR).subject is None
    assert clock.run(_errors(_example("KeyError")), after=1.5 * HOUR).subject


def test_a_recovered_check_is_mailed_and_alerts_again_at_once(notify: ModuleType) -> None:
    clock = Clock(notify)
    down = _report(("api_ready", "critical"))
    assert "CRITICAL" in clock.run(down).subject
    recovered = clock.run(_report())
    assert "RECOVERED" in recovered.subject and "api_ready" in recovered.body
    assert clock.run(_report()).subject is None
    assert clock.run(down).subject


def test_one_off_errors_do_not_send_a_recovery_mail(notify: ModuleType) -> None:
    """No new error in 7 minutes does not mean the bug is fixed, and a bug that fires every 15
    minutes must not send two mails each time."""
    clock = Clock(notify)
    clock.run(_errors(_example("KeyError")))
    assert clock.run(_report()).subject is None
    assert clock.run(_errors(_example("KeyError"))).subject is None


def test_one_check_recovering_is_told_while_another_still_fails(notify: ModuleType) -> None:
    clock = Clock(notify)
    clock.run(_report(("api_ready", "critical"), ("disk_usage_pct", "high")))
    plan = clock.run(_report(("disk_usage_pct", "high")))
    assert "Recovered" in plan.body and "api_ready" in plan.body


def test_an_outage_cannot_flood_the_inbox_and_nothing_is_lost(notify: ModuleType) -> None:
    clock = Clock(notify, limit=3)
    plans = [clock.run(_errors(_example(f"E{i}")), after=60) for i in range(10)]
    assert sum(p.subject is not None for p in plans) == 3
    assert plans[-1].deferred
    later = clock.run(_report(), after=HOUR)
    assert later.subject and not later.deferred
    assert "E3" in later.body and "more" in later.body  # held errors arrive once the limit allows


def test_a_newly_failing_critical_check_ignores_the_limit(notify: ModuleType) -> None:
    clock = Clock(notify, limit=1)
    clock.run(_errors(_example("E1")))
    assert clock.run(_errors(_example("E2"))).subject is None
    assert "api_ready" in clock.run(_report(("api_ready", "critical"))).subject


def test_crash_reports_cannot_create_new_alerts_by_changing_their_text(notify: ModuleType) -> None:
    """That address accepts reports without a login, so its values must not decide who is mailed."""
    clock = Clock(notify)
    for i in range(3):
        plan = clock.run(
            _report(
                ("client_crashes", "high"),
                examples=[_example(f"Fake{i}", check="client_crashes", event="client_error")],
            )
        )
        assert (plan.subject is not None) == (i == 0)


def test_log_values_cannot_break_or_dress_up_the_mail(notify: ModuleType) -> None:
    plan = Clock(notify).run(_errors(_example("X\r\nBcc: a@b.c", "https://evil.test/<b>")))
    assert "\n" not in plan.subject and "\nBcc" not in plan.body and "https://" not in plan.body


def test_state_from_the_previous_version_or_garbage_is_ignored(notify: ModuleType) -> None:
    clock = Clock(notify)
    clock.state = {"key": "abc", "sent_at": 1.0, "checks": ["api_ready"]}
    assert clock.run(_report(("api_ready", "critical"))).subject
    clock.state = {"signals": [], "open": 3, "sent": "x", "held": None}
    assert clock.run(_report(("api_ready", "critical"))).subject


def test_a_condition_that_ended_while_held_back_is_told_as_over(notify: ModuleType) -> None:
    clock = Clock(notify, limit=1)
    clock.run(_errors(_example("E1")))
    down = _report(("disk_usage_pct", "high"))
    assert clock.run(down).deferred
    later = clock.run(_report(), after=HOUR)
    assert "disk_usage_pct" in later.body and "recovered since" in later.body
    assert clock.run(down, after=2 * HOUR).subject  # failing again is news


class _Smtp:
    sent: list[Any] = []
    fail = False

    def __init__(self, *_a: Any, **_k: Any) -> None: ...
    def __enter__(self) -> "_Smtp":
        return self

    def __exit__(self, *_a: Any) -> None: ...
    def starttls(self) -> None: ...
    def login(self, *_a: Any) -> None: ...
    def send_message(self, message: Any) -> None:
        if _Smtp.fail:
            raise OSError("no route")
        _Smtp.sent.append(message)


def test_a_failed_send_is_retried_on_the_next_run(
    notify: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = tmp_path / "smtp.env"
    config.write_text("ALERT_SMTP_USER=a@test\nALERT_SMTP_PASSWORD=x\nALERT_TO=b@test\n")
    monkeypatch.setattr(notify, "CONFIG", config)
    monkeypatch.setattr(notify, "STATE", tmp_path / "state" / "alert.json")
    monkeypatch.setattr(notify.smtplib, "SMTP", _Smtp)
    monkeypatch.setattr(sys, "argv", ["notify"])
    monkeypatch.setattr(_Smtp, "sent", [])

    def run(report: dict[str, Any]) -> int:
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(report)))
        return int(notify.main())

    monkeypatch.setattr(_Smtp, "fail", True)
    with pytest.raises(OSError):
        run(_errors(_example("KeyError")))
    monkeypatch.setattr(_Smtp, "fail", False)
    # The error has left the log window by now: only the saved state still knows about it.
    assert run(_report()) == 0 and run(_report()) == 0
    assert len(_Smtp.sent) == 1 and "KeyError" in _Smtp.sent[0].get_content()
