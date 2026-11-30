"""G3: the Automation Centre HTTP API, served as the `hrms_app` runtime role.

Covers permissions (administrator, view-only HR, nobody, branch-restricted), optimistic locking,
validation, audit rows for every change and retry, company isolation, dry run, history, retry and
statistics, and that no e-mail or channel option is exposed anywhere.
"""

import json
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.automation import support as s

from hrms.modules.automation import engine
from hrms.modules.automation.permissions import AUTOMATION_MANAGE, AUTOMATION_VIEW

pytestmark = pytest.mark.asyncio

API = "/v1/automation"


@pytest.fixture
async def worlds(client: AsyncClient, admin_engine: AsyncEngine) -> AsyncIterator[list[s.World]]:
    made = [await s.make_world(client, admin_engine), await s.make_world(client, admin_engine)]
    try:
        yield made
    finally:
        await s.teardown(admin_engine, made)


async def _audit(admin: AsyncEngine, company_id: Any, action: str) -> list[Any]:
    async with admin.connect() as conn:
        return list(
            (
                await conn.execute(
                    text(
                        "SELECT before_json, after_json, actor_user_id, entity_id FROM audit_log "
                        "WHERE company_id = :c AND action = :a ORDER BY occurred_at"
                    ),
                    {"c": company_id, "a": action},
                )
            ).all()
        )


def _code(resp: Any) -> str:
    return str(resp.json()["error"]["code"])


# ---------------------------------------------------------------------------- grants & permissions


async def test_new_companies_get_the_agreed_default_grants(
    worlds: list[s.World], admin_engine: AsyncEngine
) -> None:
    w = worlds[0]
    async with admin_engine.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT r.code AS role, p.code AS perm, rp.data_scope FROM role_permission rp "
                    "JOIN role r ON r.id = rp.role_id JOIN permission p ON p.id = rp.permission_id "
                    "WHERE r.company_id = :c AND p.code LIKE 'AUTOMATION.%'"
                ),
                {"c": w.company_id},
            )
        ).all()
    got = {(r.role, r.perm, r.data_scope) for r in rows}
    assert got == {
        ("COMPANY_ADMIN", AUTOMATION_VIEW, "COMPANY"),
        ("COMPANY_ADMIN", AUTOMATION_MANAGE, "COMPANY"),
        ("HR_ADMIN", AUTOMATION_VIEW, "COMPANY"),
    }


async def test_view_only_user_can_read_but_never_change(
    worlds: list[s.World], admin_engine: AsyncEngine, client: AsyncClient, app_as_runtime_role: Any
) -> None:
    w = worlds[0]
    hr, _ = await s.scoped_user(w, [AUTOMATION_VIEW])
    await s.add_rule(admin_engine, w, "PROBATION_ENDING", enabled=False)
    execution_id = "00000000-0000-0000-0000-000000000001"
    async with app_as_runtime_role():
        for path in ("/templates", "/templates/PROBATION_ENDING", "/executions", "/stats"):
            assert (await client.get(API + path, headers=hr)).status_code == 200, path
        assert (
            await client.post(API + "/templates/PROBATION_ENDING/dry-run", headers=hr)
        ).status_code == 200
        assert (
            await client.put(API + "/rules/PROBATION_ENDING", headers=hr, json={"params": {}})
        ).status_code == 403
        for action in ("enable", "disable"):
            r = await client.post(
                f"{API}/rules/PROBATION_ENDING/{action}", headers={**hr, "If-Match": "1"}
            )
            assert r.status_code == 403
        assert (
            await client.post(f"{API}/executions/{execution_id}/retry", headers=hr)
        ).status_code == 403


async def test_a_user_without_the_permission_is_refused_everywhere(
    worlds: list[s.World], client: AsyncClient, app_as_runtime_role: Any
) -> None:
    w = worlds[0]
    worker = w.scoped[0][0]
    async with app_as_runtime_role():
        assert (await client.get(API + "/templates", headers=worker)).status_code == 403
        assert (await client.get(API + "/executions", headers=worker)).status_code == 403
        assert (await client.get(API + "/stats", headers=worker)).status_code == 403
        assert (
            await client.put(API + "/rules/PROBATION_ENDING", headers=worker, json={"params": {}})
        ).status_code == 403


async def test_the_guard_refuses_a_branch_restricted_scope() -> None:
    from hrms.core.errors.base import PermissionDeniedError
    from hrms.core.rbac.types import DataScope, DataScopeLevel
    from hrms.modules.automation.router import _company_wide

    company = DataScope(levels=frozenset({DataScopeLevel.COMPANY}))
    assert _company_wide(company) is company
    with pytest.raises(PermissionDeniedError) as err:
        _company_wide(DataScope(levels=frozenset({DataScopeLevel.ASSIGNED_BRANCHES})))
    assert err.value.code == "BRANCH_RESTRICTED_AUTOMATION"


