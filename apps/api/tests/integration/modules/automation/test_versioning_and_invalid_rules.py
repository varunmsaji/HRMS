# ruff: noqa: F811 - the fixtures are imported and used as test parameters
"""F-03 and F-04: a version change never resends, and a rule that cannot run says so.

The idempotency identity no longer contains the template version (see `engine._key`), so a bump
cannot re-key the day's work. The version is kept as metadata and gated: a rule saved under another
version than the code supports is switched off and audited, and needs an administrator to turn it
on again. Every other reason a stored rule cannot run (unknown template, parameters that no longer
validate, a malformed configuration) leaves a visible, once-a-day `SKIPPED` marker and sends
nothing; correcting the rule lets it run normally.
"""

import json
from dataclasses import replace
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.automation import support as s
from tests.integration.modules.automation.test_api import API, worlds  # noqa: F401
from tests.integration.modules.automation.test_engine import (
    NOW,
    TODAY,
    FakeTemplate,
    OtherTemplate,
    _count_notify,
    _execs,
    _make_rule,
    _notes,
    _register,  # noqa: F401 - autouse fixture: registers the test templates
    _subjects,
    made,  # noqa: F401 - fixture
)

from hrms.modules.automation import catalogue, engine

pytestmark = pytest.mark.asyncio


async def _rule_row(admin: AsyncEngine, rule_id: UUID) -> Any:
    async with admin.connect() as conn:
        return (
            (
                await conn.execute(
                    text("SELECT * FROM automation_rule WHERE id = :i"), {"i": rule_id}
                )
            )
            .mappings()
            .one()
        )


async def _audits(admin: AsyncEngine, company_id: UUID, action: str) -> list[Any]:
    async with admin.connect() as conn:
        return list(
            (
                await conn.execute(
                    text(
                        "SELECT actor_user_id, before_json, after_json FROM audit_log "
                        "WHERE company_id = :c AND action = :a"
                    ),
                    {"c": company_id, "a": action},
                )
            ).mappings()
        )


async def _administrator_turns_it_on(
    admin: AsyncEngine, rule_id: UUID, template_version: int
) -> None:
    """What `POST /rules/{code}/enable` does to the row: on, and re-stamped to the version the
    settings were just validated against."""
    async with admin.begin() as conn:
        await conn.execute(
            text(
                "UPDATE automation_rule SET enabled = true, template_version = :v, "
                "version = version + 1 WHERE id = :i"
            ),
            {"v": template_version, "i": rule_id},
        )


def _markers(rows: list[Any], reason: str | None = None) -> list[Any]:
    return [
        r
        for r in rows
        if r["status"] == "SKIPPED" and (reason is None or r["skip_reason"] == reason)
    ]


# ------------------------------------------------------------------------------------------ F-03


async def test_a_version_change_does_not_resend_what_was_already_sent(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 2)
    rule_id = await _make_rule(admin_engine, t.company_id)
    calls = _count_notify(monkeypatch)
    async with app_as_runtime_role():
        first = await engine.run_company(t.company_id, now=NOW)
    assert first.outcomes == {"succeeded": 2}
    keys_before = {r["idempotency_key"] for r in await _execs(admin_engine, t.company_id)}

    monkeypatch.setattr(FakeTemplate, "version", 2)  # the template moves on
    async with app_as_runtime_role():
        blocked = await engine.run_company(t.company_id, now=NOW + timedelta(minutes=15))
    assert blocked.rules_run == 0 and blocked.outcomes["unsupported_template_version"] == 1
    assert await _notes(admin_engine, t.company_id) == 2 and len(calls) == 2

    await _administrator_turns_it_on(admin_engine, rule_id, 2)
    async with app_as_runtime_role():
        resumed = await engine.run_company(t.company_id, now=NOW + timedelta(minutes=30))
    # Same business date, same identities: the finished sweep is simply not claimable again.
    assert resumed.outcomes == {"sweep_not_claimed": 1}
    assert await _notes(admin_engine, t.company_id) == 2 and len(calls) == 2
    keys_after = {r["idempotency_key"] for r in await _execs(admin_engine, t.company_id)}
    assert keys_before <= keys_after  # nothing was re-keyed; only a marker was added
    assert len(keys_after - keys_before) == 1


