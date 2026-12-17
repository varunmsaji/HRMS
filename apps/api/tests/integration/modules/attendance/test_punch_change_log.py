"""`GET /v1/attendance/punch-changes` — who changed which punch, when, and why.

The log is derived from the append-only `punch` / `punch_dismissal` rows, so these tests drive the
real write paths (single on-behalf punch, whole-day entry, an auto-approved WRONG_PUNCH
regularization) and read the result back through the endpoint, including the scope a plain
employee gets.
"""

from uuid import UUID

import pytest
from httpx import AsyncClient

from hrms.modules.attendance.permissions import ATTENDANCE_VIEW

from .test_attendance_day import (
    _build_wired_employee,
    _cleanup,
    _cleanup_attendance_day,
    _punch,
    _register_tenant,
)
from .test_attendance_security import _cleanup_scoped_users, _create_permission_scoped_user
from .test_manual_day_entry import _body, _record
from .test_regularization import _cleanup_regularization, _create_regularization_policy

pytestmark = pytest.mark.asyncio

_DAY = "2026-08-10"


async def _changes(client: AsyncClient, headers: dict[str, str], **params: str) -> list[dict]:
    response = await client.get("/v1/attendance/punch-changes", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return list(response.json()["data"])


async def test_manual_entries_are_listed_with_who_when_and_why(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        wired = await _build_wired_employee(client, headers)
        eid = wired["employee"]["id"]
        assert await _changes(client, headers, employee_id=eid) == []

        single = await client.post(
            "/v1/attendance/punches",
            headers=headers,
            json={
                "employee_id": eid,
                "punch_time": f"{_DAY}T18:00:00Z",
                "direction": "OUT",
                "reference": "Forgot to punch out",
            },
        )
        assert single.status_code == 201, single.text

        (row,) = await _changes(client, headers, employee_id=eid)
        assert row["kind"] == "ADDED" and row["source"] == "ADMIN"
        assert row["direction"] == "OUT" and row["reason"] == "Forgot to punch out"
        assert row["punch_id"] == single.json()["data"]["id"]
        assert row["changed_by_user_id"] == str(user_id)
        assert row["changed_by_name"], "the change is attributed to a name, never a bare id"
        assert row["changed_at"] and row["employee_name"]

        # a whole-day entry on another day adds two more, newest change first
        day2 = await _record(
            client,
            headers,
            _body([eid], punch_in_at="2026-08-11T09:00:00Z", punch_out_at="2026-08-11T18:00:00Z"),
        )
        assert day2.status_code == 200, day2.text
        rows = await _changes(client, headers, employee_id=eid)
        assert len(rows) == 3
        assert [r["reason"] for r in rows[:2]] == ["Biometric device was offline"] * 2
        assert rows[2]["reason"] == "Forgot to punch out", "older change comes last"
        assert [r["changed_at"] for r in rows] == sorted(
            (r["changed_at"] for r in rows), reverse=True
        )

        # the date filter is the day that was changed, not when it was changed
        on_11th = await _changes(client, headers, date_from="2026-08-11", date_to="2026-08-11")
        assert len(on_11th) == 2
        assert await _changes(client, headers, date_from="2026-09-01") == []
    finally:
        await _cleanup_attendance_day(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_wrong_punch_regularization_shows_the_replaced_time_and_both_people(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        wired = await _build_wired_employee(client, headers)
        eid = wired["employee"]["id"]
        await _create_regularization_policy(client, headers, approval_chain="AUTO")
        await _punch(client, headers, employee_id=eid, hour=10, minute=30, direction="IN")
        await _punch(client, headers, employee_id=eid, hour=18, minute=0, direction="OUT")

        created = await client.post(
            "/v1/regularizations",
            headers=headers,
            json={
                "employee_id": eid,
                "attendance_date": _DAY,
                "request_type": "WRONG_PUNCH",
                "reason": "Punched in at the wrong time",
                "requested_punches": [{"direction": "IN", "requested_time": f"{_DAY}T09:00:00Z"}],
            },
        )
        assert created.status_code == 201, created.text

        rows = await _changes(client, headers, employee_id=eid)
        # the two seeded punches were typed in by hand too; the correction is the newest change
        assert [r["kind"] for r in rows] == ["REPLACED", "ADDED", "ADDED"]
        row = rows[0]
        assert row["kind"] == "REPLACED" and row["source"] == "REGULARIZATION"
        assert row["punch_time"] == f"{_DAY}T09:00:00Z"
        assert row["replaced_punch_time"] == f"{_DAY}T10:30:00Z"
        assert row["replaced_direction"] == "IN"
        assert row["reason"] == "Punched in at the wrong time"
        assert row["regularization_request_id"] == created.json()["data"]["id"]
        assert row["changed_by_name"] and row["requested_by_name"]
    finally:
        await _cleanup_regularization(company_id=company_id)
        await _cleanup_attendance_day(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_an_employee_sees_changes_to_their_own_days_only(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        wired = await _build_wired_employee(client, headers)
        eid = wired["employee"]["id"]
        other = (
            await client.post("/v1/employees", headers=headers, json={"first_name": "Ravi"})
        ).json()["data"]["id"]
        recorded = await _record(client, headers, _body([eid, other]))
        assert recorded.status_code == 200, recorded.text

        scoped_headers, _ = await _create_permission_scoped_user(
            company_id=company_id,
            permission_codes=[ATTENDANCE_VIEW],
            data_scope="SELF",
            caller_employee_id=UUID(eid),
        )
        mine = await _changes(client, scoped_headers)
        assert len(mine) == 2
        assert {r["employee_id"] for r in mine} == {eid}
        assert all(r["changed_by_name"] for r in mine), "they can see who changed their day"
        # asking for a colleague's log is empty, not an error that reveals they exist
        assert await _changes(client, scoped_headers, employee_id=other) == []

        everyone = await _changes(client, headers)
        assert len(everyone) == 4
    finally:
        await _cleanup_scoped_users()
        await _cleanup_attendance_day(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)