# ----------------------------------------------------------------------------------- the library


async def test_library_lists_the_four_templates_with_forms_and_no_channel_choice(
    worlds: list[s.World], client: AsyncClient, app_as_runtime_role: Any
) -> None:
    async with app_as_runtime_role():
        r = await client.get(API + "/templates", headers=worlds[0].headers)
    assert r.status_code == 200
    data = r.json()["data"]
    assert {t["code"] for t in data} == {
        "MISSING_PUNCH",
        "ABSENCE_PATTERN",
        "PENDING_APPROVAL",
        "PROBATION_ENDING",
    }
    for t in data:
        assert t["rule"] is None and t["last_run"] is None
        assert t["param_schema"]["additionalProperties"] is False
        assert "local_time" in t["param_schema"]["properties"]
        assert t["defaults"]["local_time"]
        assert t["company_timezone"] == "UTC"
        assert t["notification_type"].startswith("AUTOMATION_")
    keys = _all_keys(r.json())
    for forbidden in ("email", "channel", "sms", "whatsapp", "action_code", "actions"):
        assert not [k for k in keys if forbidden in k.lower()], forbidden


def _all_keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _all_keys(v)}
    if isinstance(value, list):
        return {k for v in value for k in _all_keys(v)}
    return set()


async def test_the_published_api_shape_has_no_email_or_channel_field() -> None:
    from entrypoints.api import app

    spec = app.openapi()
    paths = [p for p in spec["paths"] if p.startswith("/v1/automation")]
    assert len(paths) >= 8
    schemas = json.dumps(spec["components"]["schemas"]).lower()
    for name in ("RuleSave", "DryRunRequest", "RuleRead", "ExecutionRead", "TemplateRead"):
        body = json.dumps(spec["components"]["schemas"][name]).lower()
        assert "email" not in body and "channel" not in body and "action_code" not in body, name
    assert "automationaction" not in schemas


# ----------------------------------------------------------------------------- saving & enabling


async def test_rule_lifecycle_is_versioned_validated_and_audited(
    worlds: list[s.World], admin_engine: AsyncEngine, client: AsyncClient, app_as_runtime_role: Any
) -> None:
    w = worlds[0]
    h = w.headers
    url = API + "/rules/MISSING_PUNCH"
    async with app_as_runtime_role():
        created = await client.put(url, headers=h, json={"params": {"lookback_days": 5}})
        assert created.status_code == 200, created.text
        rule = created.json()["data"]
        assert rule["enabled"] is False and rule["version"] == 1
        assert rule["params"]["lookback_days"] == 5 and rule["params"]["local_time"] == "10:30"

        r = await client.put(url, headers=h, json={"params": {"lookback_days": 4}})
        assert r.status_code == 422 and _code(r) == "IF_MATCH_REQUIRED"
        r = await client.put(url, headers={**h, "If-Match": "7"}, json={"params": {}})
        assert r.status_code == 409 and _code(r) == "VERSION_CONFLICT"
        r = await client.put(url, headers={**h, "If-Match": "nope"}, json={"params": {}})
        assert r.status_code == 422

        r = await client.put(
            url, headers={**h, "If-Match": "1"}, json={"params": {"lookback_days": 99}}
        )
        assert r.status_code == 422 and _code(r) == "INVALID_PARAMETERS"
        assert r.json()["error"]["details"][0]["field"] == "lookback_days"
        r = await client.put(
            url, headers={**h, "If-Match": "1"}, json={"params": {"surprise": True}}
        )
        assert r.status_code == 422
        r = await client.put(
            url, headers={**h, "If-Match": "1"}, json={"params": {"local_time": "9am"}}
        )
        assert r.status_code == 422
        r = await client.put(
            url,
            headers={**h, "If-Match": "1"},
            json={"params": {"notify_employee": False, "notify_manager": False}},
        )
        assert r.status_code == 422
        r = await client.put(API + "/rules/NO_SUCH", headers=h, json={"params": {}})
        assert r.status_code == 404
        r = await client.put(url, headers=h, json={"params": {}, "enabled": True})
        assert r.status_code == 422  # enabling is never a side effect of saving

        r = await client.put(
            url, headers={**h, "If-Match": "1"}, json={"params": {"lookback_days": 2}}
        )
        assert r.status_code == 200 and r.json()["data"]["version"] == 2

        r = await client.post(f"{API}/rules/MISSING_PUNCH/enable", headers={**h, "If-Match": "1"})
        assert r.status_code == 409
        r = await client.post(f"{API}/rules/MISSING_PUNCH/enable", headers={**h, "If-Match": "2"})
        assert r.status_code == 200 and r.json()["data"]["enabled"] is True
        assert r.json()["data"]["version"] == 3
        r = await client.post(f"{API}/rules/MISSING_PUNCH/enable", headers={**h, "If-Match": "3"})
        assert r.status_code == 200 and r.json()["data"]["version"] == 3  # already on: no change
        r = await client.post(f"{API}/rules/MISSING_PUNCH/disable", headers={**h, "If-Match": "3"})
        assert r.status_code == 200 and r.json()["data"]["enabled"] is False
        r = await client.post(
            f"{API}/rules/PENDING_APPROVAL/enable", headers={**h, "If-Match": "1"}
        )
        assert r.status_code == 404  # no rule was ever saved for it
        r = await client.post(f"{API}/rules/MISSING_PUNCH/enable", headers=h)
        assert r.status_code == 422  # If-Match is mandatory

    created_rows = await _audit(admin_engine, w.company_id, "AUTOMATION_RULE_CREATED")
    updated = await _audit(admin_engine, w.company_id, "AUTOMATION_RULE_UPDATED")
    enabled = await _audit(admin_engine, w.company_id, "AUTOMATION_RULE_ENABLED")
    disabled = await _audit(admin_engine, w.company_id, "AUTOMATION_RULE_DISABLED")
    assert (len(created_rows), len(updated), len(enabled), len(disabled)) == (1, 1, 1, 1)
    assert created_rows[0].after_json["params"]["lookback_days"] == 5
    assert updated[0].before_json["params"]["lookback_days"] == 5
    assert updated[0].after_json["params"]["lookback_days"] == 2
    assert enabled[0].before_json == {"enabled": False} and enabled[0].after_json["enabled"] is True
    assert disabled[0].after_json["enabled"] is False
    assert all(row.actor_user_id == w.admin_user_id for row in (*created_rows, *updated, *enabled))
    blob = json.dumps([r.after_json for r in (*created_rows, *updated, *enabled, *disabled)])
    assert "Wanda" not in blob and str(w.worker_id) not in blob  # parameters only, never people