async def test_a_rule_under_another_version_is_switched_off_audited_and_visible(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 2)
    rule_id = await _make_rule(admin_engine, t.company_id)
    monkeypatch.setattr(FakeTemplate, "version", 2)
    async with app_as_runtime_role():
        for minutes in (0, 15, 30):  # three ticks: one marker, one audit row
            summary = await engine.run_company(t.company_id, now=NOW + timedelta(minutes=minutes))
            assert summary.rules_run == 0
    assert await _notes(admin_engine, t.company_id) == 0  # it did not execute silently
    row = await _rule_row(admin_engine, rule_id)
    assert row["enabled"] is False and row["template_version"] == 1
    audits = await _audits(admin_engine, t.company_id, "AUTOMATION_RULE_DISABLED_TEMPLATE_VERSION")
    assert len(audits) == 1 and audits[0]["actor_user_id"] is None  # the system, once
    assert audits[0]["before_json"] == {"enabled": True, "template_version": 1}
    assert audits[0]["after_json"]["supported_template_version"] == 2
    markers = _markers(await _execs(admin_engine, t.company_id), "unsupported_template_version")
    assert len(markers) == 1 and markers[0]["rule_id"] == rule_id
    assert markers[0]["business_date"] == TODAY  # a company business date, not a UTC observation


async def test_a_historical_execution_stays_interpretable_after_the_template_updates(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    rule_id = await _make_rule(admin_engine, t.company_id)
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW)
    monkeypatch.setattr(FakeTemplate, "version", 2)
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW + timedelta(minutes=15))  # switched off
    await _administrator_turns_it_on(admin_engine, rule_id, 2)
    tomorrow = NOW + timedelta(days=1)
    FakeTemplate.subjects = [
        replace(sub, period=(TODAY + timedelta(days=1)).isoformat())
        for sub in FakeTemplate.subjects
    ]
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=tomorrow)
    rows = [r for r in await _execs(admin_engine, t.company_id) if r["status"] != "SKIPPED"]
    versions = {
        (r["business_date"], r["subject_type"]): r["trace"]["template_version"] for r in rows
    }
    assert versions[(TODAY, "RULE")] == 1 and versions[(TODAY, "EMPLOYEE")] == 1
    assert versions[(TODAY + timedelta(days=1), "RULE")] == 2
    assert versions[(TODAY + timedelta(days=1), "EMPLOYEE")] == 2
    # The earlier rows were never rewritten by the later run.
    assert {r["trace"]["template_version"] for r in rows if r["business_date"] == TODAY} == {1}


async def test_a_failed_subject_keeps_its_safe_retry_across_a_version_change(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 2)
    rule_id = await _make_rule(admin_engine, t.company_id)
    broken = engine.subject_key(rule_id, FakeTemplate.subjects[0])
    fault = {"on": True}
    calls = _count_notify(monkeypatch, fail_for=lambda key: fault["on"] and key == f"AUTO:{broken}")
    async with app_as_runtime_role():
        first = await engine.run_company(t.company_id, now=NOW)
    assert first.outcomes == {"succeeded": 1, "failed": 1}
    assert await _notes(admin_engine, t.company_id) == 1

    monkeypatch.setattr(FakeTemplate, "version", 2)
    calls.clear()
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW + timedelta(minutes=15))  # switched off
    assert await _notes(admin_engine, t.company_id) == 1 and calls == []
    await _administrator_turns_it_on(admin_engine, rule_id, 2)
    fault["on"] = False  # the fault is gone
    async with app_as_runtime_role():
        later = await engine.run_company(t.company_id, now=NOW + timedelta(minutes=30))
    # Only the failed person is attempted again, and exactly once more; the delivered one is done.
    assert later.outcomes == {"done": 1, "succeeded": 1}
    assert await _notes(admin_engine, t.company_id) == 2
    assert len(calls) == 1  # one attempt, for the failed person only
    rows = await _execs(admin_engine, t.company_id, "EMPLOYEE")
    assert {r["status"] for r in rows} == {"SUCCEEDED"}


