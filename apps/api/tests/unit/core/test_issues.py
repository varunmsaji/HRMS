"""Grouping of log records into issues (`core/observability/issues.py`)."""

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from hrms.core.observability.issues import Issue, collect_issues

NOW = datetime.now(UTC)
SINCE = NOW - timedelta(days=7)
COMPANY = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"


def _entry(event: str, level: str = "error", *, hours_ago: float = 1, **extra: Any) -> str:
    stamp = (NOW - timedelta(hours=hours_ago)).isoformat().replace("+00:00", "Z")
    return json.dumps(
        {"event": event, "level": level, "timestamp": stamp, "service": "api", **extra}
    )


def _write(directory: Path, channel: str, *lines: str) -> None:
    (directory / f"{channel}.log").write_text("\n".join(lines) + "\n")


def _issues(directory: Path, **kwargs: Any) -> list[Issue]:
    return collect_issues(directory, since=SINCE, **kwargs).issues


def test_the_same_failure_is_one_issue_with_counts_companies_and_the_newest_reference(
    tmp_path: Path,
) -> None:
    crash = {
        "exception_type": "KeyError", "http_method": "GET", "http_path": "/v1/employees/{id}",
    }  # fmt: skip
    _write(
        tmp_path,
        "errors",
        _entry("unhandled_exception", hours_ago=5, reference="ERR-OLD", request_id="r1",
               company_id=COMPANY, user_id="u1", **crash),
        _entry("unhandled_exception", hours_ago=1, reference="ERR-NEW", request_id="r2",
               company_id=OTHER, user_id="u2", **crash),
        _entry("unhandled_exception", hours_ago=3, reference="ERR-MID", request_id="r3", **crash),
        "{torn line",
    )  # fmt: skip
    (issue,) = _issues(tmp_path)
    assert (issue.kind, issue.severity, issue.count) == ("server", "error", 3)
    assert issue.where == "GET /v1/employees/{id}"
    assert issue.reference == "ERR-NEW" and issue.request_id == "r2"
    assert issue.companies == {COMPANY: 1, OTHER: 1} and issue.users == {"u1", "u2"}
    assert issue.first_seen < issue.last_seen


def test_an_outage_logged_as_a_warning_is_an_issue_and_is_counted_once(tmp_path: Path) -> None:
    outage = {"status_code": 503, "error_code": "FACE_PROVIDER_OUTAGE", "reference": "ERR-1"}
    line = _entry("app_error", "warning", request_id="r1", **outage)
    _write(tmp_path, "api", line)
    _write(tmp_path, "attendance", line)  # the file sink writes it to both
    _write(tmp_path, "app", line)
    (issue,) = _issues(tmp_path)
    assert (issue.error, issue.severity, issue.count) == ("FACE_PROVIDER_OUTAGE", "warning", 1)


def test_expected_refusals_retries_and_security_events_are_not_issues(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "api",
        _entry("attendance.punch.record", "warning", status_code=409, error_code="PUNCH_TOO_SOON"),
        _entry("db_error", "warning", status_code=409),
        _entry("celery_task_retry", "warning", exception_type="TimeoutError"),
        _entry("security.login.failed", "warning"),
        _entry("http_request", "info", status_code=200, duration_ms=120),
    )
    assert _issues(tmp_path) == []


def test_a_warning_named_like_a_failure_is_an_issue_without_being_listed_anywhere(
    tmp_path: Path,
) -> None:
    _write(tmp_path, "background_jobs", _entry("brand_new_thing_failed", "warning"))
    assert [i.event for i in _issues(tmp_path)] == ["brand_new_thing_failed"]


def test_inner_records_and_duplicates_of_one_failed_request_are_not_repeated(
    tmp_path: Path,
) -> None:
    _write(
        tmp_path,
        "errors",
        _entry("storage_write_failed", request_id="r1"),
        _entry("app_error", request_id="r1", status_code=500, error_code="STORAGE"),
        # The app's report of the same failed call.
        _entry("client_error", request_id="r9", client_request_id="r1", error_class="ApiError:500"),
        _entry("Task x raised unexpected", logger="celery.app.trace", service="worker"),
        # The server has no record of this one: a proxy answered.
        _entry("client_error", request_id="r8", client_request_id="r7", source="web",
               error_class="ApiError:502:BAD_GATEWAY", api_path="/employees/:id"),
    )  # fmt: skip
    issues = _issues(tmp_path)
    assert sorted(i.event for i in issues) == ["app_error", "client_error"]
    app = next(i for i in issues if i.event == "client_error")
    assert (app.kind, app.service, app.request_id) == ("app", "web", "r7")


def test_a_slow_request_is_an_issue_although_it_succeeded(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "api",
        _entry("http_request", "info", status_code=200, duration_ms=109_000,
               http_path="/v1/attendance-periods/{period_id}/finalize", http_method="POST"),
        _entry("http_request", "info", status_code=200, duration_ms=30_000),
    )  # fmt: skip
    (issue,) = _issues(tmp_path)
    assert (issue.kind, issue.severity) == ("slow", "warning")


def test_ids_in_a_path_and_library_messages_do_not_split_one_issue(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "errors",
        *(
            _entry("client_error", source="web", error_class="TypeError", page_path=path)
            for path in ("/app/employees/3f2a9b11-0000?q=priya", "/app/employees/77")
        ),
        *(
            _entry(f"Connection {n} to broker lost.", logger="kombu", service="worker")
            for n in (1, 2)
        ),
    )
    issues = _issues(tmp_path)
    assert sorted((i.where, i.event, i.count) for i in issues if i.kind == "app") == [
        ("/app/employees/:id", "client_error", 2)
    ]
    assert [(i.event, i.count) for i in issues if i.kind == "job"] == [("message:kombu", 2)]


def test_window_and_company_filters(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "errors",
        _entry("too_old", hours_ago=24 * 8),
        _entry("mine", company_id=COMPANY),
        _entry("theirs", company_id=OTHER),
        _entry("nobodys"),
    )
    assert {i.event for i in _issues(tmp_path)} == {"mine", "theirs", "nobodys"}
    assert {i.event for i in _issues(tmp_path, company_id=COMPANY)} == {"mine"}


def test_rotated_files_are_read_and_files_older_than_the_window_are_not_opened(
    tmp_path: Path,
) -> None:
    _write(tmp_path, "errors", _entry("live"))
    (tmp_path / "errors.log.1").write_text(_entry("rotated") + "\n")
    stale = tmp_path / "errors.log.2"
    stale.write_text(_entry("in_a_stale_file") + "\n")
    old = (SINCE - timedelta(days=1)).timestamp()
    os.utime(stale, (old, old))
    (tmp_path / "secret.log").write_text(_entry("not_one_of_ours") + "\n")
    assert {i.event for i in _issues(tmp_path)} == {"live", "rotated"}