async def test_listing_shows_the_saved_rule_and_the_last_run(
    worlds: list[s.World], admin_engine: AsyncEngine, client: AsyncClient, app_as_runtime_role: Any
) -> None:
    w = worlds[0]
    await s.add_employee(
        admin_engine,
        w,
        "Sam Soon",
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=2),
        manager_id=w.manager_id,
    )
    await s.add_rule(admin_engine, w, "PROBATION_ENDING")
    async with app_as_runtime_role():
        await engine.run_company(w.company_id, now=s.NOW)
        r = await client.get(API + "/templates/PROBATION_ENDING", headers=w.headers)
    item = r.json()["data"]
    assert item["rule"]["enabled"] is True
    assert item["last_run"]["status"] == "SUCCEEDED"
    assert item["last_run"]["summary"]["subjects"] == 1
    assert "Sam" not in json.dumps(item["last_run"])  # counts only


async def test_a_real_hr_administrator_sees_counts_and_settings_but_not_people(
    worlds: list[s.World], admin_engine: AsyncEngine, client: AsyncClient, app_as_runtime_role: Any
) -> None:
    """The system HR_ADMIN role is limited to assigned branches everywhere else, but that
    narrowing does not cover AUTOMATION.* codes, so the router withholds people itself."""
    w = worlds[0]
    sam = await s.add_employee(
        admin_engine,
        w,
        "Sam Soon",
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=2),
        manager_id=w.manager_id,
    )
    await s.add_rule(admin_engine, w, "PROBATION_ENDING")
    hr = await s.hr_admin_user(admin_engine, w)
    async with app_as_runtime_role():
        await engine.run_company(w.company_id, now=s.NOW)
        admin_view = (await client.get(API + "/executions?kind=subject", headers=w.headers)).json()
        hr_view = await client.get(API + "/executions", headers=hr)
        assert hr_view.status_code == 200 and hr_view.json()["pagination"]["total"] == 2
        blob = json.dumps(hr_view.json())
        assert str(sam) not in blob and "Sam Soon" not in blob
        people = [r for r in hr_view.json()["data"] if r["subject_type"] != "RULE"]
        assert people[0]["subject_id"] is None and people[0]["details_withheld"] is True
        assert people[0]["status"] == "SUCCEEDED"  # the outcome is still visible
        assert admin_view["data"][0]["subject_id"] == str(sam)
        assert admin_view["data"][0]["subject_name"] == "Sam Soon"
        assert admin_view["data"][0]["details_withheld"] is False

        url = API + "/templates/PROBATION_ENDING/dry-run"
        hr_dry = (await client.post(url, headers=hr, json={"params": {"lead_days": 60}})).json()[
            "data"
        ]
        assert hr_dry["total"] == 1 and hr_dry["items"] == [] and hr_dry["details_withheld"]
        adm_dry = (
            await client.post(url, headers=w.headers, json={"params": {"lead_days": 60}})
        ).json()["data"]
        assert len(adm_dry["items"]) == 1 and adm_dry["details_withheld"] is False

        for path in ("/templates", "/stats"):
            assert (await client.get(API + path, headers=hr)).status_code == 200
        lib = (await client.get(API + "/templates", headers=hr)).json()["data"]
        probation = next(t for t in lib if t["code"] == "PROBATION_ENDING")
        assert probation["rule"]["enabled"] and probation["last_run"]["summary"]["subjects"] == 1
        assert (
            await client.put(API + "/rules/PROBATION_ENDING", headers=hr, json={"params": {}})
        ).status_code == 403


