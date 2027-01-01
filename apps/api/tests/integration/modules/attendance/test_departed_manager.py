"""A correction or overtime record waiting for a manager who has left goes to someone who can decide
it: the employee's present manager, or HR, who then decides it in one step."""

from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from tests.integration.modules.attendance.test_attendance_day import (
    _build_wired_employee,
    _cleanup_attendance_day,
    _register_tenant,
)
from tests.integration.modules.attendance.test_attendance_security import (
    _add_reportee_employee,
    _cleanup_scoped_users,
    _create_permission_scoped_user,
)
from tests.integration.modules.attendance.test_overtime_record import (
    _cleanup_overtime,
    _create_overtime_policy,
    _get_overtime_record_for_day,
    _ot_calculate_day,
)
from tests.integration.modules.attendance.test_regularization import (
    _cleanup_regularization,
    _create_regularization_policy,
    _requested_punches,
)
from tests.integration.modules.organisation.test_registration_flow import _cleanup

from hrms.core.db.session import get_session_factory, set_rls_company_id
from hrms.modules.attendance.departed_approvers import reroute_departed_approvers
from hrms.modules.notification.approvals import (
    OVERTIME_FLOW,
    REGULARIZATION_FLOW,
    notify_approval_change,
)
from hrms.shared.business_time import business_today

pytestmark = pytest.mark.asyncio

DAY = "2026-08-10"
KINDS = ["regularization", "overtime"]


class World:
    def __init__(self, client: AsyncClient, kind: str) -> None:
        self.client, self.kind = client, kind
        self.base = "/v1/regularizations" if kind == "regularization" else "/v1/overtime"

    async def build(self, chain: str) -> None:
        self.admin, self.company_id, self.user_id = await _register_tenant(self.client)
        self.wired = await _build_wired_employee(self.client, self.admin)
        self.manager = self.wired["employee"]["id"]
        self.employee = await self.person("Reportee", UUID(self.manager))
        create = (
            _create_regularization_policy
            if self.kind == "regularization"
            else _create_overtime_policy
        )
        await create(self.client, self.admin, approval_chain=chain)

    async def person(self, name: str, manager: UUID | None) -> str:
        made = await _add_reportee_employee(
            self.client,
            self.admin,
            wired=self.wired,
            first_name=name,
            reporting_manager_id=manager,
        )
        return str(made["id"])

    async def raise_request(self) -> dict[str, Any]:
        if self.kind == "overtime":
            await _ot_calculate_day(self.client, self.admin, employee_id=self.employee, day=DAY)
            return await _get_overtime_record_for_day(
                self.client, self.admin, employee_id=self.employee, day=DAY
            )
        made = await self.client.post(
            self.base,
            headers=self.admin,
            json={
                "employee_id": self.employee,
                "attendance_date": DAY,
                "request_type": "MISSING_PUNCH",
                "reason": "x",
                "requested_punches": _requested_punches(DAY),
            },
        )
        assert made.status_code == 201, made.text
        return dict(made.json()["data"])

    async def leave(self, employee_id: str, *, through_api: bool, days_ago: int = 3) -> None:
        last_day = business_today("Asia/Kolkata") - timedelta(days=days_ago)
        rows = (
            await self.client.get(f"/v1/employees/{employee_id}/employments", headers=self.admin)
        ).json()["data"]
        if through_api:
            done = await self.client.post(
                f"/v1/employees/{employee_id}/employments/{rows[0]['id']}/terminate",
                headers={**self.admin, "If-Match": str(rows[0]["version"])},
                json={"last_working_day": last_day.isoformat()},
            )
            assert done.status_code == 200, done.text
            return
        await self.sql(
            "UPDATE employment SET last_working_day = :d, status = 'TERMINATED' "
            "WHERE company_id = :c AND employee_id = :e",
            d=last_day,
            e=employee_id,
        )

    async def sql(self, statement: str, **params: Any) -> None:
        async with get_session_factory()() as session:
            await set_rls_company_id(session, str(self.company_id))
            await session.execute(text(statement), {"c": str(self.company_id), **params})
            await session.commit()

    async def get(self, request_id: str) -> dict[str, Any]:
        response = await self.client.get(f"{self.base}/{request_id}", headers=self.admin)
        assert response.status_code == 200, response.text
        return dict(response.json()["data"])

    async def approver(self, scope: str, employee_id: str | None) -> dict[str, str]:
        code = f"ATTENDANCE.{self.kind.upper()}_APPROVE"
        headers, _ = await _create_permission_scoped_user(
            company_id=self.company_id,
            permission_codes=[code],
            data_scope=scope,
            caller_employee_id=UUID(employee_id) if employee_id else None,
        )
        return headers

    async def approve(self, who: dict[str, str], request: dict[str, Any]) -> Any:
        return await self.client.post(
            f"{self.base}/{request['id']}/approve",
            headers={**who, "If-Match": str(request["version"])},
            json={"reviewer_comment": "ok"},
        )

    async def reroute(self) -> int:
        async with get_session_factory()() as session:
            await set_rls_company_id(session, str(self.company_id))
            moved = await reroute_departed_approvers(session, self.company_id)
            await session.commit()
            return moved

    async def told(self, request_id: str) -> set[str]:
        """The logins with an unread notification about this request."""
        async with get_session_factory()() as session:
            await set_rls_company_id(session, str(self.company_id))
            rows = await session.execute(
                text(
                    "SELECT recipient_user_id FROM notification "
                    "WHERE company_id = :c AND entity_id = :r AND read_at IS NULL"
                ),
                {"c": str(self.company_id), "r": request_id},
            )
            return {str(row[0]) for row in rows}

    async def clean(self) -> None:
        await _cleanup_overtime(company_id=self.company_id)
        await _cleanup_regularization(company_id=self.company_id)
        await _cleanup_attendance_day(company_id=self.company_id)
        await _cleanup(company_id=self.company_id, user_id=self.user_id)
        await _cleanup_scoped_users()


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("chain", ["MANAGER", "MANAGER_THEN_HR"])
async def test_hr_decides_in_one_step_before_anything_was_moved(
    client: AsyncClient, seeded_plan_catalogue: None, kind: str, chain: str
) -> None:
    w = World(client, kind)
    await w.build(chain)
    try:
        request = await w.raise_request()
        assert request["approval_stage"] == "MANAGER"
        hr = await w.approver("COMPANY", None)
        assert (await w.approve(hr, request)).status_code == 403  # the manager still works here

        await w.leave(w.manager, through_api=False)
        other = await w.approver("REPORTEES", await w.person("Bystander", None))
        assert (await w.approve(other, request)).status_code in (403, 404)
        decided = await w.approve(hr, request)
        assert decided.status_code == 200, decided.text
        data = decided.json()["data"]
        assert data["status"] == "APPROVED"
        last = [a for a in data["actions"] if a["action"] == "APPROVED"]
        assert [a["stage"] for a in last] == ["HR"]
        assert not [a for a in data["actions"] if a["action"] == "STAGE_APPROVED"]
    finally:
        await w.clean()


