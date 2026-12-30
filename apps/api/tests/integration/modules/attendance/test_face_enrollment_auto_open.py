"""Face enrollment that opens by itself when an employee sets up their login, HR-only reopening
(one person or many), the list of people HR has to open it for, and the reminder before it closes.
Accounts are set up through the real invite -> accept flow."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from tests.integration.modules.account_invite.test_account_invite import (
    _cleanup_extra_user_row,
    _cleanup_extra_user_sessions,
    _extra_user_id,
    _token_from_invite_url,
)
from tests.integration.modules.attendance.conftest import FakeFaceProvider
from tests.integration.modules.attendance.test_attendance_security import (
    _create_permission_scoped_user,
)
from tests.integration.modules.attendance.test_face_enrollment import (
    _employee,
    _open,
    _self_headers,
    _sql,
    _status,
    _submit,
    view_photos,
)
from tests.integration.modules.attendance.test_face_enrollment_policy import _set
from tests.integration.modules.attendance.test_in_app_notifications import _login_for_employee
from tests.integration.modules.organisation.test_registration_flow import VALID_PASSWORD

from hrms.core.config.settings import get_settings
from hrms.core.db.session import session_scope
from hrms.modules.attendance.face_enrollment_admin import remind_company
from hrms.modules.attendance.face_verification import FaceProviderNoFaceError
from hrms.modules.attendance.permissions import ATTENDANCE_FACE_ENROLLMENT_MANAGE

pytestmark = pytest.mark.asyncio

Tenant = tuple[dict[str, str], UUID]
START = "/v1/attendance/face-enrollment/me/window"
ROSTER = "/v1/attendance/face-enrollment/roster"
BULK = "/v1/attendance/face-enrollment/windows"
PROVIDER = "hrms.modules.attendance.dependencies.get_face_provider"


@pytest.fixture
async def invited_emails() -> AsyncIterator[list[str]]:
    """Requested before the tenant, so these user rows go last (their memberships go first)."""
    emails: list[str] = []
    yield emails
    for email in emails:
        user_id = await _extra_user_id(email=email)
        if user_id is not None:
            await _cleanup_extra_user_row(user_id=user_id)


@pytest.fixture
async def tenant(invited_emails: list[str], face_tenant: Tenant) -> AsyncIterator[Tenant]:
    yield face_tenant
    _, company_id = face_tenant
    await _sql(company_id, "DELETE FROM account_invite WHERE company_id = :cid")
    await _sql(company_id, "UPDATE employee SET user_id = NULL WHERE company_id = :cid")
    for email in invited_emails:
        user_id = await _extra_user_id(email=email)
        if user_id is not None:
            await _cleanup_extra_user_sessions(user_id=user_id)


@pytest.fixture
def provider(
    fake_face_provider: FakeFaceProvider, monkeypatch: pytest.MonkeyPatch
) -> FakeFaceProvider:
    """Account set-up asks for the provider itself, not through the app's dependency override."""
    monkeypatch.setattr(PROVIDER, lambda: fake_face_provider)
    return fake_face_provider


async def _new_login(
    client: AsyncClient, admin: dict[str, str], emails: list[str]
) -> tuple[str, dict[str, str]]:
    """Creates an employee and sets up their login; returns their id and their own headers."""
    email = f"face-{uuid4().hex[:10]}@example.com"
    emails.append(email)
    created = await client.post(
        "/v1/employees", headers=admin, json={"first_name": "Asha", "personal_email": email}
    )
    assert created.status_code == 201, created.text
    employee_id = str(created.json()["data"]["id"])
    return employee_id, await _set_up_login(client, admin, employee_id)


async def _set_up_login(
    client: AsyncClient, admin: dict[str, str], employee_id: str
) -> dict[str, str]:
    invite = await client.post(f"/v1/employees/{employee_id}/invite", headers=admin)
    assert invite.status_code == 201, invite.text
    token = _token_from_invite_url(invite.json()["data"]["invite_url"])
    accepted = await client.post(
        f"/v1/public/account-invites/{token}/accept",
        json={"password": VALID_PASSWORD, "first_name": "Asha", "last_name": "Rao"},
    )
    assert accepted.status_code == 201, accepted.text
    data = accepted.json()["data"]
    return {
        "Authorization": f"Bearer {data['access_token']}",
        "X-Company-Id": str(data["company_id"]),
    }