async def test_a_custom_role_granted_view_sees_people_as_granted(
    worlds: list[s.World], admin_engine: AsyncEngine, client: AsyncClient, app_as_runtime_role: Any
) -> None:
    w = worlds[0]
    sam = await s.add_employee(
        admin_engine,
        w,
        "Sam Soon",
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=2),
        manager_id=w.manager_id,
    )
    await s.add_rule(admin_engine, w, "PROBATION_ENDING")
    viewer, _ = await s.scoped_user(w, [AUTOMATION_VIEW])
    async with app_as_runtime_role():
        await engine.run_company(w.company_id, now=s.NOW)
        rows = (await client.get(API + "/executions?kind=subject", headers=viewer)).json()["data"]
    assert rows[0]["subject_id"] == str(sam) and rows[0]["details_withheld"] is False


# ------------------------------------------------------------------------------ company isolation


async def test_companies_cannot_see_or_touch_each_others_rules_and_history(
    worlds: list[s.World], admin_engine: AsyncEngine, client: AsyncClient, app_as_runtime_role: Any
) -> None:
    a, b = worlds
    await s.add_employee(
        admin_engine,
        a,
        "Sam Soon",
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=2),
        manager_id=a.manager_id,
    )
    await s.add_rule(admin_engine, a, "PROBATION_ENDING")
    async with app_as_runtime_role():
        await engine.run_company(a.company_id, now=s.NOW)
        a_exec = (await client.get(API + "/executions", headers=a.headers)).json()["data"]
        assert len(a_exec) == 2  # the sweep and one person
        b_list = await client.get(API + "/executions", headers=b.headers)
        assert b_list.json()["data"] == [] and b_list.json()["pagination"]["total"] == 0
        b_templates = (await client.get(API + "/templates", headers=b.headers)).json()["data"]
        assert all(t["rule"] is None and t["last_run"] is None for t in b_templates)
        victim = next(e["id"] for e in a_exec if e["subject_type"] != "RULE")
        assert (
            await client.post(f"{API}/executions/{victim}/retry", headers=b.headers)
        ).status_code == 404
        # B cannot enable A's rule: it has none of its own, so there is nothing to find.
        r = await client.post(
            f"{API}/rules/PROBATION_ENDING/enable", headers={**b.headers, "If-Match": "1"}
        )
        assert r.status_code == 404
        # And A's token cannot be pointed at B by header.
        r = await client.get(
            API + "/templates", headers={**a.headers, "X-Company-Id": str(b.company_id)}
        )
        assert r.status_code in (400, 401, 403, 404)


# ------------------------------------------------------------------------------------- dry run


