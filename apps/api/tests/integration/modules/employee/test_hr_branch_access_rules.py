"""What an HR administrator limited to their branches can reach, read and change.

* the branch a person counts under: today's placement, else the next one, so notice periods,
  planned transfers and future joiners keep working; people who have left are read-only;
* the company's structure is readable, never editable, and only their own branches are listed;
* the dashboard counts their branches only;
* nobody in HR changes their own pay, bank, leave balance or placement.
"""

from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from hrms.core.db.session import get_session_factory, set_rls_company_id
from hrms.shared.business_time import business_today

from .test_assigned_branches_scope import _at_branch, _done, _listed, _restricted_actor, _status
from .test_employee_data_scope import (
    _assign_manager,
    _create_employee,
    _register_tenant,
    _setup_active_employment,
    _setup_branches,
)

pytestmark = pytest.mark.asyncio


def _day(offset: int) -> date:
    return business_today("Asia/Kolkata") + timedelta(days=offset)


async def _sql(company_id: UUID, sql: str, **params: Any) -> None:
    async with get_session_factory()() as session:
        await set_rls_company_id(session, str(company_id))
        await session.execute(text(sql), {"c": str(company_id), **params})
        await session.commit()


async def _placed(
    client: AsyncClient,
    headers: dict[str, str],
    company_id: UUID,
    name: str,
    *rows: tuple[UUID, int, int | None],
) -> dict[str, str]:
    """An employee with one assignment per `(branch, from offset, to offset)`."""
    employee = await _create_employee(client, headers, first_name=name)
    for branch_id, start, end in rows:
        await _assign_manager(
            company_id=company_id,
            employee_id=UUID(employee["id"]),
            reporting_manager_id=None,
            branch_id=branch_id,
            effective_from=_day(start),
            effective_to=None if end is None else _day(end),
        )
    return employee


async def _rename(client: AsyncClient, headers: dict[str, str], employee: dict[str, Any]) -> int:
    response = await client.patch(
        f"/v1/employees/{employee['id']}",
        headers={**headers, "If-Match": str(employee["version"])},
        json={"middle_name": "Edited"},
    )
    return response.status_code