async def test_retrying_a_finished_action_after_a_version_change_sends_nothing(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    rule_id = await _make_rule(admin_engine, t.company_id)
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW)
    (subject_row,) = await _execs(admin_engine, t.company_id, "EMPLOYEE")
    async with admin_engine.begin() as conn:  # the status write was lost; the action says SUCCEEDED
        await conn.execute(
            text("UPDATE automation_execution SET status = 'DEAD', attempt = 3 WHERE id = :i"),
            {"i": subject_row["id"]},
        )
    monkeypatch.setattr(FakeTemplate, "version", 2)
    await _administrator_turns_it_on(admin_engine, rule_id, 2)
    calls = _count_notify(monkeypatch)
    async with app_as_runtime_role():
        outcome = await engine.retry_execution(t.company_id, subject_row["id"], now=NOW)
    assert outcome == "succeeded" and calls == []
    assert await _notes(admin_engine, t.company_id) == 1


async def test_concurrent_ticks_after_a_version_change_still_send_exactly_once(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio

    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 3)
    rule_id = await _make_rule(admin_engine, t.company_id)
    monkeypatch.setattr(FakeTemplate, "version", 2)
    await _administrator_turns_it_on(admin_engine, rule_id, 2)  # already reviewed for version 2
    calls = _count_notify(monkeypatch)
    async with app_as_runtime_role():
        results = await asyncio.gather(
            *(engine.run_company(t.company_id, now=NOW) for _ in range(6))
        )
    assert await _notes(admin_engine, t.company_id) == 3 and len(set(calls)) == 3
    assert sum(r.rules_run for r in results) == 1


async def test_the_outdated_flag_and_the_enable_path_through_the_api(
    worlds: list[s.World],  # noqa: F811
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    w = worlds[0]
    await s.add_rule(admin_engine, w, "PROBATION_ENDING")
    monkeypatch.setattr(catalogue.ProbationEndingTemplate, "version", 2)
    async with app_as_runtime_role():
        lib = (await client.get(API + "/templates", headers=w.headers)).json()["data"]
        probation = next(x for x in lib if x["code"] == "PROBATION_ENDING")
        assert probation["rule"]["outdated"] is True and probation["rule"]["template_version"] == 1
        stats = (await client.get(API + "/stats", headers=w.headers)).json()["data"]
        assert "PROBATION_ENDING" in stats["rules_needing_attention"]

        await engine.run_company(w.company_id, now=s.NOW)  # the scheduler switches it off
        probation = next(
            x
            for x in (await client.get(API + "/templates", headers=w.headers)).json()["data"]
            if x["code"] == "PROBATION_ENDING"
        )
        assert probation["rule"]["enabled"] is False and probation["rule"]["outdated"] is True
        assert probation["last_run"]["status"] == "SKIPPED"
        assert probation["last_run"]["skip_reason"] == "unsupported_template_version"
        assert probation["last_run"]["date_is_utc_detection"] is False
        stats = (await client.get(API + "/stats", headers=w.headers)).json()["data"]
        assert "PROBATION_ENDING" in stats["rules_needing_attention"]  # off, still flagged

        enabled = await client.post(
            API + "/rules/PROBATION_ENDING/enable",
            headers={**w.headers, "If-Match": str(probation["rule"]["version"])},
        )
        assert enabled.status_code == 200, enabled.text
        rule = enabled.json()["data"]
        assert rule["enabled"] is True and rule["outdated"] is False
        assert rule["template_version"] == 2
        stats = (await client.get(API + "/stats", headers=w.headers)).json()["data"]
        assert stats["rules_needing_attention"] == []
    audited = await _audits(admin_engine, w.company_id, "AUTOMATION_RULE_ENABLED")
    assert audited[0]["before_json"]["template_version"] == 1
    assert audited[0]["after_json"]["template_version"] == 2


# ------------------------------------------------------------------------------------------ F-04

BAD_PARAMS = [
    ("unknown_template", "NO_SUCH_TEMPLATE", {"local_time": "09:00"}),
    ("invalid_params", "TEST_FAKE", {"local_time": "99:99"}),
    ("invalid_params", "TEST_FAKE", {"local_time": "09:00", "surprise": True}),
    ("invalid_configuration", "TEST_FAKE", []),
    ("invalid_configuration", "TEST_FAKE", "text"),
    ("invalid_configuration", "TEST_FAKE", 3),
    ("invalid_configuration", "TEST_FAKE", None),  # a JSON null, not an SQL NULL
]


async def _raw_rule(admin: AsyncEngine, company_id: UUID, code: str, params: Any) -> UUID:
    rule_id = uuid4()
    async with admin.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO automation_rule (id, company_id, template_code, enabled, params) "
                "VALUES (:i, :c, :code, true, CAST(:p AS jsonb))"
            ),
            {"i": rule_id, "c": company_id, "code": code, "p": json.dumps(params)},
        )
    return rule_id