async def _windows(company_id: UUID) -> list[Any]:
    return await _sql(
        company_id,
        "SELECT id, employee_id, status, opened_by_user_id, opened_at, expires_at"
        " FROM face_enrollment_window WHERE company_id = :cid ORDER BY opened_at",
    )


async def _notes(company_id: UUID) -> list[Any]:
    return await _sql(
        company_id,
        "SELECT title, body, dedupe_key FROM notification WHERE company_id = :cid"
        " ORDER BY created_at",
    )


async def _face_emails(company_id: UUID) -> list[str]:
    rows = await _sql(
        company_id,
        "SELECT failure_kind FROM email_outbox WHERE company_id = :cid"
        " AND failure_kind LIKE 'face_enrollment%' ORDER BY created_at",
    )
    return [r[0] for r in rows]


async def _age_windows(company_id: UUID, *, opened: str, expires: str) -> None:
    await _sql(
        company_id,
        f"UPDATE face_enrollment_window SET opened_at = now() - interval '{opened}',"
        f" expires_at = now() + interval '{expires}' WHERE company_id = :cid",
    )


async def _use_up_tries(
    client: AsyncClient, me: dict[str, str], provider: FakeFaceProvider
) -> None:
    provider.fail_with["enroll"] = FaceProviderNoFaceError("no face")
    for _ in range(get_settings().face_enrollment_max_failed_attempts):
        assert (await _submit(client, me)).status_code == 422
    provider.fail_with.clear()


def _code(response: Any) -> str:
    return str(response.json()["error"]["code"])


# --- opening by itself -------------------------------------------------------------------------