@pytest.mark.parametrize("kind", KINDS)
async def test_terminating_the_manager_moves_their_open_requests_to_hr(
    client: AsyncClient, seeded_plan_catalogue: None, kind: str
) -> None:
    w = World(client, kind)
    await w.build("MANAGER_THEN_HR")
    try:
        request = await w.raise_request()
        await w.sql(
            "UPDATE employee_assignment SET reporting_manager_id = NULL "
            "WHERE company_id = :c AND employee_id = :e",
            e=w.employee,
        )
        await w.leave(w.manager, through_api=True)
        moved = await w.get(request["id"])
        assert moved["approval_stage"] == "HR"
        assert moved["resolved_approver_manager_id"] is None
        assert "The manager has left; moved to HR" in [a["comment"] for a in moved["actions"]]
        assert await w.reroute() == 0  # running it again changes nothing
        decided = await w.approve(await w.approver("COMPANY", None), moved)
        assert decided.status_code == 200, decided.text
        assert decided.json()["data"]["status"] == "APPROVED"
    finally:
        await w.clean()


@pytest.mark.parametrize("kind", KINDS)
async def test_the_nightly_run_hands_requests_to_the_new_manager(
    client: AsyncClient, seeded_plan_catalogue: None, kind: str
) -> None:
    w = World(client, kind)
    await w.build("MANAGER")
    try:
        request = await w.raise_request()
        successor = await w.person("Successor", None)
        await w.sql(
            "UPDATE employee_assignment SET reporting_manager_id = :m "
            "WHERE company_id = :c AND employee_id = :e",
            m=successor,
            e=w.employee,
        )
        assert await w.reroute() == 0  # a new manager alone moves nothing
        await w.leave(w.manager, through_api=False)
        assert await w.reroute() == 1
        moved = await w.get(request["id"])
        assert moved["approval_stage"] == "MANAGER"
        assert moved["resolved_approver_manager_id"] == successor
        decided = await w.approve(await w.approver("REPORTEES", successor), moved)
        assert decided.status_code == 200, decided.text
    finally:
        await w.clean()


