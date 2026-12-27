"""Integration tests for holding one employee back from a pay run: the others are paid, and the
held month is paid by a later run once the hold is released."""

from typing import Any

import pytest
from httpx import AsyncClient
from tests.integration.modules.payroll.test_arrears import _MONTHS
from tests.integration.modules.payroll.test_b05_db_immutability import (
    _app_as_runtime_role,
    _as_app,
    _blocked,
)
from tests.integration.modules.payroll.test_pay_run import (
    _action,
    _closed_period,
    _create_run,
    _employee,
    _employees,
)
from tests.integration.modules.payroll.test_payable_corrections import World, world

__all__ = ["world"]  # the fixture

pytestmark = pytest.mark.asyncio

_NET = 6_000_000  # ₹7,20,000 a year, no statutory deductions


async def _computed(w: World, month: str, paid_days: dict[str, str]) -> dict[str, Any]:
    start, end, days = _MONTHS[month]
    await _closed_period(
        company_id=w.company_id, legal_entity_id=w.le, start=start, end=end,
        paid_days=paid_days, days_in_month=days,
    )  # fmt: skip
    run = await _create_run(w.client, w.headers, w.le, month)
    run = await _action(w.client, w.headers, run, "lock-inputs")
    return await _action(w.client, w.headers, run, "compute")


async def _reload(w: World, run: dict[str, Any]) -> dict[str, Any]:
    response = await w.client.get(f"/v1/payroll/pay-runs/{run['id']}", headers=w.headers)
    return dict(response.json()["data"])


async def _change(
    w: World, run: dict[str, Any], employee: str, action: str, *, expect: int = 200
) -> dict[str, Any]:
    """Holds or releases; returns the employee's row, or the error."""
    run = await _reload(w, run)
    body = {"json": {"reason": "Bank details missing"}} if action == "hold" else {}
    response = await w.client.post(
        f"/v1/payroll/pay-runs/{run['id']}/employees/{employee}/{action}",
        headers={**w.headers, "If-Match": str(run["version"])},
        **body,
    )
    assert response.status_code == expect, response.text
    return dict(response.json()["data" if expect == 200 else "error"])


async def _finalise(w: World, run: dict[str, Any]) -> dict[str, Any]:
    for row in (await _employees(w.client, w.headers, run["id"])).values():
        if row["variance_flagged"]:
            await w.client.post(
                f"/v1/payroll/pay-runs/{run['id']}/employees/{row['employee_id']}"
                "/acknowledge-variance",
                headers=w.headers,
                json={"reason": "Checked"},
            )
    run = await _action(w.client, w.approver, await _reload(w, run), "approve")
    return await _action(w.client, w.approver, run, "finalise")


async def _add_bank(w: World, employee: str) -> None:
    response = await w.client.post(
        f"/v1/employees/{employee}/bank",
        headers=w.headers,
        json={"payment_mode": "CASH", "effective_from": "2026-01-01"},
    )
    assert response.status_code == 201, response.text


async def _held_august(
    w: World, employee: str, *others: str, days: dict[str, str] | None = None
) -> dict[str, Any]:
    run = await _computed(w, "2026-08", days or {e: "31" for e in (employee, *others)})
    await _change(w, run, employee, "hold")
    return await _finalise(w, run)


async def test_one_employee_is_held_and_paid_with_the_next_run(world: World) -> None:
    w = world
    fine = await _employee(w.client, w.headers, w.le, name="Fine")
    held = await _employee(w.client, w.headers, w.le, name="Held", bank=False)
    run = await _computed(w, "2026-08", {fine: "31", held: "31"})
    assert run["error_count"] == 1
    blocked = await _action(w.client, w.approver, run, "approve", expect=409)
    assert blocked["code"] == "PAY_RUN_BLOCKED"

    row = await _change(w, run, held, "hold")
    assert (row["is_held"], row["is_computed"], row["net_minor"]) == (True, False, 0)
    assert row["hold"]["reason"] == "Bank details missing"
    assert "BANK_MISSING" in [i["code"] for i in row["issues"]]  # still says what to fix
    run = await _reload(w, run)
    assert (run["employee_count"], run["held_count"], run["error_count"]) == (1, 1, 0)
    assert run["net_minor"] == _NET

    # Fixing the held employee's details does not disturb the run everyone else is in.
    run = await _action(w.client, w.approver, run, "approve")
    await _add_bank(w, held)
    run = await _action(w.client, w.approver, run, "finalise")
    advice = await w.client.get(
        f"/v1/payroll/pay-runs/{run['id']}/employees/{held}/payslip", headers=w.headers
    )
    assert advice.status_code == 409

    released = await _change(w, run, held, "release")
    assert released["hold"]["status"] == "RELEASED"
    september = await w.run("2026-09", {fine: "30", held: "30"})
    detail, lines = await w.lines(september, held)
    assert detail["net_minor"] == 2 * _NET
    assert lines["ARR_BASIC"]["trace"]["parts"][0]["reasons"] == ["HELD"]
    assert (await w.lines(september, fine))[0]["net_minor"] == _NET
    holds = await w.client.get("/v1/payroll/holds", headers=w.headers)
    [hold] = holds.json()["data"]
    assert (hold["status"], hold["applied_pay_run_id"]) == ("PAID", september["id"])

    october = await w.run("2026-10", {fine: "31", held: "31"})
    assert (await w.lines(october, held))[0]["net_minor"] == _NET  # once


