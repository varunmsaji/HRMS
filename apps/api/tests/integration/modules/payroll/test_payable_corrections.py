"""Integration tests for money owed for earlier months (FR-PAY-010/011): income tax on arrears,
employees who have left or were added after a month was finalised, missing statutory details."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import text
from tests.integration.modules.attendance.test_attendance_day import _register_tenant
from tests.integration.modules.attendance.test_attendance_security import _cleanup_scoped_users
from tests.integration.modules.organisation.test_registration_flow import _cleanup
from tests.integration.modules.payroll.test_arrears import _finalised_run, _lines
from tests.integration.modules.payroll.test_income_tax import _set_pan
from tests.integration.modules.payroll.test_pay_run import (
    _action,
    _approver,
    _cleanup_pay_runs,
    _closed_period,
    _create_run,
    _employee,
    _employees,
    _legal_entity,
)

from hrms.core.db.session import get_session_factory, set_rls_company_id

pytestmark = pytest.mark.asyncio


@dataclass
class World:
    client: AsyncClient
    headers: dict[str, str]
    company_id: UUID
    le: str
    approver: dict[str, str]

    async def sql(self, statement: str, **params: Any) -> None:
        async with get_session_factory()() as session:
            await set_rls_company_id(session, str(self.company_id))
            await session.execute(text(statement), params)
            await session.commit()

    async def run(self, month: str, paid_days: dict[str, str]) -> dict[str, Any]:
        return await _finalised_run(
            self.client, self.headers, self.approver, company_id=self.company_id,
            legal_entity_id=self.le, month=month, paid_days=paid_days,
        )  # fmt: skip

    async def lines(self, run: dict[str, Any], employee: str) -> tuple[Any, dict[str, Any]]:
        return await _lines(self.client, self.headers, run["id"], employee)

    async def correct(
        self, run: dict[str, Any], employee: str, days: str, *, expect: int = 201
    ) -> dict[str, Any]:
        response = await self.client.post(
            "/v1/payroll/adjustments",
            headers=self.headers,
            json={"source_pay_run_id": run["id"], "employee_id": employee,
                  "paid_days_delta": days, "reason": "Owed"},
        )  # fmt: skip
        assert response.status_code == expect, response.text
        return dict(response.json())

    async def status(self, run: dict[str, Any]) -> list[str]:
        response = await self.client.get(
            "/v1/payroll/adjustments",
            headers=self.headers,
            params={"source_pay_run_id": run["id"]},
        )
        return [a["status"] for a in response.json()["data"]]

    async def leave(self, employee: str, last_day: str) -> None:
        await self.sql(
            "UPDATE employment SET last_working_day = :d, status = 'TERMINATED' "
            "WHERE employee_id = :e",
            d=date.fromisoformat(last_day), e=employee,
        )  # fmt: skip


@pytest_asyncio.fixture
async def world(client: AsyncClient, seeded_plan_catalogue: None) -> AsyncIterator[World]:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        le = await _legal_entity(client, headers)
        approver = await _approver(company_id)
        created = World(client, headers, company_id, le, approver)
        await client.get("/v1/payroll/statutory-rates", headers=headers)  # seeds the rates
        await created.sql(
            "UPDATE statutory_rate SET verified_at = now() WHERE company_id = :c",
            c=str(company_id),
        )
        yield created
    finally:
        await _cleanup_pay_runs(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)
        await _cleanup_scoped_users()


async def test_backdated_raise_is_taxed_once(world: World) -> None:
    """₹24 lakh raised to ₹30 lakh from August, recorded after August was finalised."""
    employee = await _employee(world.client, world.headers, world.le, ctc=24_00_000_00)
    await _set_pan(world.client, world.headers, employee)
    august = await world.run("2026-08", {employee: "31"})
    _, august_lines = await world.lines(august, employee)
    current = await world.client.get(
        f"/v1/employees/{employee}/compensation", headers=world.headers
    )
    revised = await world.client.post(
        f"/v1/employees/{employee}/compensation",
        headers={**world.headers, "If-Match": str(current.json()["data"][0]["version"])},
        json={"effective_from": "2026-08-01", "annual_ctc_minor": 30_00_000_00, "currency": "INR",
              "revision_type": "ANNUAL", "revision_reason": "Backdated"},
    )  # fmt: skip
    assert revised.status_code == 201, revised.text

    september = await world.run("2026-09", {employee: "30"})
    detail, lines = await world.lines(september, employee)
    assert "ARR_BASIC" in lines
    assert "ARR_TDS_EMPLOYEE" not in lines
    tax = lines["TDS_EMPLOYEE"]
    assert detail["deductions_minor"] == tax["amount_minor"]
    # August as paid (₹2,00,000), its ₹50,000 arrears once, and 7 months at ₹2,50,000.
    assert tax["trace"]["projected_annual_income_minor"] == 20_00_000_00

    october = await world.run("2026-10", {employee: "31"})
    _, october_lines = await world.lines(october, employee)
    assert october_lines["TDS_EMPLOYEE"]["trace"]["ytd_tds_deducted_minor"] == (
        august_lines.get("TDS_EMPLOYEE", {"amount_minor": 0})["amount_minor"] + tax["amount_minor"]
    )
    assert not [code for code in october_lines if code.startswith("ARR_")]


async def test_leaving_on_the_last_day_of_the_month_projects_no_more_pay(world: World) -> None:
    """₹3,00,000 a month, last day 31 August: only August counts, so no tax is due."""
    employee = await _employee(world.client, world.headers, world.le, ctc=36_00_000_00)
    await _set_pan(world.client, world.headers, employee)
    await world.leave(employee, "2026-08-31")
    august = await world.run("2026-08", {employee: "31"})
    detail, lines = await world.lines(august, employee)
    assert detail["gross_minor"] == 3_00_000_00
    assert "TDS_EMPLOYEE" not in lines


async def test_leaver_is_paid_days_owed_once(world: World) -> None:
    stays = await _employee(world.client, world.headers, world.le)
    left = await _employee(world.client, world.headers, world.le, name="Leaver")
    august = await world.run("2026-08", {stays: "31", left: "29"})
    await world.leave(left, "2026-08-31")
    await world.correct(august, left, "2")

    september = await world.run("2026-09", {stays: "30"})
    detail, lines = await world.lines(september, left)
    # A full August less the 29 days paid (Basic ₹30,000 less ₹28,064.52), and nothing else for a
    # month they did not work.
    assert {code: line["amount_minor"] for code, line in lines.items()} == {
        "ARR_BASIC": 193_548, "ARR_HRA": 77_419, "ARR_SPECIAL_ALLOWANCE": 116_129,
    }  # fmt: skip
    assert detail["net_minor"] == detail["gross_minor"] == 387_096
    assert await world.status(august) == ["APPLIED"]

    payslip = await world.client.get(
        f"/v1/payroll/pay-runs/{september['id']}/employees/{left}/payslip", headers=world.headers
    )
    assert payslip.status_code == 200, payslip.text
    assert payslip.json()["data"]["net_minor"] == 387_096
    advice = await world.client.get(
        f"/v1/payroll/pay-runs/{september['id']}/bank-advice", headers=world.headers
    )
    assert advice.status_code == 200, advice.text
    assert "3870.96" in advice.text

    october = await world.run("2026-10", {stays: "31"})
    assert left not in await _employees(world.client, world.headers, october["id"])


async def test_days_to_recover_from_a_leaver_do_not_block_the_run(world: World) -> None:
    stays = await _employee(world.client, world.headers, world.le)
    left = await _employee(world.client, world.headers, world.le, name="Leaver")
    august = await world.run("2026-08", {stays: "31", left: "31"})
    await world.leave(left, "2026-08-31")
    await world.correct(august, left, "-2")
    september = await world.run("2026-09", {stays: "30"})
    assert left not in await _employees(world.client, world.headers, september["id"])
    assert await world.status(august) == ["PENDING"]


async def test_leaver_is_paid_a_backdated_raise_once(world: World) -> None:
    """₹7,20,000 raised to ₹8,40,000 from August, recorded after August was finalised."""
    stays = await _employee(world.client, world.headers, world.le)
    left = await _employee(world.client, world.headers, world.le, name="Leaver")
    await world.run("2026-08", {stays: "31", left: "31"})
    current = await world.client.get(f"/v1/employees/{left}/compensation", headers=world.headers)
    revised = await world.client.post(
        f"/v1/employees/{left}/compensation",
        headers={**world.headers, "If-Match": str(current.json()["data"][0]["version"])},
        json={"effective_from": "2026-08-01", "annual_ctc_minor": 8_40_000_00, "currency": "INR",
              "revision_type": "ANNUAL", "revision_reason": "Backdated"},
    )  # fmt: skip
    assert revised.status_code == 201, revised.text
    await world.leave(left, "2026-08-31")

    september = await world.run("2026-09", {stays: "30"})
    detail, _ = await world.lines(september, left)
    assert detail["net_minor"] == 1_000_000  # ₹70,000 less the ₹60,000 paid
    october = await world.run("2026-10", {stays: "31"})
    assert left not in await _employees(world.client, world.headers, october["id"])


async def test_leaver_whose_pay_was_lowered_does_not_block_the_run(world: World) -> None:
    stays = await _employee(world.client, world.headers, world.le)
    left = await _employee(world.client, world.headers, world.le, name="Leaver")
    await world.run("2026-08", {stays: "31", left: "31"})
    await world.sql(
        "UPDATE employee_compensation SET annual_ctc_minor = 60000000, updated_at = now() "
        "WHERE employee_id = :e",
        e=left,
    )
    await world.leave(left, "2026-08-31")
    september = await world.run("2026-09", {stays: "30"})
    assert left not in await _employees(world.client, world.headers, september["id"])


async def test_leaver_correction_recorded_after_lock_waits_for_the_next_run(world: World) -> None:
    stays = await _employee(world.client, world.headers, world.le)
    left = await _employee(world.client, world.headers, world.le, name="Leaver")
    august = await world.run("2026-08", {stays: "31", left: "29"})
    await world.leave(left, "2026-08-31")
    await _closed_period(
        company_id=world.company_id, legal_entity_id=world.le, start="2026-09-01",
        end="2026-09-30", paid_days={stays: "30"}, days_in_month=30,
    )  # fmt: skip
    run = await _create_run(world.client, world.headers, world.le, "2026-09")
    run = await _action(world.client, world.headers, run, "lock-inputs")
    run = await _action(world.client, world.headers, run, "compute")
    await world.correct(august, left, "2")
    run = await _action(world.client, world.approver, run, "approve")
    run = await _action(world.client, world.approver, run, "finalise")
    assert await world.status(august) == ["PENDING"]
    october = await world.run("2026-10", {stays: "31"})
    assert left in await _employees(world.client, world.headers, october["id"])
    assert await world.status(august) == ["APPLIED"]


async def test_employee_added_late_is_paid_the_missed_month_once(world: World) -> None:
    """Joined in January but entered after August was finalised."""
    first = await _employee(world.client, world.headers, world.le)
    august = await world.run("2026-08", {first: "31"})
    late = await _employee(
        world.client, world.headers, world.le, name="Late", pf=True, uan="100200300400"
    )
    await world.correct(august, late, "32", expect=422)
    await world.correct(august, late, "31")
    refused = await world.correct(august, late, "1", expect=422)
    assert "between 0 and 31" in refused["error"]["message"]

    september = await world.run("2026-09", {first: "30", late: "30"})
    _, lines = await world.lines(september, late)
    assert lines["ARR_BASIC"]["amount_minor"] == 2_910_000  # all of August
    assert lines["ARR_PF_EMPLOYEE"]["amount_minor"] == 180_000  # August's own ₹15,000 ceiling
    assert lines["ARR_PF_EMPLOYEE"]["line_type"] == "DEDUCTION"
    assert await world.status(august) == ["APPLIED"]

    october = await world.run("2026-10", {first: "31", late: "31"})
    _, lines = await world.lines(october, late)
    assert not [code for code in lines if code.startswith("ARR_")]


async def test_pf_paid_only_as_arrears_is_refunded_not_taken_again(world: World) -> None:
    """August's PF was paid only as arrears. When PF is switched off from August, the refund must
    reduce deductions, not reduce earnings or add to deductions."""
    first = await _employee(world.client, world.headers, world.le)
    august = await world.run("2026-08", {first: "31"})
    late = await _employee(
        world.client, world.headers, world.le, name="Late", pf=True, uan="100200300400"
    )
    await world.correct(august, late, "31")
    september = await world.run("2026-09", {first: "30", late: "30"})
    _, paid = await world.lines(september, late)
    current = await world.client.get(f"/v1/employees/{late}/statutory", headers=world.headers)
    changed = await world.client.post(
        f"/v1/employees/{late}/statutory",
        headers={**world.headers, "If-Match": str(current.json()["data"][0]["version"])},
        json={"effective_from": "2026-08-01", "is_pf_applicable": False,
              "is_esi_applicable": False, "is_lwf_applicable": False, "tax_regime": "NEW",
              "revision_reason": "PF recorded by mistake"},
    )  # fmt: skip
    assert changed.status_code == 201, changed.text

    october = await world.run("2026-10", {first: "31", late: "31"})
    detail, lines = await world.lines(october, late)
    refund = lines["ARR_PF_EMPLOYEE"]
    assert refund["line_type"] == "DEDUCTION"
    assert refund["amount_minor"] == -(
        paid["ARR_PF_EMPLOYEE"]["amount_minor"] + paid["PF_EMPLOYEE"]["amount_minor"]
    )
    assert detail["net_minor"] == detail["gross_minor"] - refund["amount_minor"]


async def test_not_employed_in_the_month_cannot_be_corrected_into_it(world: World) -> None:
    first = await _employee(world.client, world.headers, world.le)
    august = await world.run("2026-08", {first: "31"})
    later = await _employee(world.client, world.headers, world.le, name="Later")
    await world.sql(
        "UPDATE employment SET joining_date = DATE '2026-09-01' WHERE employee_id = :e", e=later
    )
    await world.correct(august, later, "1", expect=422)


async def test_missing_statutory_details_block_approval(world: World) -> None:
    employee = await _employee(world.client, world.headers, world.le, ctc=30_00_000_00)
    await world.sql("DELETE FROM employee_statutory WHERE employee_id = :e", e=employee)
    await _closed_period(
        company_id=world.company_id, legal_entity_id=world.le, start="2026-08-01",
        end="2026-08-31", paid_days={employee: "31"}, days_in_month=31,
    )  # fmt: skip
    run = await _create_run(world.client, world.headers, world.le, "2026-08")
    run = await _action(world.client, world.headers, run, "lock-inputs")
    run = await _action(world.client, world.headers, run, "compute")
    row = (await _employees(world.client, world.headers, run["id"]))[employee]
    assert [i["code"] for i in row["issues"]] == ["STATUTORY_PROFILE_MISSING"]
    blocked = await _action(world.client, world.approver, run, "approve", expect=409)
    assert blocked["code"] == "PAY_RUN_BLOCKED"