@pytest.mark.parametrize("kind", KINDS)
async def test_a_manager_on_notice_still_decides(
    client: AsyncClient, seeded_plan_catalogue: None, kind: str
) -> None:
    w = World(client, kind)
    await w.build("MANAGER")
    try:
        request = await w.raise_request()
        await w.leave(w.manager, through_api=False, days_ago=-5)
        assert await w.reroute() == 0
        decided = await w.approve(await w.approver("REPORTEES", w.manager), request)
        assert decided.status_code == 200, decided.text
    finally:
        await w.clean()


@pytest.mark.parametrize("kind", KINDS)
async def test_a_new_request_never_names_a_manager_who_left(
    client: AsyncClient, seeded_plan_catalogue: None, kind: str
) -> None:
    w = World(client, kind)
    await w.build("MANAGER")
    try:
        await w.leave(w.manager, through_api=False)
        request = await w.raise_request()
        assert request["approval_stage"] == "HR"
        assert request["resolved_approver_manager_id"] is None
    finally:
        await w.clean()


@pytest.mark.parametrize("kind", KINDS)
async def test_whoever_can_now_decide_is_told_and_the_departed_manager_is_not(
    client: AsyncClient, seeded_plan_catalogue: None, kind: str
) -> None:
    w = World(client, kind)
    await w.build("MANAGER")
    try:
        code = f"ATTENDANCE.{kind.upper()}_APPROVE"
        logins: dict[str, str] = {}
        successor = await w.person("Successor", None)
        for name, scope, employee in (
            ("manager", "REPORTEES", w.manager),
            ("successor", "REPORTEES", successor),
            ("hr", "COMPANY", None),
        ):
            _, user_id = await _create_permission_scoped_user(
                company_id=w.company_id,
                permission_codes=[code],
                data_scope=scope,
                caller_employee_id=UUID(employee) if employee else None,
            )
            logins[name] = str(user_id)
            if employee:
                await w.sql(
                    "UPDATE employee SET user_id = :u WHERE company_id = :c AND id = :e",
                    u=str(user_id),
                    e=employee,
                )
        request = await w.raise_request()
        # Overtime is detected, not submitted: nobody is told until something changes it.
        first = {logins["manager"]} if kind == "regularization" else set()
        assert await w.told(request["id"]) == first

        set_manager = (
            "UPDATE employee_assignment SET reporting_manager_id = :m "
            "WHERE company_id = :c AND employee_id = :e"
        )
        await w.sql(set_manager, m=successor, e=w.employee)
        await w.leave(w.manager, through_api=False)
        assert await w.reroute() == 1
        assert await w.told(request["id"]) == {logins["successor"]}

        await w.sql(set_manager, m=None, e=w.employee)
        await w.leave(successor, through_api=False)

        # Not moved yet: anyone asking who decides it is already pointed at HR.
        flow = REGULARIZATION_FLOW if kind == "regularization" else OVERTIME_FLOW
        async with get_session_factory()() as session:
            await set_rls_company_id(session, str(w.company_id))
            await notify_approval_change(
                session,
                flow,
                company_id=w.company_id,
                entity_id=UUID(request["id"]),
                actor_user_id=None,
                reassigned_version=99,
            )
            await session.commit()
        told = await w.told(request["id"])
        assert logins["hr"] in told
        assert not told & {logins["manager"], logins["successor"]}

        assert await w.reroute() == 1
        told = await w.told(request["id"])
        assert logins["hr"] in told
        assert not told & {logins["manager"], logins["successor"]}
    finally:
        await w.sql("UPDATE employee SET user_id = NULL WHERE company_id = :c")
        await w.clean()