async def test_nothing_is_paid_until_the_hold_is_released(world: World) -> None:
    """Correcting the salary of a held month is not a release, and both months stay apart."""
    w = world
    held = await _employee(w.client, w.headers, w.le, bank=False)
    other = await _employee(w.client, w.headers, w.le, name="Other")
    august = await _held_august(w, held, other)
    await _add_bank(w, held)
    await w.sql(
        "UPDATE employee_compensation SET updated_at = now() WHERE employee_id = :e", e=held
    )
    correction = await w.correct(august, held, "-1")
    assert correction["data"]["status"] == "PENDING"

    september = await w.run("2026-09", {held: "30", other: "30"})
    detail, lines = await w.lines(september, held)
    assert detail["net_minor"] == _NET
    assert not [code for code in lines if code.startswith("ARR_")]
    assert await w.status(august) == ["PENDING"]

    # Released after October's inputs were locked: it waits for November.
    october = await _computed(w, "2026-10", {held: "31", other: "31"})
    await _change(w, august, held, "release")
    october = await _finalise(w, october)
    assert (await w.lines(october, held))[0]["net_minor"] == _NET
    november = await w.run("2026-11", {held: "30", other: "30"})
    # August for 30 of its 31 days, as corrected; each component is rounded on its own.
    assert (await w.lines(november, held))[0]["net_minor"] == _NET + 5_806_451
    assert await w.status(august) == ["APPLIED"]


async def test_held_two_months_running(world: World) -> None:
    w = world
    held = await _employee(w.client, w.headers, w.le, bank=False)
    other = await _employee(w.client, w.headers, w.le, name="Other")
    august = await _held_august(w, held, other)
    september = await _computed(w, "2026-09", {held: "30", other: "30"})
    await _change(w, september, held, "hold")
    september = await _finalise(w, september)
    await _add_bank(w, held)
    await _change(w, august, held, "release")
    await _change(w, september, held, "release")
    october = await w.run("2026-10", {held: "31", other: "31"})
    detail, lines = await w.lines(october, held)
    assert detail["net_minor"] == 3 * _NET
    assert [p["month"] for p in lines["ARR_BASIC"]["trace"]["parts"]] == ["2026-08", "2026-09"]


async def test_held_month_uses_statutory_details_added_later(world: World) -> None:
    """Held because statutory details were missing: PF and professional tax are still taken."""
    w = world
    held = await _employee(
        w.client, w.headers, w.le, pf=True, pt_state="KA", uan="100200300400", gender="MALE"
    )
    other = await _employee(w.client, w.headers, w.le, name="Other")
    await w.sql(
        "UPDATE employee_statutory SET effective_from = '2027-01-01' WHERE employee_id = :e", e=held
    )
    august = await _held_august(w, held, other)
    await w.sql(
        "UPDATE employee_statutory SET effective_from = '2026-01-01' WHERE employee_id = :e", e=held
    )
    await _change(w, august, held, "release")
    september = await w.run("2026-09", {held: "30", other: "30"})
    _, lines = await w.lines(september, held)
    assert lines["ARR_PF_EMPLOYEE"]["amount_minor"] == 180_000  # 12% of ₹15,000 in August
    assert lines["ARR_PT"]["amount_minor"] == 20_000


async def test_someone_who_left_is_paid_after_release(world: World) -> None:
    w = world
    left = await _employee(w.client, w.headers, w.le, bank=False)
    stays = await _employee(w.client, w.headers, w.le, name="Stays")
    august = await _held_august(w, left, stays)
    await w.leave(left, "2026-08-31")
    september = await w.run("2026-09", {stays: "30"})
    assert left not in await _employees(w.client, w.headers, september["id"])

    await _change(w, august, left, "release")
    # Still no bank details: the error shows, and they can be held again.
    october = await _computed(w, "2026-10", {stays: "31"})
    assert october["error_count"] == 1
    await _change(w, october, left, "hold")
    october = await _finalise(w, october)
    await _add_bank(w, left)
    november = await _computed(w, "2026-11", {stays: "30"})
    assert left not in await _employees(w.client, w.headers, november["id"])
    await _action(w.client, w.headers, november, "rollback",
                  json={"to_status": "DRAFT", "reason": "Released"})  # fmt: skip
    await _change(w, october, left, "release")
    november = await _action(w.client, w.headers, await _reload(w, november), "lock-inputs")
    november = await _finalise(w, await _action(w.client, w.headers, november, "compute"))
    assert (await w.lines(november, left))[0]["net_minor"] == _NET
    december = await w.run("2026-12", {stays: "31"})
    assert left not in await _employees(w.client, w.headers, december["id"])
    holds = await w.client.get("/v1/payroll/holds", headers=w.headers)
    assert [h["status"] for h in holds.json()["data"]] == ["PAID", "PAID"]


