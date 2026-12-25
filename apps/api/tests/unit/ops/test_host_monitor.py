"""`infra/monitoring/hrms_monitor.sh` end to end against a fake `docker` binary (mission Phase 10).

The fake answers the exact commands the monitor runs (readiness probe, job_health, logs,
ps/inspect) from files in a temp dir, so each signal can be driven to pass or fail without a
real stack. Also asserts the monitor only ever issues read-only commands."""

import json
import os
import shutil
import stat
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "infra" / "monitoring" / "hrms_monitor.sh"

pytestmark = pytest.mark.skipif(
    shutil.which("bash") is None or shutil.which("jq") is None, reason="needs bash and jq"
)

FAKE_DOCKER = r"""#!/usr/bin/env bash
echo "$*" >> "$FAKE_DIR/calls.log"
args="$*"
case "$args" in
  *"exec -T api"*) exit "$(cat "$FAKE_DIR/ready_code")" ;;
  *"hrms.ops.job_health"*) cat "$FAKE_DIR/jobs.json"; exit "$(cat "$FAKE_DIR/jobs_code")" ;;
  *" logs "*" api") cat "$FAKE_DIR/api.log" ;;
  *" logs "*" worker") cat "$FAKE_DIR/worker.log" ;;
  *" logs "*" beat") cat "$FAKE_DIR/beat.log" ;;
  *" logs "*" nginx") cat "$FAKE_DIR/nginx.log" ;;
  "logs --since "*) cat "$FAKE_DIR/receiver.log" ;;
  "ps -a "*"project=hrms-biometric"*) cat "$FAKE_DIR/receiver" ;;
  "ps -a "*"--format"*) cat "$FAKE_DIR/services" ;;
  "ps "*"health=unhealthy"*) cat "$FAKE_DIR/unhealthy" ;;
  "ps -aq"*) echo c1; echo c2 ;;
  "inspect"*) cat "$FAKE_DIR/restarts" ;;
  *) exit 0 ;;
esac
"""