@pytest.mark.parametrize(("reason", "code", "params"), BAD_PARAMS)
async def test_a_rule_that_cannot_run_is_visible_once_a_day_and_sends_nothing(
    reason: str,
    code: str,
    params: Any,
    made: Any,
    admin_engine: AsyncEngine,
    app_as_runtime_role: Any,
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 2)
    await _raw_rule(admin_engine, t.company_id, code, params)
    async with app_as_runtime_role():
        first = await engine.run_company(t.company_id, now=NOW)
        again = [
            await engine.run_company(t.company_id, now=NOW + timedelta(minutes=15 * i))
            for i in range(1, 6)
        ]
        tomorrow = await engine.run_company(t.company_id, now=NOW + timedelta(days=1))
    assert first.outcomes == {reason: 1, "rule_skip_recorded": 1}
    assert all(r.outcomes == {reason: 1} for r in again)  # counted, not re-recorded
    assert tomorrow.outcomes == {reason: 1, "rule_skip_recorded": 1}
    assert await _notes(admin_engine, t.company_id) == 0  # nothing is ever sent
    rows = await _execs(admin_engine, t.company_id)
    assert [r["skip_reason"] for r in rows] == [reason, reason] and len(_markers(rows)) == 2
    assert [r["business_date"] for r in rows] == [TODAY, TODAY + timedelta(days=1)]
    assert all(r["status"] == "SKIPPED" and r["subject_type"] == "RULE" for r in rows)


async def test_a_corrected_rule_runs_normally_and_the_marker_stops_being_the_latest(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 2)
    rule_id = await _raw_rule(admin_engine, t.company_id, "TEST_FAKE", {"local_time": "99:99"})
    async with app_as_runtime_role():
        await engine.run_company(t.company_id, now=NOW)
    async with admin_engine.begin() as conn:  # the administrator corrects the settings
        await conn.execute(
            text("UPDATE automation_rule SET params = CAST(:p AS jsonb) WHERE id = :i"),
            {"p": json.dumps({"local_time": "09:00"}), "i": rule_id},
        )
    async with app_as_runtime_role():
        fixed = await engine.run_company(t.company_id, now=NOW + timedelta(minutes=15))
    assert fixed.outcomes == {"succeeded": 2}
    assert await _notes(admin_engine, t.company_id) == 2
    sweeps = await _execs(admin_engine, t.company_id, "RULE")
    assert sorted(r["status"] for r in sweeps) == ["SKIPPED", "SUCCEEDED"]
    assert sweeps[-1]["status"] == "SUCCEEDED"  # the newest check is the real one