async def test_hold_can_be_taken_off_and_survives_a_rollback(world: World) -> None:
    w = world
    a = await _employee(w.client, w.headers, w.le)
    b = await _employee(w.client, w.headers, w.le, name="Other")
    run = await _computed(w, "2026-08", {a: "31", b: "31"})
    await _change(w, run, a, "hold")
    assert (await _change(w, run, a, "hold", expect=409))["code"] == "PAY_HOLD_INVALID"
    run = await _action(w.client, w.headers, await _reload(w, run), "rollback",
                        json={"to_status": "DRAFT", "reason": "Attendance"})  # fmt: skip
    assert run["held_count"] == 0  # nobody is in a draft
    run = await _action(w.client, w.headers, run, "lock-inputs")
    assert (run["employee_count"], run["held_count"]) == (1, 1)
    run = await _action(w.client, w.headers, run, "compute")
    assert run["net_minor"] == _NET

    approved = await _action(w.client, w.approver, run, "approve")
    assert (await _change(w, approved, a, "release", expect=409))["code"] == "PAY_HOLD_INVALID"
    run = await _action(w.client, w.headers, approved, "rollback",
                        json={"to_status": "INPUTS_LOCKED", "reason": "Pay them"})  # fmt: skip
    row = await _change(w, run, a, "release")
    assert (row["is_held"], row["hold"]) == (False, None)
    run = await _action(w.client, w.headers, await _reload(w, run), "compute")
    assert (run["employee_count"], run["held_count"], run["net_minor"]) == (2, 0, 2 * _NET)


async def test_held_without_attendance_is_paid_the_days_entered(world: World) -> None:
    w = world
    a = await _employee(w.client, w.headers, w.le)
    b = await _employee(w.client, w.headers, w.le, name="Other")
    august = await _held_august(w, a, b, days={b: "31"})
    assert "day correction" in (await _change(w, august, a, "release", expect=409))["message"]
    await w.correct(august, a, "31")
    await _change(w, august, a, "release")
    september = await w.run("2026-09", {a: "30", b: "30"})
    assert (await w.lines(september, a))[0]["net_minor"] == 2 * _NET


async def test_holding_needs_the_payroll_permission(world: World) -> None:
    w = world
    a = await _employee(w.client, w.headers, w.le)
    run = await _computed(w, "2026-08", {a: "31"})
    response = await w.client.post(
        f"/v1/payroll/pay-runs/{run['id']}/employees/{a}/hold",
        headers={**w.approver, "If-Match": str(run["version"])},
        json={"reason": "x"},
    )
    assert response.status_code == 403


async def test_database_protects_holds(
    world: World, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole flow works as the runtime role, which cannot tamper with a hold afterwards."""
    w = world
    a = await _employee(w.client, w.headers, w.le)
    b = await _employee(w.client, w.headers, w.le, name="Other")
    async with _app_as_runtime_role(monkeypatch):
        run = await _computed(w, "2026-08", {a: "31", b: "31"})
        await _change(w, run, a, "hold")
        await _change(w, run, a, "release")
        await _change(w, run, a, "hold")
        august = await _finalise(w, run)
    hold = "pay_run_id = :r"
    cid, rid = w.company_id, august["id"]
    await _blocked(cid, f"DELETE FROM pay_hold WHERE {hold}", r=rid)
    await _blocked(cid, f"UPDATE pay_hold SET reason = 'x' WHERE {hold}", r=rid)
    await _blocked(
        cid, f"UPDATE pay_hold SET status = 'PAID', released_at = now(), "
        f"applied_pay_run_id = pay_run_id WHERE {hold}", r=rid,
    )  # fmt: skip
    async with _app_as_runtime_role(monkeypatch):
        await _change(w, august, a, "release")
        await w.run("2026-09", {a: "30", b: "30"})
    await _blocked(
        cid, f"UPDATE pay_hold SET status = 'RELEASED', applied_pay_run_id = NULL WHERE {hold}",
        r=rid,
    )  # fmt: skip
    other_company = "00000000-0000-0000-0000-000000000001"
    assert await _as_app(other_company, "UPDATE pay_hold SET version = 9") == 0  # type: ignore[arg-type]
