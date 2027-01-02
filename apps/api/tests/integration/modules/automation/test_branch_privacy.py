"""What the system HR and branch-manager roles may see of runs, at the API.

Three people are exercised (`WHO`): a branch-limited HR administrator (assigned a branch), a
branch manager, and a company-wide HR administrator (no branch assignment).

* All three: no history rows, no previews, no counts of any size (zero and "fewer than five"
  included), no names, ids or message text, and no retry. The refusal is made by a dependency
  before any lookup, so no page number, filter, template code or execution id changes it.
* Company-wide HR: additionally sees each rule's last-run status (not its counts).
* Branch-limited HR and branch managers: see no run status either, only rule settings.

Automation records are not attributed to a branch, so no branch-scoped figure exists to give.

Everything here goes through the HTTP API as the real `hrms_app` runtime role. The company
administrator keeps full access.
"""

import json
from datetime import date, timedelta
from typing import Any

import pytest
from httpx import AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.automation import support as s
from tests.integration.modules.automation.test_api import API, _code, worlds  # noqa: F401

from hrms.modules.automation import engine
from hrms.modules.automation.permissions import AUTOMATION_MANAGE

pytestmark = pytest.mark.asyncio

WHO: dict[str, dict[str, Any]] = {
    "hr_branch_limited": {"role_code": "HR_ADMIN", "branched": True},
    "branch_manager": {"role_code": "BRANCH_MANAGER"},
    "hr_company_wide": {"role_code": "HR_ADMIN"},
}
RESTRICTED = "AUTOMATION_DETAILS_RESTRICTED"
UNKNOWN_ID = "00000000-0000-0000-0000-00000000dead"


async def _seed(
    admin: AsyncEngine, w: s.World, people: int = 6, *, probation_end: date | None = None
) -> list[str]:
    """Probation employees (more than five, so a suppression floor could not hide the count) and
    one executed day of history."""
    names = []
    for i in range(people):
        name = f"Person Number{i}"
        names.append(name)
        await s.add_employee(
            admin,
            w,
            name,
            status="PROBATION",
            probation_end=probation_end or s.TODAY + timedelta(days=2),
            manager_id=w.manager_id,
        )
    await s.add_rule(admin, w, "PROBATION_ENDING")
    return names


def _refusal(r: Response) -> dict[str, Any]:
    """The part of a refusal that must be identical whatever was asked."""
    assert r.status_code == 403, (r.status_code, r.text[:200])
    err = r.json()["error"]
    assert err["code"] == RESTRICTED
    return {"code": err["code"], "message": err["message"], "details": err.get("details")}