async def test_hr_keeps_someone_serving_notice_and_reads_someone_who_left(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, admin_id = await _register_tenant(client)
    try:
        mine, other = await _setup_branches(company_id=company_id, count=2)
        notice = await _placed(client, headers, company_id, "Notice", (mine, -90, 20))
        last_day = await _placed(client, headers, company_id, "LastDay", (mine, -90, 0))
        left = await _placed(client, headers, company_id, "Left", (mine, -90, -5))
        left_other = await _placed(client, headers, company_id, "LeftOther", (other, -90, -5))
        hr, _ = await _restricted_actor(
            company_id=company_id, role_codes=["HR_ADMIN"], branch_ids=[mine]
        )
        assert await _listed(client, hr) == {notice["id"], last_day["id"], left["id"]}
        assert await _rename(client, hr, notice) == 200
        assert await _rename(client, hr, last_day) == 200

        assert await _status(client, hr, left) == 200
        history = await client.get(f"/v1/employees/{left['id']}/assignments", headers=hr)
        assert history.status_code == 200, history.text
        assert await _rename(client, hr, left) == 404
        assert await _status(client, hr, left_other) == 404

        # A department only a former employee belonged to is not counted as one of today's.
        for person, name in ((notice, "Current"), (left, "Closed")):
            made = await client.post("/v1/departments", headers=headers, json={"name": name})
            assert made.status_code == 201, made.text
            await _sql(
                company_id,
                "UPDATE employee_assignment SET department_id = :d "
                "WHERE company_id = :c AND employee_id = :e",
                d=made.json()["data"]["id"],
                e=person["id"],
            )
        summary = await client.get("/v1/employees/directory/summary", headers=headers)
        assert summary.json()["data"]["department_names"] == ["Current"]
    finally:
        await _sql(
            company_id, "UPDATE employee_assignment SET department_id = NULL WHERE company_id = :c"
        )
        await _sql(company_id, "DELETE FROM department WHERE company_id = :c")
        await _done(company_id, admin_id)


async def test_a_planned_transfer_moves_people_only_on_its_date(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, admin_id = await _register_tenant(client)
    try:
        old, new = await _setup_branches(company_id=company_id, count=2)
        moving = await _placed(
            client, headers, company_id, "Moving", (old, -90, 9), (new, 10, None)
        )
        joining = await _placed(client, headers, company_id, "Joining", (new, 15, None))
        hr_old, _ = await _restricted_actor(
            company_id=company_id, role_codes=["HR_ADMIN"], branch_ids=[old]
        )
        hr_new, _ = await _restricted_actor(
            company_id=company_id, role_codes=["HR_ADMIN"], branch_ids=[new]
        )
        assert await _listed(client, hr_old) == {moving["id"]}
        assert await _rename(client, hr_old, moving) == 200
        assert await _listed(client, hr_new) == {joining["id"]}
        assert await _status(client, hr_new, moving) == 404
    finally:
        await _done(company_id, admin_id)


async def test_hr_with_no_branch_reaches_nobody_and_gets_an_empty_dashboard(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, admin_id = await _register_tenant(client)
    try:
        (branch,) = await _setup_branches(company_id=company_id, count=1)
        await _at_branch(client, headers, company_id, "Somebody", branch)
        hr, _ = await _restricted_actor(
            company_id=company_id, role_codes=["HR_ADMIN"], branch_ids=[]
        )
        assert await _listed(client, hr) == set()
        branches = await client.get("/v1/branches", headers=hr)
        assert branches.status_code == 200 and branches.json()["data"] == []
        summary = (await client.get("/v1/dashboards/company", headers=hr)).json()["data"]
        assert (summary["branch_count"], summary["employee_count"]) == (0, 0)
    finally:
        await _done(company_id, admin_id)


ORG_LISTS = ["branches", "departments", "designations", "grades", "shifts", "legal-entities"]


async def test_hr_reads_the_company_structure_but_cannot_edit_it(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, admin_id = await _register_tenant(client)
    try:
        mine, _other = await _setup_branches(company_id=company_id, count=2)
        await _sql(company_id, "UPDATE legal_entity SET pan = 'AAAAA1111A' WHERE company_id = :c")
        hr, _ = await _restricted_actor(
            company_id=company_id, role_codes=["HR_ADMIN"], branch_ids=[mine]
        )
        for name in ORG_LISTS:
            read = await client.get(f"/v1/{name}", headers=hr)
            assert read.status_code == 200, (name, read.text)
            write = await client.post(f"/v1/{name}", headers=hr, json={"name": "X", "title": "X"})
            assert write.status_code == 403, (name, write.text)
        listed = (await client.get("/v1/branches", headers=hr)).json()["data"]
        assert [row["id"] for row in listed] == [str(mine)]
        assert len((await client.get("/v1/branches", headers=headers)).json()["data"]) == 2

        assert "AAAAA1111A" in (await client.get("/v1/legal-entities", headers=headers)).text
        assert "AAAAA1111A" not in (await client.get("/v1/legal-entities", headers=hr)).text

        nobody, _ = await _restricted_actor(
            company_id=company_id, role_codes=["EMPLOYEE"], branch_ids=[]
        )
        for name in ORG_LISTS:
            assert (await client.get(f"/v1/{name}", headers=nobody)).status_code == 403, name
    finally:
        await _done(company_id, admin_id)


async def test_the_dashboard_counts_only_the_callers_branches(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, admin_id = await _register_tenant(client)
    try:
        mine, other = await _setup_branches(company_id=company_id, count=2)
        for name, branch in (("A", mine), ("B", other), ("C", other)):
            person = await _at_branch(client, headers, company_id, name, branch)
            await _setup_active_employment(company_id=company_id, employee_id=UUID(person["id"]))
        hr, _ = await _restricted_actor(
            company_id=company_id, role_codes=["HR_ADMIN"], branch_ids=[mine]
        )
        manager, _ = await _restricted_actor(
            company_id=company_id, role_codes=["BRANCH_MANAGER"], branch_ids=[mine]
        )
        url = "/v1/dashboards/company"
        own = (await client.get(url, headers=hr)).json()["data"]
        everyone = (await client.get(url, headers=headers)).json()["data"]
        assert (own["branch_count"], own["employee_count"]) == (1, 1)
        assert (everyone["branch_count"], everyone["employee_count"]) == (2, 3)
        assert own["subscription"] is None
        assert (await client.get(url, headers=manager)).status_code == 403

        for path in (f"{url}/insights", f"{url}/attendance-overview"):
            assert (await client.get(path, headers=hr)).status_code == 200, path
            outside = await client.get(path, headers=hr, params={"branch_id": str(other)})
            assert outside.status_code == 404, (path, outside.text)
        overview = (await client.get(f"{url}/attendance-overview", headers=hr)).json()["data"]
        assert overview["total"] == 1
    finally:
        await _done(company_id, admin_id)


async def test_the_session_says_who_is_limited_to_branches(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, admin_id = await _register_tenant(client)
    try:
        (branch,) = await _setup_branches(company_id=company_id, count=1)
        hr, _ = await _restricted_actor(
            company_id=company_id, role_codes=["HR_ADMIN"], branch_ids=[branch]
        )
        both, _ = await _restricted_actor(
            company_id=company_id, role_codes=["HR_ADMIN", "COMPANY_ADMIN"], branch_ids=[branch]
        )
        for who, expected in ((hr, True), (both, False), (headers, False)):
            me = (await client.get("/v1/auth/me", headers=who)).json()["data"]["user"]
            assert me["branch_restricted"] is expected
    finally:
        await _done(company_id, admin_id)


def _pay_writes(employee_id: str) -> list[tuple[str, dict[str, Any]]]:
    """Every route that changes pay, bank, leave balance or placement for one named employee."""
    day = _day(0).isoformat()
    anything = str(uuid4())
    return [
        (
            f"/v1/employees/{employee_id}/compensation",
            {
                "effective_from": day,
                "annual_ctc_minor": 100_000_00,
                "currency": "INR",
                "revision_type": "JOINING",
                "revision_reason": "x",
            },
        ),
        (
            f"/v1/employees/{employee_id}/bank",
            {"effective_from": day, "payment_mode": "CASH"},
        ),
        (
            f"/v1/employees/{employee_id}/statutory",
            {
                "effective_from": day,
                "is_pf_applicable": False,
                "is_esi_applicable": False,
                "is_lwf_applicable": False,
                "tax_regime": "NEW",
                "revision_reason": "x",
            },
        ),
        (
            f"/v1/employees/{employee_id}/assignments",
            {"effective_from": day, "change_type": "TRANSFER"},
        ),
        (
            "/v1/leave-ledger/adjustments",
            {
                "employee_id": employee_id,
                "leave_type_id": anything,
                "amount": "5",
                "effective_date": day,
                "reason": "x",
            },
        ),
        (
            "/v1/leave-ledger/encashments",
            {
                "employee_id": employee_id,
                "leave_type_id": anything,
                "days": "1",
                "effective_date": day,
                "reason": "x",
            },
        ),
        (
            f"/v1/employees/{employee_id}/salary",
            {"daily_rate_minor": 1000, "effective_from": day, "reason": "x"},
        ),
        (
            f"/v1/employees/{employee_id}/salary/setup",
            {
                "effective_from": day,
                "reason": "x",
                "template_structure_id": anything,
                "lines": [
                    {
                        "salary_component_id": anything,
                        "calculation_type": "FIXED",
                        "amount_monthly_minor": 100,
                    }
                ],
            },
        ),
        (
            "/v1/payroll/adjustments",
            {
                "source_pay_run_id": anything,
                "employee_id": employee_id,
                "paid_days_delta": "1",
                "reason": "x",
            },
        ),
    ]


#: HR does not hold all of these by default; a company may grant them to the person who also runs
#: HR, which is exactly when the rule matters there.
_PAY_CODES = ("PAYROLL.SETUP_MANAGE", "PAYROLL.RUN_PROCESS", "EMPLOYEE.UPDATE_COMPENSATION")


async def test_hr_cannot_change_their_own_pay_bank_leave_or_placement(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, admin_id = await _register_tenant(client)
    own_code = "OWN_RECORD_CHANGE_NOT_ALLOWED"
    try:
        (branch,) = await _setup_branches(company_id=company_id, count=1)
        me = await _at_branch(client, headers, company_id, "HrPerson", branch)
        colleague = await _at_branch(client, headers, company_id, "Colleague", branch)
        for person in (me, colleague):
            await _setup_active_employment(company_id=company_id, employee_id=UUID(person["id"]))

        for code in _PAY_CODES:
            await _sql(
                company_id,
                "INSERT INTO role_permission (role_id, permission_id, data_scope) "
                "SELECT r.id, p.id, 'COMPANY' FROM role r, permission p "
                "WHERE r.company_id = :c AND r.code = 'HR_ADMIN' AND p.code = :code "
                "ON CONFLICT DO NOTHING",
                code=code,
            )

        async def act_as(roles: list[str]) -> dict[str, str]:
            actor, user_id = await _restricted_actor(
                company_id=company_id,
                role_codes=roles,
                branch_ids=[branch],
                employee_id=None,  # the login's token predates the link to the employee record
            )
            await _sql(
                company_id,
                "UPDATE employee SET user_id = :u WHERE company_id = :c AND id = :e",
                u=str(user_id),
                e=me["id"],
            )
            return actor

        async def codes(actor: dict[str, str], person: dict[str, str]) -> dict[str, tuple]:
            found = {}
            for path, body in _pay_writes(person["id"]):
                response = await client.post(path, headers=actor, json=body)
                error = response.json().get("error") or {}
                found[path.replace(person["id"], "{id}")] = (
                    response.status_code,
                    error.get("code"),
                    error.get("details") if response.status_code == 422 else None,
                )
            return found

        hr = await act_as(["HR_ADMIN"])
        refused = await codes(hr, me)
        assert {path: got[:2] for path, got in refused.items()} == dict.fromkeys(
            refused, (403, own_code)
        ), refused
        allowed = await codes(hr, colleague)
        assert all(got[1] not in (own_code, "PERMISSION_DENIED") for got in allowed.values()), (
            allowed
        )
        assert allowed["/v1/employees/{id}/bank"][0] == 201, allowed

        # An employee's own salary structure is reached by its id, not theirs: same rule.
        for person, expected in ((me, (403, own_code)), (colleague, (201, None))):
            structure = str(uuid4())
            await _sql(
                company_id,
                "INSERT INTO salary_structure "
                "(id, company_id, employee_id, code, name, is_active, version,"
                " created_at, updated_at) VALUES (:s, :c, :e, :code, 'Own', true, 1, now(), now())",
                s=structure,
                e=person["id"],
                code=f"OWN_{structure[:8]}",
            )
            base = f"/v1/payroll/salary-structures/{structure}"
            drafted = await client.post(f"{base}/versions", headers=hr, json={})
            error = drafted.json().get("error") or {}
            assert (drafted.status_code, error.get("code")) == expected, drafted.text
            if person is me:
                version = f"{base}/versions/{uuid4()}"
                match = {**hr, "If-Match": "1"}
                for sent in (
                    await client.patch(base, headers=match, json={"name": "Mine"}),
                    await client.post(
                        f"{version}/publish", headers=match, json={"effective_from": "2027-02-01"}
                    ),
                    await client.delete(version, headers=hr),
                ):
                    assert sent.status_code == 403, sent.text
                    assert sent.json()["error"]["code"] == own_code

        # A sole owner who is also on the payroll has nobody above them to do it.
        owner = await act_as(["COMPANY_ADMIN"])
        by_owner = await codes(owner, me)
        assert all(got[1] != own_code for got in by_owner.values()), by_owner
        assert by_owner["/v1/employees/{id}/bank"][0] == 201, by_owner
    finally:
        await _sql(company_id, "UPDATE employee SET user_id = NULL WHERE company_id = :c")
        for table in (
            "employee_bank",
            "employee_compensation",
            "employee_statutory",
            "salary_structure_version",
            "salary_structure",
        ):
            await _sql(company_id, f"DELETE FROM {table} WHERE company_id = :c")
        await _done(company_id, admin_id)
