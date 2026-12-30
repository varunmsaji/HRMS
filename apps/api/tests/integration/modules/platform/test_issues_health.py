"""Platform console "Issues & health": super admin only, company names, and what health reports."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from httpx import AsyncClient

from hrms.core.config.settings import get_settings
from hrms.core.observability import scrape
from hrms.modules.platform import issues_router

P = "/v1/platform"
#: One time for every line: the copies of a record in several files are identical in real life too.
STAMP = (datetime.now(UTC) - timedelta(minutes=5)).isoformat().replace("+00:00", "Z")


@pytest.fixture
def log_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    monkeypatch.setenv("LOG_TO_FILES", "true")
    get_settings.cache_clear()
    return tmp_path


def _write(directory: Path, channel: str, *entries: dict[str, Any]) -> None:
    lines = [json.dumps({"timestamp": STAMP, "service": "api", **e}) for e in entries]
    (directory / f"{channel}.log").write_text("\n".join(lines) + "\n")


@pytest.mark.parametrize("path", ["issues", "health"])
async def test_only_a_super_admin_may_look(
    client: AsyncClient, plain_platform_admin: Any, make_tenant: Any, log_dir: Path, path: str
) -> None:
    assert (await client.get(f"{P}/{path}")).status_code == 401
    r = await client.get(f"{P}/{path}", headers=plain_platform_admin.headers)
    assert r.status_code == 403
    tenant = await make_tenant()
    r = await client.get(f"{P}/{path}", headers=tenant.headers)
    assert r.status_code in (401, 403)


async def test_issues_name_the_company_and_can_be_filtered_by_it(
    client: AsyncClient, platform_admin: Any, make_tenant: Any, log_dir: Path
) -> None:
    tenant = await make_tenant()
    gone = str(uuid4())
    crash = {"event": "unhandled_exception", "level": "error", "exception_type": "KeyError"}
    _write(
        log_dir,
        "errors",
        {**crash, "request_id": "a", "company_id": str(tenant.company_id)},
        {**crash, "request_id": "b", "company_id": gone},
        {**crash, "request_id": "c"},
    )
    r = await client.get(f"{P}/issues", headers=platform_admin.headers)
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["enabled"] is True and data["truncated"] is False
    (issue,) = data["issues"]
    assert issue["count"] == 3 and issue["count_without_company"] == 1
    assert {c["id"]: c["name"] for c in issue["companies"]} == {
        str(tenant.company_id): tenant.name,
        gone: None,
    }
    r = await client.get(
        f"{P}/issues?company_id={tenant.company_id}", headers=platform_admin.headers
    )
    assert [i["count"] for i in r.json()["data"]["issues"]] == [1]
    assert (
        await client.get(f"{P}/issues?days=31", headers=platform_admin.headers)
    ).status_code == (422)


async def test_says_so_when_no_log_files_are_written(
    client: AsyncClient, platform_admin: Any, log_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LOG_TO_FILES", "false")
    get_settings.cache_clear()
    r = await client.get(f"{P}/issues", headers=platform_admin.headers)
    assert r.json()["data"]["enabled"] is False


async def test_health_reports_jobs_disk_emails_and_a_recent_restart(
    client: AsyncClient, platform_admin: Any, log_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    beat = {"name": "scheduler_heartbeat", "ok": False, "value": 900.0, "threshold": 300}
    monkeypatch.setattr(scrape, "_probe_jobs_sync", lambda: {"checks": [beat]})
    started = datetime.now(UTC) - timedelta(hours=2)
    monkeypatch.setattr(issues_router, "_server_started_at", lambda: started)
    r = await client.get(f"{P}/health", headers=platform_admin.headers)
    assert r.status_code == 200, r.text
    checks = {c["key"]: c for c in r.json()["data"]["checks"]}
    assert checks["database"]["status"] == checks["redis"]["status"] == "ok"
    assert checks["scheduler_heartbeat"]["status"] == "problem"
    assert checks["scheduler_heartbeat"]["value"] == 900
    assert checks["server_started"]["status"] == "warning"
    assert {"emails_late", "emails_failed_24h", "disk_used_percent"} <= checks.keys()


async def test_health_says_unknown_when_jobs_cannot_be_read(
    client: AsyncClient, platform_admin: Any, log_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(scrape, "_probe_jobs_sync", lambda: None)
    r = await client.get(f"{P}/health", headers=platform_admin.headers)
    checks = {c["key"]: c["status"] for c in r.json()["data"]["checks"]}
    assert checks["background_jobs"] == "unknown"


async def test_a_reference_is_found_in_every_log_file_once(
    client: AsyncClient, platform_admin: Any, log_dir: Path
) -> None:
    outage = {"event": "app_error", "level": "warning", "status_code": 503, "reference": "ERR-0A1B"}
    _write(log_dir, "api", outage)
    _write(log_dir, "app", outage)
    crash = {"event": "unhandled_exception", "level": "error", "reference": "ERR-0A1C"}
    _write(log_dir, "platform", {**crash, "exception": "[traceback in errors.log]"})
    _write(log_dir, "errors", {**crash, "exception": "Traceback ... KeyError"})
    h = platform_admin.headers
    url = f"{P}/logs/entries"
    assert (await client.get(f"{url}?channel=errors&q=ERR-0A1B", headers=h)).json()["data"][
        "entries"
    ] == []
    found = (await client.get(f"{url}?channel=all&q=err-0a1b", headers=h)).json()["data"]
    assert [e["event"] for e in found["entries"]] == ["app_error"]
    found = (await client.get(f"{url}?channel=all&q=ERR-0A1C", headers=h)).json()["data"]
    assert [e["exception"] for e in found["entries"]] == ["Traceback ... KeyError"]


async def test_all_files_pages_through_without_losing_or_repeating_a_record(
    client: AsyncClient, platform_admin: Any, log_dir: Path
) -> None:
    for n, channel in enumerate(("errors", "api", "leave", "api", "leave")):
        with (log_dir / f"{channel}.log").open("a") as f:
            stamp = f"2026-10-20T10:0{n}:00Z"
            f.write(json.dumps({"timestamp": stamp, "level": "error", "event": f"e{n}"}) + "\n")
    seen: list[str] = []
    before = ""
    for _ in range(10):
        r = await client.get(
            f"{P}/logs/entries?channel=all&limit=2{before}", headers=platform_admin.headers
        )
        page = r.json()["data"]
        seen += [e["event"] for e in page["entries"] if e["event"].startswith("e")]
        if not page["next_before"]:
            break
        before = f"&before={page['next_before']}"
    assert [e for e in seen if len(e) == 2] == ["e4", "e3", "e2", "e1", "e0"]