async def test_dry_run_previews_without_sending_or_saving(
    worlds: list[s.World], admin_engine: AsyncEngine, client: AsyncClient, app_as_runtime_role: Any
) -> None:
    w = worlds[0]
    await s.add_employee(
        admin_engine,
        w,
        "Sam Soon",
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=30),
        manager_id=w.manager_id,
    )
    url = API + "/templates/PROBATION_ENDING/dry-run"
    tables = (
        "SELECT (SELECT count(*) FROM notification WHERE company_id = :c) + "
        "(SELECT count(*) FROM automation_rule WHERE company_id = :c) + "
        "(SELECT count(*) FROM automation_execution WHERE company_id = :c) + "
        "(SELECT count(*) FROM audit_log WHERE company_id = :c AND action LIKE 'AUTOMATION%') + "
        "(SELECT count(*) FROM email_outbox WHERE company_id = :c)"
    )
    before = await s.count(admin_engine, tables, c=w.company_id)
    async with app_as_runtime_role():
        none = await client.post(url, headers=w.headers, json={"params": {"lead_days": 7}})
        assert none.status_code == 200 and none.json()["data"]["total"] == 0
        wide = await client.post(url, headers=w.headers, json={"params": {"lead_days": 60}})
        d = wide.json()["data"]
        assert d["total"] == 1 and d["truncated"] is False
        assert "Sam Soon" in d["items"][0]["body"] and d["items"][0]["recipient_count"] >= 1
        assert "recipient_user_ids" not in json.dumps(d)
        assert (await client.post(url, headers=w.headers)).status_code == 200  # defaults
        bad = await client.post(url, headers=w.headers, json={"params": {"lead_days": 0}})
        assert bad.status_code == 422 and _code(bad) == "INVALID_PARAMETERS"
        assert (
            await client.post(API + "/templates/NOPE/dry-run", headers=w.headers)
        ).status_code == 404
    assert await s.count(admin_engine, tables, c=w.company_id) == before


# ------------------------------------------------------------- history, retry and statistics


async def test_history_filters_retry_and_statistics(
    worlds: list[s.World],
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    w = worlds[0]
    sam = await s.add_employee(
        admin_engine,
        w,
        "Sam Soon",
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=2),
        manager_id=w.manager_id,
    )
    await s.add_rule(admin_engine, w, "PROBATION_ENDING")
    real = engine.notify
    broken = {"on": True}

    async def flaky(session: Any, **kw: Any) -> int:
        return 0 if broken["on"] else await real(session, **kw)

    monkeypatch.setattr(engine, "notify", flaky)
    h = w.headers
    async with app_as_runtime_role():
        await engine.run_company(w.company_id, now=s.NOW)
        failed = (await client.get(API + "/executions?status=FAILED", headers=h)).json()
        assert failed["pagination"]["total"] == 1
        row = failed["data"][0]
        assert row["subject_type"] == "EMPLOYEE" and row["subject_id"] == str(sam)
        assert row["subject_name"] == "Sam Soon" and row["failure_code"] == "delivery_incomplete"
        assert row["template_code"] == "PROBATION_ENDING" and row["attempt"] == 1

        sweeps = (await client.get(API + "/executions?kind=sweep", headers=h)).json()["data"]
        assert len(sweeps) == 1 and sweeps[0]["subject_type"] == "RULE"
        assert sweeps[0]["status"] == "PARTIAL"
        page1 = (await client.get(API + "/executions?per_page=1&page=1", headers=h)).json()
        assert len(page1["data"]) == 1 and page1["pagination"]["total"] == 2
        assert (await client.get(API + "/executions?status=BOGUS", headers=h)).status_code == 422

        stats = (await client.get(API + "/stats", headers=h)).json()["data"]
        assert stats["by_status"] == {"FAILED": 1}
        assert stats["rules_needing_attention"] == ["PROBATION_ENDING"]

        r = await client.post(f"{API}/executions/{sweeps[0]['id']}/retry", headers=h)
        assert r.status_code == 409 and _code(r) == "NOT_RETRYABLE_SWEEPS_RETRY_AUTOMATICALLY"
        assert (
            await client.post(
                f"{API}/executions/00000000-0000-0000-0000-000000000009/retry", headers=h
            )
        ).status_code == 404

        broken["on"] = False
        ok = await client.post(f"{API}/executions/{row['id']}/retry", headers=h)
        assert ok.status_code == 200, ok.text
        assert ok.json()["data"]["status"] == "SUCCEEDED"
        again = await client.post(f"{API}/executions/{row['id']}/retry", headers=h)
        assert again.status_code == 409 and _code(again) == "NOT_RETRYABLE_NOT_FAILED"

        stats = (await client.get(API + "/stats", headers=h)).json()["data"]
        assert stats["by_status"] == {"SUCCEEDED": 1}
        assert stats["rules_needing_attention"] == []  # the retry closed the day's check

    assert len(await s.notes(admin_engine, w.company_id, "AUTOMATION_PROBATION_ENDING")) == 1
    retried = await _audit(admin_engine, w.company_id, "AUTOMATION_EXECUTION_RETRIED")
    assert len(retried) == 1 and retried[0].after_json == {"outcome": "succeeded"}
    assert str(retried[0].entity_id) == row["id"] and retried[0].actor_user_id == w.admin_user_id