@pytest.mark.parametrize("who", list(WHO))
async def test_history_in_every_form_is_refused_identically(
    who: str,
    worlds: list[s.World],  # noqa: F811
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    w = worlds[0]
    names = await _seed(admin_engine, w)
    hr = await s.hr_admin_user(admin_engine, w, **WHO[who])
    async with app_as_runtime_role():
        await engine.run_company(w.company_id, now=s.NOW)
        admin_rows = (await client.get(API + "/executions", headers=w.headers)).json()
        assert admin_rows["pagination"]["total"] == 7  # six people and the day's check
        some_id = admin_rows["data"][0]["id"]

        queries = [
            "",
            "?kind=subject",
            "?kind=sweep",
            "?status=FAILED",
            "?status=SUCCEEDED",
            "?template_code=PROBATION_ENDING",
            "?template_code=NO_SUCH_TEMPLATE",
            "?page=1&page_size=1",
            "?page=2&page_size=2",
            "?page=9999",
            "?status=NOT_A_STATUS",  # an invalid filter is refused the same way, not as a 422
            "?kind=bogus&page=-3",
            "?date_from=2026-01-01&date_to=2026-12-31",
            "?date_from=2030-01-01",
            "?date_from=not-a-date",  # a malformed date is refused the same way, not as a 422
        ]
        seen = []
        for q in queries:
            r = await client.get(API + "/executions" + q, headers=hr)
            seen.append(_refusal(r))
            blob = r.text
            assert some_id not in blob and "Person Number" not in blob
            assert "pagination" not in r.json() and "total" not in blob
        assert all(x == seen[0] for x in seen)
        assert not any(n in json.dumps(seen) for n in names)


@pytest.mark.parametrize("who", list(WHO))
async def test_previews_are_refused_whatever_the_template_or_parameters(
    who: str,
    worlds: list[s.World],  # noqa: F811
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    w = worlds[0]
    # A preview looks ahead from the real date, not from the fixed `s.TODAY`.
    await _seed(admin_engine, w, probation_end=date.today() + timedelta(days=2))
    hr = await s.hr_admin_user(admin_engine, w, **WHO[who])
    async with app_as_runtime_role():
        responses = [
            await client.post(API + "/templates/PROBATION_ENDING/dry-run", headers=hr),
            await client.post(
                API + "/templates/PROBATION_ENDING/dry-run",
                headers=hr,
                json={"params": {"lead_days": 60}},
            ),
            await client.post(
                API + "/templates/PROBATION_ENDING/dry-run",
                headers=hr,
                json={"params": {"lead_days": "not a number"}},
            ),
            await client.post(API + "/templates/NO_SUCH_TEMPLATE/dry-run", headers=hr),
            await client.post(API + "/templates/MISSING_PUNCH/dry-run", headers=hr, json={}),
        ]
        seen = [_refusal(r) for r in responses]
        assert all(x == seen[0] for x in seen)
        for r in responses:
            assert "total" not in r.text and "Person Number" not in r.text
        # The administrator's preview is unchanged.
        ok = await client.post(
            API + "/templates/PROBATION_ENDING/dry-run",
            headers=w.headers,
            json={"params": {"lead_days": 60}},
        )
        assert ok.status_code == 200 and ok.json()["data"]["total"] == 6
        assert len(ok.json()["data"]["items"]) == 6


@pytest.mark.parametrize("who", list(WHO))
async def test_statistics_and_the_library_carry_no_counts(
    who: str,
    worlds: list[s.World],  # noqa: F811
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    w = worlds[0]
    names = await _seed(admin_engine, w)
    hr = await s.hr_admin_user(admin_engine, w, **WHO[who])
    sees_status = who == "hr_company_wide"
    async with app_as_runtime_role():
        await engine.run_company(w.company_id, now=s.NOW)
        adm_stats = (await client.get(API + "/stats", headers=w.headers)).json()["data"]
        assert adm_stats["by_status"] == {"SUCCEEDED": 6} and adm_stats["visibility"] == "full"

        for q in ("", "?days=1", "?days=180"):
            r = await client.get(API + "/stats" + q, headers=hr)
            assert r.status_code == 200
            data = r.json()["data"]
            assert data["by_status"] == {}  # no count of any size, zero included
            assert data["visibility"] == ("status" if sees_status else "none")
            assert data["rules_needing_attention"] == []
        assert (await client.get(API + "/stats?days=0", headers=hr)).status_code == 422  # unchanged

        for path in ("/templates", "/templates/PROBATION_ENDING"):
            r = await client.get(API + path, headers=hr)
            assert r.status_code == 200
            blob = r.text
            assert "Person Number" not in blob and not any(n in blob for n in names)
            body = r.json()["data"]
            rows = body if isinstance(body, list) else [body]
            probation = next(t for t in rows if t["code"] == "PROBATION_ENDING")
            assert probation["rule"]["enabled"] is True  # settings are visible to all three
            if sees_status:
                assert probation["last_run"]["status"] == "SUCCEEDED"
                assert probation["last_run"]["summary"] == {}  # never the counts
            else:
                assert probation["last_run"] is None  # no run status at all
        adm = (await client.get(API + "/templates/PROBATION_ENDING", headers=w.headers)).json()
        assert adm["data"]["last_run"]["summary"]["subjects"] == 6


@pytest.mark.parametrize("who", list(WHO))
async def test_retry_is_refused_even_when_manage_was_granted(
    who: str,
    worlds: list[s.World],  # noqa: F811
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    """Holding AUTOMATION.MANAGE through an extra grant does not unlock people: a retry answers
    with the run, and a 404 versus a 409 would say which ids exist."""
    w = worlds[0]
    await _seed(admin_engine, w)
    hr = await s.hr_admin_user(admin_engine, w, **WHO[who], extra_permissions=(AUTOMATION_MANAGE,))
    async with app_as_runtime_role():
        await engine.run_company(w.company_id, now=s.NOW)
        real = (await client.get(API + "/executions", headers=w.headers)).json()["data"][0]["id"]
        seen = [
            _refusal(await client.post(API + f"/executions/{i}/retry", headers=hr))
            for i in (real, UNKNOWN_ID)
        ]
        assert seen[0] == seen[1]
        # The administrator still gets the normal answers (409 for a run that did not fail).
        assert (
            await client.post(API + f"/executions/{real}/retry", headers=w.headers)
        ).status_code == 409


@pytest.mark.parametrize("who", list(WHO))
async def test_the_error_bodies_leak_nothing(
    who: str,
    worlds: list[s.World],  # noqa: F811
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    w = worlds[0]
    names = await _seed(admin_engine, w)
    hr = await s.hr_admin_user(admin_engine, w, **WHO[who])
    async with app_as_runtime_role():
        await engine.run_company(w.company_id, now=s.NOW)
        probes = [
            await client.get(API + "/executions", headers=hr),
            await client.get(API + "/executions?status=DEAD&page=7", headers=hr),
            await client.post(API + "/templates/PROBATION_ENDING/dry-run", headers=hr),
            await client.post(API + f"/executions/{UNKNOWN_ID}/retry", headers=hr),
        ]
    for r in probes:
        text_ = r.text
        assert r.status_code == 403
        assert not any(n in text_ for n in names)
        assert "traceback" not in text_.lower() and "automation_execution" not in text_


async def test_the_company_administrator_keeps_every_authorised_view(
    worlds: list[s.World],  # noqa: F811
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    w = worlds[0]
    await _seed(admin_engine, w)
    async with app_as_runtime_role():
        await engine.run_company(w.company_id, now=s.NOW)
        rows = await client.get(API + "/executions?kind=subject&page_size=100", headers=w.headers)
        assert rows.status_code == 200 and rows.json()["pagination"]["total"] == 6
        assert rows.json()["data"][0]["subject_name"].startswith("Person Number")
        assert (
            await client.post(API + "/templates/PROBATION_ENDING/dry-run", headers=w.headers)
        ).status_code == 200
        assert (await client.get(API + "/stats", headers=w.headers)).status_code == 200


async def test_branch_limited_hr_of_one_company_gets_nothing_of_another(
    worlds: list[s.World],  # noqa: F811
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    a, b = worlds[0], worlds[1]
    await _seed(admin_engine, b)
    hr_a = await s.hr_admin_user(admin_engine, a)
    async with app_as_runtime_role():
        await engine.run_company(b.company_id, now=s.NOW)
        stats = (await client.get(API + "/stats", headers=hr_a)).json()["data"]
        listing = (await client.get(API + "/templates", headers=hr_a)).json()["data"]
        refused = await client.get(API + "/executions", headers=hr_a)
    assert stats["by_status"] == {} and stats["visibility"] == "status"
    assert refused.status_code == 403
    assert all(t["last_run"] is None and t["rule"] is None for t in listing)


async def _set_zone(admin: AsyncEngine, w: s.World, zone: str) -> None:
    from sqlalchemy import text

    async with admin.begin() as conn:
        await conn.execute(
            text("UPDATE company SET timezone = :z WHERE id = :c"), {"z": zone, "c": w.company_id}
        )


async def test_an_unusable_timezone_is_visible_to_administrators_and_never_a_success(
    worlds: list[s.World],  # noqa: F811
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    w = worlds[0]
    await _seed(admin_engine, w)
    hr = await s.hr_admin_user(admin_engine, w)
    limited = await s.hr_admin_user(admin_engine, w, branched=True)
    await _set_zone(admin_engine, w, "Not/AZone")
    async with app_as_runtime_role():
        for minutes in (0, 15, 30):  # three ticks, one warning
            await engine.run_company(w.company_id, now=s.NOW + timedelta(minutes=minutes))

        lib = (await client.get(API + "/templates", headers=w.headers)).json()["data"]
        probation = next(t for t in lib if t["code"] == "PROBATION_ENDING")
        assert probation["last_run"]["status"] == "SKIPPED"
        assert probation["last_run"]["skip_reason"] == "no_valid_company_timezone"
        stats = (await client.get(API + "/stats", headers=w.headers)).json()["data"]
        assert stats["rules_needing_attention"] == ["PROBATION_ENDING"]
        assert stats["by_status"] == {}  # nobody was notified

        history = (await client.get(API + "/executions?kind=sweep", headers=w.headers)).json()
        assert history["pagination"]["total"] == 1
        row = history["data"][0]
        assert row["status"] == "SKIPPED" and row["skip_reason"] == "no_valid_company_timezone"

        preview = await client.post(API + "/templates/PROBATION_ENDING/dry-run", headers=w.headers)
        assert preview.status_code == 422 and _code(preview) == "COMPANY_TIMEZONE_UNAVAILABLE"

        # The marker's date is the UTC day it was noticed, and the API says so.
        assert row["date_is_utc_detection"] is True
        assert probation["last_run"]["date_is_utc_detection"] is True

        # A company-wide HR administrator sees that the rule cannot run (status only); a
        # branch-limited one sees nothing about runs; neither sees history or counts.
        hr_stats = (await client.get(API + "/stats", headers=hr)).json()["data"]
        assert hr_stats["rules_needing_attention"] == ["PROBATION_ENDING"]
        assert hr_stats["by_status"] == {} and hr_stats["visibility"] == "status"
        assert (await client.get(API + "/executions", headers=hr)).status_code == 403
        limited_stats = (await client.get(API + "/stats", headers=limited)).json()["data"]
        assert (
            limited_stats["rules_needing_attention"] == [] and limited_stats["visibility"] == "none"
        )
        limited_lib = (await client.get(API + "/templates", headers=limited)).json()["data"]
        assert all(t["last_run"] is None for t in limited_lib)
        assert (await client.get(API + "/executions", headers=limited)).status_code == 403

        # Fixed: the rule runs for the company-local date and the warning clears.
        await _set_zone(admin_engine, w, "UTC")
        await engine.run_company(w.company_id, now=s.NOW + timedelta(minutes=45))
        stats = (await client.get(API + "/stats", headers=w.headers)).json()["data"]
        assert stats["rules_needing_attention"] == []
        assert stats["by_status"] == {"SUCCEEDED": 6}
        lib = (await client.get(API + "/templates", headers=w.headers)).json()["data"]
        last = next(t for t in lib if t["code"] == "PROBATION_ENDING")["last_run"]
        assert last["status"] == "SUCCEEDED" and last["date_is_utc_detection"] is False