async def test_one_invalid_rule_never_stops_a_valid_one_in_the_same_company(
    made: Any, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    t = await made()
    FakeTemplate.subjects = _subjects(t.user_id, 1)
    OtherTemplate.subjects = _subjects(t.user_id, 1)
    await _raw_rule(admin_engine, t.company_id, "TEST_FAKE", [1, 2])  # malformed
    await _raw_rule(admin_engine, t.company_id, "NO_SUCH_TEMPLATE", {})  # unknown
    await _make_rule(admin_engine, t.company_id, "TEST_OTHER")  # healthy
    async with app_as_runtime_role():
        summary = await engine.run_company(t.company_id, now=NOW)
    assert summary.outcomes["succeeded"] == 1 and summary.outcomes["rule_skip_recorded"] == 2
    assert await _notes(admin_engine, t.company_id) == 1


async def test_needs_attention_is_visible_to_the_right_people_and_only_in_the_right_company(
    worlds: list[s.World],  # noqa: F811
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    a, b = worlds
    await _raw_rule(admin_engine, a.company_id, "NO_SUCH_TEMPLATE", {})
    await s.add_rule(admin_engine, a, "PROBATION_ENDING", {"local_time": "99:99"})
    hr_a = await s.hr_admin_user(admin_engine, a)  # company-wide HR: status only
    limited_a = await s.hr_admin_user(admin_engine, a, branched=True)
    hr_b = await s.hr_admin_user(admin_engine, b)
    async with app_as_runtime_role():
        await engine.run_company(a.company_id, now=s.NOW)
        stats_a = (await client.get(API + "/stats", headers=a.headers)).json()["data"]
        assert stats_a["rules_needing_attention"] == ["NO_SUCH_TEMPLATE", "PROBATION_ENDING"]
        history = (await client.get(API + "/executions?kind=sweep", headers=a.headers)).json()
        reasons = sorted(r["skip_reason"] for r in history["data"])
        assert reasons == ["invalid_params", "unknown_template"]
        assert all(r["date_is_utc_detection"] is False for r in history["data"])
        # Company-wide HR sees that it needs attention (status), not the history; branch-limited
        # HR sees nothing about runs; another company's HR and administrator see nothing at all.
        assert (await client.get(API + "/stats", headers=hr_a)).json()["data"][
            "rules_needing_attention"
        ] == ["NO_SUCH_TEMPLATE", "PROBATION_ENDING"]
        assert (await client.get(API + "/executions", headers=hr_a)).status_code == 403
        assert (await client.get(API + "/stats", headers=limited_a)).json()["data"][
            "rules_needing_attention"
        ] == []
        for headers in (b.headers, hr_b):
            other = (await client.get(API + "/stats", headers=headers)).json()["data"]
            assert other["rules_needing_attention"] == []
        assert (await client.get(API + "/executions", headers=b.headers)).json()["data"] == []


# ------------------------------------------------------------------------------------------ F-09


@pytest.mark.parametrize("zone", ["", "Not/AZone", "   "])
async def test_an_unusable_company_timezone_is_never_replaced_by_utc(
    zone: str,
    worlds: list[s.World],
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    from hrms.core.db.session import session_scope
    from hrms.modules.automation.lookups import TimezoneUnavailableError, company_tz_name

    w = worlds[0]
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE company SET timezone = :z WHERE id = :c"), {"z": zone, "c": w.company_id}
        )
    async with app_as_runtime_role():
        async with session_scope(company_id=str(w.company_id)) as session:
            with pytest.raises(TimezoneUnavailableError):
                await company_tz_name(session, w.company_id)  # no silent "UTC"
        lib = (await client.get(API + "/templates", headers=w.headers)).json()["data"]
        # Shown exactly as stored and flagged, so the screen can say what is wrong.
        assert {t["company_timezone"] for t in lib} == {zone}
        assert {t["company_timezone_valid"] for t in lib} == {False}
        preview = await client.post(API + "/templates/MISSING_PUNCH/dry-run", headers=w.headers)
        assert preview.status_code == 422
        assert preview.json()["error"]["code"] == "COMPANY_TIMEZONE_UNAVAILABLE"


async def test_a_usable_company_timezone_is_returned_and_flagged_valid(
    worlds: list[s.World],
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    w = worlds[0]
    async with app_as_runtime_role():
        lib = (await client.get(API + "/templates", headers=w.headers)).json()["data"]
    assert {t["company_timezone"] for t in lib} == {"UTC"}
    assert {t["company_timezone_valid"] for t in lib} == {True}