async def test_setting_up_a_login_opens_enrollment_for_a_week_and_tells_the_employee(
    client: AsyncClient, tenant: Tenant, invited_emails: list[str], provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    await _set(client, admin, True)
    employee_id, me = await _new_login(client, admin, invited_emails)

    (window,) = await _windows(company_id)
    assert str(window.employee_id) == employee_id
    assert (window.status, window.opened_by_user_id) == ("OPEN", None)
    assert window.expires_at - window.opened_at == timedelta(days=7)
    (note,) = await _notes(company_id)
    assert note.title == "Face Enrollment Required"
    assert await _face_emails(company_id) == ["face_enrollment_requested"]
    (audit,) = await _sql(
        company_id,
        "SELECT actor_user_id, after_json FROM audit_log WHERE company_id = :cid"
        " AND action = 'FACE_ENROLLMENT_OPENED'",
    )
    assert audit[0] is None and audit[1]["source"] == "ACCOUNT_SETUP"

    # It is a real window: they can enroll straight away, and HR still has to approve.
    submitted = await _submit(client, me)
    assert submitted.status_code == 201, submitted.text
    assert (await _status(client, admin, employee_id))["enrollment_state"] == "PENDING_APPROVAL"


async def test_nothing_opens_when_the_company_does_not_require_it(
    client: AsyncClient, tenant: Tenant, invited_emails: list[str], provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    await _new_login(client, admin, invited_emails)
    assert await _windows(company_id) == []
    assert await _notes(company_id) == []


async def test_a_login_is_set_up_even_when_enrollment_cannot_open(
    client: AsyncClient,
    tenant: Tenant,
    invited_emails: list[str],
    provider: FakeFaceProvider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin, company_id = tenant
    await _set(client, admin, True)

    monkeypatch.setattr(PROVIDER, lambda: None)  # no face service configured
    _, me = await _new_login(client, admin, invited_emails)
    assert (await client.get("/v1/attendance/face-enrollment/me", headers=me)).status_code == 200

    async def broken(self: Any, session: Any, **_: Any) -> Any:
        await session.execute(text("SELECT * FROM no_such_table"))  # aborts the transaction

    monkeypatch.setattr(PROVIDER, lambda: provider)
    monkeypatch.setattr(
        "hrms.modules.attendance.face_service.FaceEnrollmentWindowRepository.insert", broken
    )
    _, me = await _new_login(client, admin, invited_emails)
    assert (await client.get("/v1/attendance/face-enrollment/me", headers=me)).status_code == 200
    assert await _windows(company_id) == []


async def test_a_window_opened_before_there_was_a_login_starts_again(
    client: AsyncClient, tenant: Tenant, invited_emails: list[str], provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    await _set(client, admin, True)
    email = f"face-{uuid4().hex[:10]}@example.com"
    invited_emails.append(email)
    created = await client.post(
        "/v1/employees", headers=admin, json={"first_name": "Asha", "personal_email": email}
    )
    employee_id = str(created.json()["data"]["id"])
    assert (await _open(client, admin, employee_id)).status_code == 201
    await _age_windows(company_id, opened="6 days", expires="1 hour")

    await _set_up_login(client, admin, employee_id)

    old, new = await _windows(company_id)
    assert (old.status, new.status) == ("CANCELLED", "OPEN")
    assert new.expires_at - datetime.now(UTC) > timedelta(days=6)


# --- the employee can no longer reopen it --------------------------------------------------------


async def test_employee_start_returns_the_open_window_unchanged_and_never_opens_one(
    client: AsyncClient, tenant: Tenant, provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    employee_id = await _employee(client, admin)
    me = await _self_headers(company_id, employee_id)

    never = await client.post(START, headers=me)
    assert (never.status_code, _code(never)) == (409, "FACE_ENROLLMENT_NOT_OPEN")
    assert "Ask HR" in never.json()["error"]["message"]
    assert await _windows(company_id) == []

    opened = (await _open(client, admin, employee_id)).json()["data"]
    started = await client.post(START, headers=me)
    assert started.status_code == 201
    assert started.json()["data"]["id"] == opened["id"]
    assert started.json()["data"]["expires_at"] == opened["expires_at"]

    await _age_windows(company_id, opened="8 days", expires="-1 day")
    assert _code(await client.post(START, headers=me)) == "FACE_ENROLLMENT_NOT_OPEN"
    assert len(await _windows(company_id)) == 1


async def test_after_a_rejection_only_hr_can_open_it_again(
    client: AsyncClient, tenant: Tenant, provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    employee_id = await _employee(client, admin)
    me, _ = await _login_for_employee(company_id, employee_id)
    await _open(client, admin, employee_id)
    assert (await _submit(client, me)).status_code == 201
    rejected = await client.post(
        f"/v1/attendance/face-profiles/{employee_id}/reject", headers=admin, json={}
    )
    assert rejected.status_code == 200, rejected.text
    assert "Ask HR to open it again" in (await _notes(company_id))[-1].body

    assert _code(await client.post(START, headers=me)) == "FACE_ENROLLMENT_NOT_OPEN"
    assert (await _open(client, admin, employee_id)).status_code == 201
    assert (await _submit(client, me)).status_code == 201

    # Told again the second time, though it is the same profile.
    again = await client.post(
        f"/v1/attendance/face-profiles/{employee_id}/reject", headers=admin, json={}
    )
    assert again.status_code == 200, again.text
    titles = [note.title for note in await _notes(company_id)]
    assert titles.count("Your face enrollment was rejected") == 2


async def test_used_up_tries_are_not_reset_by_the_employee_but_hr_can_open_again(
    client: AsyncClient, tenant: Tenant, provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    employee_id = await _employee(client, admin)
    me = await _self_headers(company_id, employee_id)
    await _open(client, admin, employee_id)
    await _use_up_tries(client, me, provider)

    assert _code(await client.post(START, headers=me)) == "FACE_ENROLLMENT_ATTEMPTS_EXCEEDED"
    assert (await _status(client, admin, employee_id))["attempts_remaining"] == 0

    # The old window has days left on it, but HR need not cancel it first.
    assert (await _open(client, admin, employee_id)).status_code == 201
    assert [w.status for w in await _windows(company_id)] == ["CANCELLED", "OPEN"]
    assert (await _submit(client, me)).status_code == 201


# --- HR: the list, and opening for several ------------------------------------------------------


async def _roster(client: AsyncClient, headers: dict[str, str], **params: Any) -> dict[str, Any]:
    response = await client.get(ROSTER, headers=headers, params=params)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["pagination"]["total"] >= len(body["data"])
    return {row["employee_id"]: row for row in body["data"]}


async def test_the_list_shows_who_hr_has_to_open_it_for_and_who_can_enroll_now(
    client: AsyncClient, tenant: Tenant, provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    never, lapsed, usable, spent, pending = [
        await _employee(client, admin, name)
        for name in ("Never", "Lapsed", "Usable", "Spent", "Pending")
    ]
    await _open(client, admin, lapsed)
    await _sql(
        company_id,
        "UPDATE face_enrollment_window SET opened_at = now() - interval '8 days',"
        f" expires_at = now() - interval '1 day'"
        f" WHERE company_id = :cid AND employee_id = '{lapsed}'",
    )
    await _open(client, admin, usable)
    await _open(client, admin, spent)
    await _use_up_tries(client, await _self_headers(company_id, spent), provider)
    await _open(client, admin, pending)
    assert (await _submit(client, await _self_headers(company_id, pending))).status_code == 201
    await _login_for_employee(company_id, never)

    waiting = await _roster(client, admin)
    assert set(waiting) == {never, lapsed, spent}
    assert waiting[never]["enrollment_state"] == "NOT_ENROLLED"
    assert waiting[never]["has_login"] is True and waiting[lapsed]["has_login"] is False
    assert waiting[never]["window_expires_at"] is None
    assert waiting[lapsed]["window_expires_at"] and not waiting[lapsed]["tries_used_up"]
    assert waiting[spent]["tries_used_up"] is True

    can_enroll = await _roster(client, admin, view="OPEN")
    assert set(can_enroll) == {usable}
    assert can_enroll[usable]["enrollment_state"] == "ENROLLMENT_AVAILABLE"

    first = await client.get(ROSTER, headers=admin, params={"per_page": 1})
    assert len(first.json()["data"]) == 1 and first.json()["pagination"]["total"] == 3
    assert (await client.get(ROSTER, headers=admin, params={"view": "X"})).status_code == 422

    # Enrolled people and people who have gone are nobody HR has to chase.
    approve = f"/v1/attendance/face-profiles/{pending}/approve"
    await view_photos(client, admin, pending)
    assert (await client.post(approve, headers=admin)).status_code == 200
    await _sql(company_id, f"UPDATE employee SET is_active = false WHERE id = '{never}'")
    assert set(await _roster(client, admin)) == {lapsed, spent}
    assert set(await _roster(client, admin, view="OPEN")) == {usable}


async def test_opening_for_several_reports_each_person_and_one_refusal_stops_nobody(
    client: AsyncClient, tenant: Tenant, face_tenant_b: Tenant, provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    admin_b, company_b = face_tenant_b
    ready, already, no_login = [
        await _employee(client, admin, name) for name in ("Ready", "Already", "NoLogin")
    ]
    await _login_for_employee(company_id, ready)
    await _login_for_employee(company_id, already)
    await _open(client, admin, already)
    stranger = await _employee(client, admin_b)

    ids = [ready, already, no_login, stranger, ready]  # a repeat counts once
    response = await client.post(BULK, headers=admin, json={"employee_ids": ids})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["opened"] == 1
    results = {r["employee_id"]: r for r in data["results"]}
    assert len(data["results"]) == 4
    assert results[ready]["opened"] and results[ready]["notification_status"] == "QUEUED"
    assert results[already]["code"] == "FACE_ENROLLMENT_WINDOW_ALREADY_OPEN"
    assert results[no_login]["code"] == "NO_LOGIN"
    assert results[stranger]["code"] == "NOT_FOUND"  # says nothing about another company
    assert {str(w.employee_id) for w in await _windows(company_id)} == {ready, already}
    assert await _windows(company_b) == []

    # Sending it again opens nothing twice.
    again = await client.post(BULK, headers=admin, json={"employee_ids": [ready]})
    assert again.json()["data"]["opened"] == 0
    assert len(await _windows(company_id)) == 2


async def test_an_unexpected_failure_for_one_person_does_not_undo_the_others(
    client: AsyncClient,
    tenant: Tenant,
    provider: FakeFaceProvider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from hrms.modules.attendance.repository import FaceEnrollmentWindowRepository

    admin, company_id = tenant
    people = sorted([await _employee(client, admin, n) for n in ("A", "B", "C")])
    for person in people:
        await _login_for_employee(company_id, person)
    insert = FaceEnrollmentWindowRepository.insert

    async def flaky(self: Any, session: Any, *, data: dict[str, Any]) -> Any:
        if str(data["employee_id"]) == people[1]:
            await session.execute(text("SELECT * FROM no_such_table"))
        return await insert(self, session, data=data)

    monkeypatch.setattr(FaceEnrollmentWindowRepository, "insert", flaky)
    response = await client.post(BULK, headers=admin, json={"employee_ids": people})
    assert response.status_code == 200, response.text
    results = response.json()["data"]["results"]
    assert [r["opened"] for r in results] == [True, False, True]
    assert results[1]["code"] == "FAILED" and "no_such_table" not in str(results[1])
    assert {str(w.employee_id) for w in await _windows(company_id)} == {people[0], people[2]}


async def test_the_list_and_bulk_opening_respect_permission_scope_and_limits(
    client: AsyncClient, tenant: Tenant, provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    mine, other = await _employee(client, admin, "Mine"), await _employee(client, admin, "Other")
    await _login_for_employee(company_id, mine)
    employee, _ = await _login_for_employee(company_id, other)
    assert (await client.get(ROSTER, headers=employee)).status_code == 403
    bulk = {"employee_ids": [other]}
    assert (await client.post(BULK, headers=employee, json=bulk)).status_code == 403

    # Holds the permission, but only for themselves.
    narrow, _ = await _create_permission_scoped_user(
        company_id=company_id,
        permission_codes=[ATTENDANCE_FACE_ENROLLMENT_MANAGE],
        data_scope="SELF",
        caller_employee_id=UUID(mine),
    )
    assert set(await _roster(client, narrow)) == {mine}
    result = (await client.post(BULK, headers=narrow, json=bulk)).json()["data"]["results"]
    assert [r["code"] for r in result] == ["NOT_FOUND"]

    for bad in ({"employee_ids": []}, {"employee_ids": [str(uuid4()) for _ in range(101)]}, {}):
        assert (await client.post(BULK, headers=admin, json=bad)).status_code == 422


# --- the reminder ------------------------------------------------------------------------------


async def _remind(company_id: UUID) -> int:
    async with session_scope(company_id=str(company_id)) as session:
        return await remind_company(session, get_settings(), company_id)


async def test_reminds_once_before_the_window_closes(
    client: AsyncClient, tenant: Tenant, provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    employee_id = await _employee(client, admin)
    await _login_for_employee(company_id, employee_id)
    await _open(client, admin, employee_id)

    assert await _remind(company_id) == 0  # a week left
    await _age_windows(company_id, opened="5 days", expires="49 hours")
    assert await _remind(company_id) == 0  # tomorrow's run is still in time
    await _age_windows(company_id, opened="5 days", expires="47 hours")
    assert await _remind(company_id) == 1
    await _remind(company_id)  # the next day, or a repeated firing

    asked, reminder = await _notes(company_id)
    assert asked.title == "Face Enrollment Required"
    assert reminder.title == "Face Enrollment Closes Soon"
    assert "ask HR to open it again" in reminder.body
    assert await _face_emails(company_id) == [
        "face_enrollment_requested",
        "face_enrollment_reminder",
    ]


async def test_no_reminder_when_there_is_nothing_the_employee_can_still_do(
    client: AsyncClient, tenant: Tenant, provider: FakeFaceProvider
) -> None:
    admin, company_id = tenant
    employee_id = await _employee(client, admin)
    await _open(client, admin, employee_id)
    await _age_windows(company_id, opened="6 days", expires="1 day")
    assert await _remind(company_id) == 0  # no login to remind

    me, _ = await _login_for_employee(company_id, employee_id)
    await _age_windows(company_id, opened="1 hour", expires="1 day")
    assert await _remind(company_id) == 0  # only just told
    await _age_windows(company_id, opened="6 days", expires="-1 hour")
    assert await _remind(company_id) == 0  # already closed

    await _age_windows(company_id, opened="6 days", expires="1 day")
    assert await _remind(company_id) == 1
    await _use_up_tries(client, me, provider)
    assert await _remind(company_id) == 0  # no tries left

    await _open(client, admin, employee_id)
    assert (await _submit(client, me)).status_code == 201
    await _sql(
        company_id,
        "UPDATE face_enrollment_window SET opened_at = now() - interval '6 days',"
        " expires_at = now() + interval '1 day' WHERE company_id = :cid",
    )
    assert await _remind(company_id) == 0  # submitted, waiting for HR