def _line(**fields: Any) -> str:
    return json.dumps(fields)


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    fake = tmp_path / "docker"
    fake.write_text(FAKE_DOCKER)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    files = {
        "ready_code": "0",
        "jobs.json": json.dumps({"ok": True, "checks": []}),
        "jobs_code": "0",
        "api.log": "\n".join(
            [
                "plain text banner line",
                _line(event="http_request", status_code=200),
                _line(event="http_request", status_code=404, error_code="NOT_FOUND"),
            ]
        ),
        "worker.log": _line(event="celery_task_finished", state="SUCCESS"),
        "beat.log": _line(event="Scheduler: Sending due task", level="info"),
        "nginx.log": _line(status=200, request_id="r1", request_uri="/v1/employees"),
        "receiver": "",
        "receiver.log": "",
        "unhealthy": "",
        "restarts": "0",
        "services": "postgres running\nredis running\nminio running\napi running\n"
        "worker running\nbeat running\nminio-init exited\nmigrate exited\n",
    }
    for name, content in files.items():
        (tmp_path / name).write_text(content)
    backups = tmp_path / "backups"
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for kind in ("postgres", "minio"):
        (backups / kind).mkdir(parents=True)
        (backups / kind / "backup.log").write_text(f"{stamp} SUCCESS: /x/{kind}.gz (1M)\n")
    return {
        **{k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")},
        "FAKE_DIR": str(tmp_path),
        "HRMS_COMPOSE_CMD": f"{fake} compose -f docker-compose.prod.yml",
        "HRMS_DOCKER_CMD": str(fake),
        "HRMS_DISK_PATHS": str(tmp_path),
        "HRMS_MAX_DISK_PCT": "100",
        "BACKUP_ROOT": str(backups),
        "HRMS_MONITOR_STATE": str(tmp_path / "failing"),
    }


def _run(env: dict[str, str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        ["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60, check=False
    )
    return proc.returncode, json.loads(proc.stdout)


def _write(env: dict[str, str], name: str, content: str) -> None:
    (Path(env["FAKE_DIR"]) / name).write_text(content)


def test_healthy_stack_passes(env: dict[str, str]) -> None:
    code, report = _run(env)
    assert code == 0, report
    assert report["ok"] is True and report["failing"] == []


def _api(**fields: Any) -> dict[str, str]:
    return {"api.log": _line(**fields)}


def _worker(**fields: Any) -> dict[str, str]:
    return {"worker.log": _line(**fields)}


def _many(name: str, count: int, **fields: Any) -> dict[str, str]:
    return {name: "\n".join(_line(**fields) for _ in range(count))}


SIGNALS: list[tuple[dict[str, str], str]] = [
    ({"ready_code": "1"}, "api_ready"),
    ({"jobs_code": "1"}, "job_health"),
    ({"unhealthy": "c1\n"}, "containers_unhealthy"),
    ({"services": "postgres running\nminio exited\nworker running\n"}, "containers_not_running"),
    ({"services": "postgres running\nworker restarting\n"}, "containers_not_running"),
    ({"services": "redis dead\napi running\n"}, "containers_not_running"),
    ({"restarts": "9"}, "container_restarts"),
    (_many("api.log", 6, event="http_request", status_code=502), "api_5xx"),
    (_api(event="unhandled_exception"), "api_unhandled_exceptions"),
    (_api(event="db_error", error_category="db_connection"), "db_connectivity_errors"),
    (
        _api(event="http_request", status_code=503, error_code="RATE_LIMITER_UNAVAILABLE"),
        "rate_limiter_unavailable",
    ),
    (_api(event="app_error", error_code="DECRYPTION_FAILED"), "pii_integrity_errors"),
    (_worker(event="celery_task_failed"), "task_failures"),
    (
        _worker(event="automation.sweep_unhealthy", status="DEAD", template="MISSING_PUNCH"),
        "automation_sweep_failures",
    ),
    (
        _worker(event="automation.sweep_unhealthy", status="FAILED", template="MISSING_PUNCH"),
        "automation_sweep_failures",
    ),
    (_worker(event="automation.rule_skipped", reason="invalid_params"), "automation_rules_skipped"),
    (
        _worker(
            event="automation.rule_failed", template="MISSING_PUNCH", error_category="unexpected"
        ),
        "automation_rule_failures",
    ),
    (
        _worker(
            event="automation.sweep_unhealthy",
            status="PARTIAL",
            template="MISSING_PUNCH",
            failure="expired_unfinished",
        ),
        "automation_sweeps_expired",
    ),
    (_api(event="log_writes_dropped", newly_dropped=3), "log_writes_dropped"),
    (_worker(event="leave_accrual_incomplete"), "partial_runs"),
    (_many("worker.log", 6, event="email.delivery.failed"), "email_delivery_failures"),
    (
        _many("api.log", 11, event="security.face_punch.rejected", reason="NO_MATCH"),
        "face_rejections",
    ),
    (
        _many("api.log", 11, event="security.face_enrollment.rejected", reason="ANGLE_MISMATCH"),
        "face_rejections",
    ),
    (
        _many("api.log", 4, event="security.face_punch.rejected", reason="SPOOF_SUSPECTED"),
        "face_spoof_signals",
    ),
    (
        _many("api.log", 4, event="security.face_punch.rejected", reason="IDENTITY_INCONSISTENT"),
        "face_spoof_signals",
    ),
    (
        _many("api.log", 4, event="security.face_enrollment.rejected", reason="SPOOF_SUSPECTED"),
        "face_spoof_signals",
    ),
    (_worker(event="employee_import.batch.storage_failed"), "storage_and_orphan_failures"),
    (_worker(event="face_deletion_failed", level="error"), "face_deletion_stuck"),
]


@pytest.mark.parametrize(("setup", "failing"), SIGNALS)
def test_each_signal_fails_its_check(
    env: dict[str, str], setup: dict[str, str], failing: str
) -> None:
    for name, content in setup.items():
        _write(env, name, content)
    code, report = _run(env)
    assert code == 1
    assert failing in report["failing"], report["failing"]


def test_a_continuing_or_ordinary_partial_automation_check_never_alerts(
    env: dict[str, str],
) -> None:
    """Healthy continuation is stored as PENDING and logs nothing unhealthy; an ordinary PARTIAL
    (some people failed, retried next tick) has no failure code. Neither may trip the new checks."""
    _write(
        env,
        "worker.log",
        "\n".join(
            [
                _line(event="automation.sweep_unhealthy", status="PARTIAL", template="X"),
                _line(event="automation.sweep_lease_lost", rule_id="r"),
                _line(event="celery_task_finished", task="automation.run_company", state="SUCCESS"),
            ]
        ),
    )
    code, report = _run(env)
    assert code == 0, report["failing"]


def test_a_partly_done_automation_check_does_not_alert_but_a_dead_one_does(
    env: dict[str, str],
) -> None:
    """A PARTIAL daily check is retried on the next tick; only FAILED and DEAD page."""
    _write(env, "worker.log", _line(event="automation.sweep_unhealthy", status="PARTIAL"))
    code, report = _run(env)
    assert code == 0, report["failing"]


def test_a_few_ordinary_face_rejections_do_not_alert(env: dict[str, str]) -> None:
    """Genuine employees fail the camera sometimes: a handful of NO_MATCH / NO_FACE per window
    is the normal baseline, not an alert."""
    _write(
        env,
        "api.log",
        _many("api.log", 8, event="security.face_punch.rejected", reason="NO_FACE")["api.log"],
    )
    code, report = _run(env)
    assert code == 0, report["failing"]


def test_stale_or_failed_backup_fails(env: dict[str, str]) -> None:
    old = (datetime.now(UTC) - timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    Path(env["BACKUP_ROOT"], "postgres", "backup.log").write_text(f"{old} SUCCESS: /x.gz (1M)\n")
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    later = (datetime.now(UTC) + timedelta(seconds=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    Path(env["BACKUP_ROOT"], "minio", "backup.log").write_text(
        f"{now} SUCCESS: /m.gz (1M)\n{later} FAILED: mirror exited non-zero\n"
    )
    code, report = _run(env)
    assert code == 1
    assert {"backup_postgres", "backup_minio"} <= set(report["failing"])


def test_alert_command_receives_the_report_only_on_failure(env: dict[str, str]) -> None:
    sink = Path(env["FAKE_DIR"]) / "alert.json"
    env["HRMS_ALERT_COMMAND"] = f"cat > {sink}"
    _run(env)
    assert not sink.exists()
    _write(env, "ready_code", "1")
    _run(env)
    assert json.loads(sink.read_text())["failing"] == ["api_ready"]


def test_monitor_only_issues_read_only_commands(env: dict[str, str]) -> None:
    _run(env)
    calls = Path(env["FAKE_DIR"], "calls.log").read_text()
    for forbidden in (" restart", " stop", " rm", " down", " kill", "FLUSH", " DEL ", "purge"):
        assert forbidden not in calls


def _run_raw(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60, check=False
    )


def test_expected_one_shot_services_are_not_failures(env: dict[str, str]) -> None:
    """`minio-init` and `migrate` exit by design; they must not page anyone."""
    code, report = _run(env)
    assert code == 0 and "containers_not_running" not in report["failing"]


def test_database_and_redis_outages_surface_through_readiness_and_job_health(
    env: dict[str, str],
) -> None:
    """Database down: readiness 503 and the API logs db_connection errors. Redis down: readiness
    503, the limiter is unavailable and `job_health` exits 2 (cannot reach the broker)."""
    for name, content in {
        "ready_code": "1",
        **_api(event="db_error", error_category="db_pool_exhausted"),
    }.items():
        _write(env, name, content)
    code, report = _run(env)
    assert code == 1 and {"api_ready", "db_connectivity_errors"} <= set(report["failing"])

    _write(
        env,
        "api.log",
        _line(event="http_request", status_code=503, error_code="RATE_LIMITER_UNAVAILABLE"),
    )
    _write(env, "jobs.json", json.dumps({"ok": False, "error": "redis_unavailable"}))
    _write(env, "jobs_code", "2")
    code, report = _run(env)
    assert code == 1
    assert {"api_ready", "job_health", "rate_limiter_unavailable"} <= set(report["failing"])
    assert report["job_health"]["error"] == "redis_unavailable"


def test_worker_stopped_is_caught_by_stale_heartbeat_and_container_state(
    env: dict[str, str],
) -> None:
    _write(env, "jobs_code", "1")
    _write(
        env,
        "jobs.json",
        json.dumps({"ok": False, "checks": [{"name": "scheduler_heartbeat", "ok": False}]}),
    )
    _write(env, "services", "postgres running\nworker exited\n")
    code, report = _run(env)
    assert code == 1
    assert {"job_health", "containers_not_running"} <= set(report["failing"])


def test_unparseable_job_health_output_is_a_failure_not_a_crash(env: dict[str, str]) -> None:
    _write(env, "jobs.json", "Traceback (most recent call last): boom")
    _write(env, "jobs_code", "1")
    code, report = _run(env)
    assert code == 1 and "job_health" in report["failing"]
    assert report["job_health"] == {"ok": False, "error": "job_health_unavailable"}


def test_recovery_after_a_simulated_failure(env: dict[str, str]) -> None:
    _write(env, "ready_code", "1")
    _write(env, "services", "postgres running\nminio exited\n")
    assert _run(env)[0] == 1
    _write(env, "ready_code", "0")
    _write(env, "services", "postgres running\nminio running\n")
    code, report = _run(env)
    assert code == 0 and report["failing"] == []


def test_missing_alert_command_is_stated_not_silent(env: dict[str, str]) -> None:
    env.pop("HRMS_ALERT_COMMAND", None)
    _write(env, "ready_code", "1")
    proc = _run_raw(env)
    assert proc.returncode == 1
    assert json.loads(proc.stdout)["failing"] == ["api_ready"]
    assert '{"alert_delivery":"not_configured"}' in proc.stderr


def test_invalid_alert_command_fails_loudly_and_still_exits_1(env: dict[str, str]) -> None:
    env["HRMS_ALERT_COMMAND"] = "/nonexistent/notify-hrms-oncall"
    _write(env, "ready_code", "1")
    proc = _run_raw(env)
    assert proc.returncode == 1
    json.loads(proc.stdout)  # the report is still produced, untouched by the alert's output
    assert '{"alert_delivery":"failed"}' in proc.stderr


def test_alert_command_failure_exit_code_is_reported(env: dict[str, str]) -> None:
    env["HRMS_ALERT_COMMAND"] = "cat >/dev/null; exit 3"
    _write(env, "ready_code", "1")
    assert '{"alert_delivery":"failed"}' in _run_raw(env).stderr


def test_working_fake_alert_command_is_reported_as_sent(env: dict[str, str]) -> None:
    sink = Path(env["FAKE_DIR"]) / "alert.json"
    env["HRMS_ALERT_COMMAND"] = f"cat > {sink}; echo noisy-stdout"
    _write(env, "ready_code", "1")
    proc = _run_raw(env)
    assert '{"alert_delivery":"sent"}' in proc.stderr
    assert "noisy-stdout" not in proc.stdout  # an alert hook cannot corrupt the JSON report
    assert json.loads(proc.stdout)["failing"] == ["api_ready"]


def test_a_hung_alert_command_is_bounded_by_the_timeout(env: dict[str, str]) -> None:
    env["HRMS_ALERT_COMMAND"] = "cat >/dev/null; sleep 30"
    env["HRMS_ALERT_TIMEOUT"] = "1"
    _write(env, "ready_code", "1")
    started = time.monotonic()
    proc = _run_raw(env)
    assert time.monotonic() - started < 15
    assert proc.returncode == 1 and '{"alert_delivery":"failed"}' in proc.stderr


def test_monitor_never_calls_a_mutating_docker_or_compose_subcommand(env: dict[str, str]) -> None:
    """Allow-list, stricter than the deny-list test above: every recorded call must be one of the
    read-only shapes the monitor is documented to use."""
    _run(env)
    allowed = (
        "compose -f docker-compose.prod.yml exec -T api python -c",
        "compose -f docker-compose.prod.yml exec -T worker python -m hrms.ops.job_health",
        "compose -f docker-compose.prod.yml logs --no-color --no-log-prefix --since",
        "ps ",
        "inspect ",
        "logs --since ",
    )
    verbs = {
        "compose", "ps", "inspect", "restart", "stop", "rm", "kill", "down", "up", "exec", "run",
        "start", "pause", "unpause", "prune", "volume", "network", "system", "image", "container",
        "cp", "commit", "build", "pull", "push", "tag", "rmi", "logs",
    }  # fmt: skip
    # The multi-line `python -c` readiness snippet is logged over several lines; only lines that
    # begin with a docker verb are commands.
    calls = [
        line
        for line in Path(env["FAKE_DIR"], "calls.log").read_text().splitlines()
        if line.split(" ", 1)[0] in verbs
    ]
    assert calls
    unexpected = [c for c in calls if not any(c.startswith(a) for a in allowed)]
    assert not unexpected, unexpected


def test_missing_jq_stops_the_monitor_without_touching_docker(
    env: dict[str, str], tmp_path: Path
) -> None:
    bare = tmp_path / "bin"
    bare.mkdir()
    for tool in ("bash", "dirname"):
        found = shutil.which(tool)
        if found:
            (bare / tool).symlink_to(found)
    env = {**env, "PATH": str(bare)}
    proc = subprocess.run(
        [shutil.which("bash") or "bash", str(SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 2 and json.loads(proc.stdout)["error"] == "jq_not_installed"
    assert not Path(env["FAKE_DIR"], "calls.log").exists()


# --- blind spots found by the 25 Dec 2026 audit: each of these used to report "all OK" ------------
def _error(event: str, **fields: Any) -> dict[str, Any]:
    return {"event": event, "level": "error", **fields}


BLIND_SPOTS: list[tuple[str, dict[str, str], str]] = [
    (
        "one 500 from the database",
        _api(**_error("db_error", status_code=500, error_category="db_error")),
        "error_events",
    ),
    ("one 500 app error", _api(**_error("app_error", error_code="X")), "error_events"),
    ("email given up on", _worker(**_error("email.outbox.abandoned")), "error_events"),
    (
        "attendance recalculation given up on",
        _worker(**_error("attendance_recalc_request_abandoned")),
        "error_events",
    ),
    (
        "attendance calculation not queued",
        _api(**_error("attendance.range_calculation.enqueue_failed")),
        "error_events",
    ),
    (
        "attendance calculation failing in the worker",
        _worker(**_error("attendance.day.calculate", outcome="failed")),
        "error_events",
    ),
    ("work after a save", _api(**_error("post_commit_action_failed")), "error_events"),
    ("automation message", _worker(**_error("automation.delivery_error")), "error_events"),
    ("import row", _worker(**_error("employee_import.row.unexpected_failure")), "error_events"),
    ("liveness check", _api(**_error("face_liveness_unavailable")), "error_events"),
    ("an email that failed on a bug", _api(**_error("email.delivery.failed")), "error_events"),
    ("scheduler error", {"beat.log": _line(**_error("beat_broken"))}, "error_events"),
    (
        "app crashes",
        _many("api.log", 6, **_error("client_error", source="web", kind="render")),
        "client_crashes",
    ),
    (
        "Face++ down",
        _many(
            "api.log", 3, event="http_request", status_code=503, error_code="FACE_PROVIDER_OUTAGE"
        ),
        "face_provider_failures",
    ),
    (
        "Face++ refusing",
        _many(
            "api.log", 3, event="http_request", status_code=502, error_code="FACE_PROVIDER_FAILED"
        ),
        "face_provider_failures",
    ),
    (
        "API process killed for hanging",
        {"api.log": "[2026-12-25 06:00:00 +0000] [1] [CRITICAL] WORKER TIMEOUT (pid:9)\n"},
        "api_process_killed",
    ),
    (
        "API process out of memory",
        {"api.log": "[1] [ERROR] Worker (pid:9) was sent SIGKILL! Perhaps out of memory?\n"},
        "api_process_killed",
    ),
    (
        "a request the browser gave up on",
        _api(event="http_request", status_code=200, duration_ms=230000.0),
        "slow_requests",
    ),
    (
        "nginx gave up on the API",
        _many("nginx.log", 3, status=504, request_id="lost", request_uri="/v1/x"),
        "gateway_errors",
    ),
    (
        "an error inside a request that was refused with a warning",
        {
            "api.log": _line(event="app_error", level="warning", request_id="r1")
            + "\n"
            + _line(**_error("post_commit_action_failed", request_id="r1"))
        },
        "error_events",
    ),
    ("biometric receiver stopped", {"receiver": "b1 exited Exited (1)\n"}, "biometric_receiver"),
    (
        "biometric receiver unhealthy",
        {"receiver": "b1 running Up 2 hours (unhealthy)\n"},
        "biometric_receiver",
    ),
    (
        "biometric receiver cannot store punches",
        {
            "receiver": "b1 running Up 2 hours (healthy)\n",
            "receiver.log": "2026 ERROR biometric_receiver not stored: OperationalError\n",
        },
        "biometric_receiver_errors",
    ),
    (
        "biometric messages refused",
        {
            "receiver": "b1 running Up 2 hours (healthy)\n",
            "receiver.log": "WARNING biometric_receiver rejected: unknown_device\n" * 6,
        },
        "biometric_messages_refused",
    ),
]


@pytest.mark.parametrize(
    ("setup", "failing"), [(s, f) for _n, s, f in BLIND_SPOTS], ids=[n for n, _s, _f in BLIND_SPOTS]
)
def test_a_former_blind_spot_now_fails_its_check(
    env: dict[str, str], setup: dict[str, str], failing: str
) -> None:
    for name, content in setup.items():
        _write(env, name, content)
    code, report = _run(env)
    assert code == 1
    assert report["failing"] == [failing]


QUIET: list[tuple[str, dict[str, str]]] = [
    ("a warning is not an error", _api(event="db_wait_timeout", level="warning")),
    ("one user's crash", _api(**_error("client_error", kind="render"))),
    # The server already logged the 5xx itself; the browser's copy is not a crash.
    (
        "browser copies of server errors",
        _many("api.log", 20, **_error("client_error", kind="api", http_status=500)),
    ),
    ("a slow but finished request", _api(event="http_request", status_code=200, duration_ms=9000)),
    # `celery_task_failed` is the record for this failure and has its own check.
    ("celery's own traceback line", _worker(**_error("Task x raised", logger="celery.app.trace"))),
    ("a healthy biometric receiver", {"receiver": "b1 running Up 2 hours (healthy)\n"}),
    (
        "a 502 the API itself answered",
        {
            "api.log": "\n".join(
                _line(event="http_request", status_code=502, request_id=f"r{i}") for i in range(5)
            ),
            "nginx.log": "\n".join(_line(status=502, request_id=f"r{i}") for i in range(5)),
        },
    ),
]


@pytest.mark.parametrize("setup", [s for _n, s in QUIET], ids=[n for n, _s in QUIET])
def test_ordinary_events_stay_quiet(env: dict[str, str], setup: dict[str, str]) -> None:
    for name, content in setup.items():
        _write(env, name, content)
    code, report = _run(env)
    assert code == 0, report["failing"]


def test_the_report_says_what_broke_and_where(env: dict[str, str]) -> None:
    """The alert has to be enough to start from: error type, page, reference, count."""
    crash = {
        "service": "api",
        "error_category": "unexpected",
        "exception_type": "KeyError",
        "http_method": "GET",
        "http_path": "/v1/payroll/pay-runs/{pay_run_id}",
        "request_id": "req-1",
        "user_id": "u-1",
        "company_id": "c-1",
        "exception": "Traceback ... secret",
    }
    _write(
        env,
        "api.log",
        "\n".join(
            [
                # The service-level record of the same request: one failure, not two.
                _line(**_error("payroll.pay_run.get", outcome="failed", request_id="req-1")),
                _line(**_error("unhandled_exception", reference="ERR-1A2B3C4D", **crash)),
                _line(**_error("unhandled_exception", reference="ERR-99999999", **crash)),
            ]
        ),
    )
    _, report = _run(env)
    assert report["failing"] == ["api_unhandled_exceptions"]
    [example] = report["examples"]
    assert example == {
        "check": "api_unhandled_exceptions",
        "service": "api",
        "event": "unhandled_exception",
        "error": "KeyError",
        "where": "GET /v1/payroll/pay-runs/{pay_run_id}",
        "reference": "ERR-99999999",
        "count": 2,
    }


def test_free_text_messages_never_reach_the_report(env: dict[str, str]) -> None:
    """Library log lines are free text (and carry ids that differ every time)."""
    _write(
        env,
        "worker.log",
        _line(
            **_error("consumer: Cannot connect to redis: Priya", logger="celery.worker.consumer")
        ),
    )
    proc = _run_raw(env)
    assert "Priya" not in proc.stdout
    [example] = json.loads(proc.stdout)["examples"]
    assert example["event"] == "message from celery.worker.consumer"


def test_ids_in_an_nginx_path_are_removed(env: dict[str, str]) -> None:
    path = "/v1/employees/3f2a9c1e-0000-4000-8000-000000000001/documents?q=priya"
    _write(env, "nginx.log", _many("nginx.log", 3, status=504, request_uri=path)["nginx.log"])
    _, report = _run(env)
    [example] = report["examples"]
    assert example["where"] == "/v1/employees/:id/documents" and example["count"] == 3


def test_the_log_window_covers_the_time_between_two_runs(env: dict[str, str]) -> None:
    """The timer fires every 5 minutes and a run takes time; reading exactly 5 minutes of logs left
    a gap in which an error was never seen."""
    timer = (SCRIPT.parent / "systemd" / "hrms-monitor.timer").read_text()
    assert "OnUnitActiveSec=5min" in timer and "AccuracySec=1s" in timer
    _run(env)
    calls = Path(env["FAKE_DIR"], "calls.log").read_text()
    assert "--since 7m " in calls and "--since 5m " not in calls


def test_recovery_is_delivered_once(env: dict[str, str]) -> None:
    sink = Path(env["FAKE_DIR"]) / "alerts.jsonl"
    env["HRMS_ALERT_COMMAND"] = f"cat >> {sink}"
    _write(env, "ready_code", "1")
    _run(env)
    _write(env, "ready_code", "0")
    _run(env)
    _run(env)
    assert [json.loads(line)["ok"] for line in sink.read_text().splitlines()] == [False, True]


def test_an_undelivered_recovery_is_tried_again(env: dict[str, str]) -> None:
    env["HRMS_ALERT_COMMAND"] = "cat >/dev/null; exit 75"
    _write(env, "ready_code", "1")
    assert '{"alert_delivery":"deferred"}' in _run_raw(env).stderr
    _write(env, "ready_code", "0")
    proc = _run_raw(env)
    assert proc.returncode == 0 and '{"alert_delivery":"deferred"}' in proc.stderr
    env["HRMS_ALERT_COMMAND"] = "cat >/dev/null"
    assert '{"alert_delivery":"sent"}' in _run_raw(env).stderr


def _pings(env: dict[str, str]) -> list[str]:
    log = Path(env["FAKE_DIR"], "curl.log")
    return [line.split()[-1] for line in log.read_text().splitlines()] if log.exists() else []


def _with_curl(env: dict[str, str], exit_code: int = 0) -> None:
    bin_dir = Path(env["FAKE_DIR"], "bin")
    bin_dir.mkdir()
    curl = bin_dir / "curl"
    curl.write_text(f'#!/usr/bin/env bash\necho "$*" >> "$FAKE_DIR/curl.log"\nexit {exit_code}\n')
    curl.chmod(0o755)
    env["PATH"] = f"{bin_dir}:{env['PATH']}"


def test_the_ping_says_the_monitor_ran_and_could_tell_someone(env: dict[str, str]) -> None:
    """An outside service raises the alarm when the ping stops. A run that finds problems still
    pings (the email covers those); a run whose alert was not delivered, or held back by the
    hourly mail limit, pings `/fail`."""
    _with_curl(env)
    _run(env)
    assert _pings(env) == []  # off unless configured
    env["HRMS_MONITOR_PING_URL"] = "https://ping.test/abc"
    _run(env)
    _write(env, "ready_code", "1")
    env["HRMS_ALERT_COMMAND"] = "cat >/dev/null"
    _run(env)
    for code in (1, 75):
        env["HRMS_ALERT_COMMAND"] = f"cat >/dev/null; exit {code}"
        _run(env)
    ping = "https://ping.test/abc"
    assert _pings(env) == [ping, ping, f"{ping}/fail", f"{ping}/fail"]


def test_a_failing_ping_changes_nothing(env: dict[str, str]) -> None:
    _with_curl(env, exit_code=7)
    env["HRMS_MONITOR_PING_URL"] = "https://ping.test/abc"
    assert _run(env)[0] == 0
