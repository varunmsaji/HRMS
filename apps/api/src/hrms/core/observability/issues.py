"""Groups the failures in the local log files into a list of distinct issues, for the platform
console's "Issues & health" page.

Read-only and bounded, like `log_reader`: the files are the fixed `ALL_CHANNELS`, only files touched
inside the asked window are opened, and at most `MAX_SCAN_BYTES` are read. Everything returned was
redacted when it was written.

What counts as an issue:

* every error-level record (`errors.log`);
* warnings that mean something did not work: a 5xx answer (an outage is logged as a WARNING, so it
  never reaches `errors.log`), and events named like a failure (`..._failed`, `..._incomplete`). An
  expected refusal, a scheduled retry and a security event are not issues;
* requests slower than `SLOW_REQUEST_MS`: the web app has stopped waiting by then, so the user saw
  an error although the server recorded a success.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from hrms.core.observability.file_sink import MODULE_CHANNELS

MAX_SCAN_BYTES = 400 * 1024 * 1024
MAX_ISSUES = 200
#: The web app's own request timeout (`DEFAULT_TIMEOUT_MS`).
SLOW_REQUEST_MS = 30_000

#: One of these is written for every failed request; anything else logged at error level during the
#: same request is the inner detail of the same failure.
_REQUEST_OUTCOMES = frozenset({"unhandled_exception", "app_error", "db_error", "http_exception"})
_FAILURE_NAME = re.compile(r"(failed|incomplete|timed_out|unavailable|_error|not_queued|_timeout)$")
_FAILURE_EVENTS = frozenset(
    {
        "automation.rule_skipped",
        "automation.sweep_unhealthy",
        "db_pool_exhausted",
        "db_deadlock",
        "db_serialization",
    }
)
_EVENT_NAME = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
_DURATION = re.compile(rb'"duration_ms":\s*(\d+)')
_ID_SEGMENT = re.compile(r"\d")
_VERSION_SEGMENT = re.compile(r"^v\d+$")


@dataclass
class Issue:
    id: str
    kind: str  # server | job | app | email | slow
    severity: str  # error | warning
    service: str
    event: str
    error: str | None
    where: str | None
    count: int = 0
    first_seen: str = ""
    last_seen: str = ""
    #: From the newest record that has them: what to search the logs for.
    reference: str | None = None
    request_id: str | None = None
    #: Company id -> number of records. Records without a company are only in `count`.
    companies: dict[str, int] = field(default_factory=dict)
    users: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class IssueReport:
    issues: list[Issue]
    truncated: bool  # the scan or list limit was hit, so something may be missing


def _is_failure_warning(entry: dict[str, Any]) -> bool:
    event = str(entry.get("event", ""))
    if event.startswith("security."):
        return False
    status = entry.get("status_code")
    if event in _REQUEST_OUTCOMES:
        return isinstance(status, int) and status >= 500
    return event in _FAILURE_EVENTS or bool(_FAILURE_NAME.search(event))


def _tidy(value: object) -> str:
    """Ids out of a path, so the same page groups together. Route templates stay readable."""
    text = str(value)
    if not text.startswith("/"):
        return text[:120]
    parts = [
        part
        if part.startswith("{") or _VERSION_SEGMENT.match(part)
        else (":id" if len(part) >= 24 or _ID_SEGMENT.search(part) else part)
        for part in text.split("?", 1)[0].split("/")
    ]
    return "/".join(parts)[:120]


def _first(entry: dict[str, Any], *names: str) -> Any:
    return next((entry[n] for n in names if entry.get(n) not in (None, "")), None)


def _describe(entry: dict[str, Any], *, slow: bool) -> tuple[str, str, str, str | None, str | None]:
    """(kind, service, event, error, where)"""
    service = str(entry.get("service") or "api")
    event = str(entry.get("event") or "")
    if not _EVENT_NAME.match(event):
        # A library's own message: its text differs every time, so it groups by who logged it.
        event = f"message:{entry.get('logger') or 'unknown'}"[:120]
    if slow:
        kind = "slow"
    elif event == "client_error":
        kind, service = "app", str(entry.get("source") or "app")
    elif event.startswith("email."):
        kind = "email"
    elif service in {"worker", "beat"} or event.startswith("celery_"):
        kind = "job"
    else:
        kind = "server"
    if slow:
        error = None
    elif event == "app_error":
        error = _first(entry, "error_code", "exception_type")
    else:
        error = _first(
            entry, "exception_type", "error_class", "error_code", "error_type", "failure_class",
            "reason", "error_category",
        )  # fmt: skip
    place = _first(
        entry, "http_path", "api_path", "page_path", "task", "task_name", "template", "kind"
    )
    method = _first(entry, "http_method", "api_method")
    where = _tidy(place) if place is not None else None
    if where and method and where.startswith("/"):
        where = f"{method} {where}"
    return kind, service, event, str(error)[:120] if error is not None else None, where


def _slow(raw: bytes) -> bool:
    match = _DURATION.search(raw)
    return match is not None and int(match.group(1)) > SLOW_REQUEST_MS and b'"http_request"' in raw


def _files(directory: Path, channel: str, since: datetime) -> list[Path]:
    pattern = re.compile(rf"{re.escape(channel)}\.log(\.\d+)?")
    found = []
    for path in directory.iterdir():
        if pattern.fullmatch(path.name) and path.is_file():
            stat = path.stat()
            if stat.st_mtime >= since.timestamp():
                found.append((stat.st_mtime, path))
    return [path for _mtime, path in sorted(found, reverse=True)]


def _collect(directory: Path, since: datetime) -> tuple[list[tuple[dict[str, Any], bool]], bool]:
    """Every record that is an issue, once, with whether it is one only for being slow."""
    since_text = since.strftime("%Y-%m-%dT%H:%M:%S")
    found: list[tuple[dict[str, Any], bool]] = []
    seen: set[bytes] = set()  # a warning is written to each module file it belongs to
    scanned = 0
    truncated = False
    for channel in ("errors", *MODULE_CHANNELS):
        try:
            files = _files(directory, channel, since)
        except OSError:
            truncated = True
            continue
        for path in files:
            try:
                scanned += path.stat().st_size
                if scanned > MAX_SCAN_BYTES:
                    return found, True
                with path.open("rb") as handle:
                    for raw in handle:
                        slow = channel == "api" and _slow(raw)
                        # Cheap test first: nearly every line is routine and needs no parsing.
                        if channel != "errors" and not slow and b'"warning"' not in raw:
                            continue
                        try:
                            entry = json.loads(raw)
                        except ValueError:
                            continue  # torn line
                        if not isinstance(entry, dict):
                            continue
                        # A file-sink drop notice has no time of its own: it is as new as the file.
                        if str(entry.get("timestamp") or "~") < since_text:
                            continue
                        if channel != "errors" and not slow:
                            if entry.get("level") != "warning" or not _is_failure_warning(entry):
                                continue
                        digest = hashlib.blake2b(raw.strip(), digest_size=16).digest()
                        if digest not in seen:
                            seen.add(digest)
                            found.append((entry, slow))
            except OSError:
                truncated = True  # rotated away while reading
    return found, truncated


def collect_issues(
    directory: Path, *, since: datetime, company_id: str | None = None
) -> IssueReport:
    """`since` must be in UTC, like the timestamps in the files."""
    records, truncated = _collect(directory, since)
    recorded = {
        str(e["request_id"])
        for e, slow in records
        if not slow and e.get("request_id") and e.get("event") in _REQUEST_OUTCOMES
    }
    groups: dict[tuple[str | None, ...], Issue] = {}
    for entry, slow in records:
        event = entry.get("event")
        if entry.get("logger") == "celery.app.trace":
            continue  # Celery's copy of a failure already recorded as `celery_task_failed`
        if event == "client_error":
            # The app's report of a failed call. Kept only when the server has no record of its own.
            if str(entry.get("client_request_id")) in recorded:
                continue
        elif event not in _REQUEST_OUTCOMES and str(entry.get("request_id")) in recorded:
            continue
        company = str(entry["company_id"]) if entry.get("company_id") else None
        if company_id is not None and company != company_id:
            continue

        described = _describe(entry, slow=slow)
        issue = groups.get(described)
        if issue is None:
            kind, service, name, error, where = described
            digest = hashlib.sha256("|".join(str(p) for p in described).encode()).hexdigest()
            issue = groups[described] = Issue(
                digest[:16], kind, "warning", service, name, error, where
            )
        if not slow and entry.get("level") in {"error", "critical"}:
            issue.severity = "error"
        issue.count += 1
        if company:
            issue.companies[company] = issue.companies.get(company, 0) + 1
        if entry.get("user_id"):
            issue.users.add(str(entry["user_id"]))
        stamp = str(entry.get("timestamp") or "")
        if stamp and (not issue.first_seen or stamp < issue.first_seen):
            issue.first_seen = stamp
        if stamp >= issue.last_seen:
            issue.last_seen = stamp
            if event == "client_error":
                request = entry.get("client_request_id") or entry.get("request_id")
            else:
                request = entry.get("request_id") or entry.get("task_id")
            issue.request_id = str(request) if request else None
            issue.reference = str(entry["reference"]) if entry.get("reference") else None

    issues = sorted(groups.values(), key=lambda i: i.last_seen, reverse=True)
    return IssueReport(issues[:MAX_ISSUES], truncated or len(issues) > MAX_ISSUES)
