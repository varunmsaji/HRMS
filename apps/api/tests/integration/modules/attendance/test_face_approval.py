"""HR's side of a submitted enrollment: being told about it, finding it in the list, being reminded,
and only being able to approve photos they have been shown."""

from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from tests.integration.modules.attendance.conftest import FakeFaceProvider, FakePhotoStorage
from tests.integration.modules.attendance.test_attendance_security import (
    _create_permission_scoped_user,
)
from tests.integration.modules.attendance.test_face_enrollment import (
    ANGLES,
    _employee,
    _open,
    _self_headers,
    _sql,
    _submit,
    view_photos,
)

from hrms.core.config.settings import get_settings
from hrms.core.db.session import session_scope
from hrms.modules.attendance.face_enrollment_admin import remind_reviewers
from hrms.modules.attendance.permissions import (
    ATTENDANCE_FACE_ENROLLMENT_MANAGE,
    ATTENDANCE_PUNCH,
)
from hrms.modules.attendance.tasks import _send_face_enrollment_reminders

pytestmark = pytest.mark.asyncio

Tenant = tuple[dict[str, str], UUID]
ROSTER = "/v1/attendance/face-enrollment/roster"


@pytest.fixture(autouse=True)
def _engine(fake_face_provider: FakeFaceProvider, fake_photo_storage: FakePhotoStorage) -> None:
    """Every test here needs the fake provider and in-memory photo storage."""


async def _pending(
    client: AsyncClient, tenant: Tenant, name: str = "Asha"
) -> tuple[str, dict[str, str]]:
    admin, company_id = tenant
    employee_id = await _employee(client, admin, name)
    assert (await _open(client, admin, employee_id)).status_code == 201
    me = await _self_headers(company_id, employee_id)
    assert (await _submit(client, me)).status_code == 201
    return employee_id, me


async def _decide(
    client: AsyncClient, headers: dict[str, str], employee_id: str, action: str
) -> Any:
    return await client.post(
        f"/v1/attendance/face-profiles/{employee_id}/{action}", headers=headers, json={}
    )


async def _another_hr(company_id: UUID, employee_id: str) -> tuple[dict[str, str], UUID]:
    """A second HR person, whose own employee record is `employee_id`."""
    return await _create_permission_scoped_user(
        company_id=company_id,
        permission_codes=[ATTENDANCE_FACE_ENROLLMENT_MANAGE, ATTENDANCE_PUNCH],
        data_scope="COMPANY",
        caller_employee_id=UUID(employee_id),
    )


async def _requests(company_id: UUID) -> list[Any]:
    return await _sql(
        company_id,
        "SELECT recipient_user_id, title, body, action_url, read_at FROM notification"
        " WHERE company_id = :cid AND type = 'FACE_APPROVAL_REQUESTED' ORDER BY created_at",
    )


# --- approving needs the photos -----------------------------------------------------------------


@pytest.mark.parametrize("seen", [(), ("front",), ("front", "left")])
async def test_approval_is_refused_until_every_photo_was_shown(
    client: AsyncClient, face_tenant: Tenant, seen: tuple[str, ...]
) -> None:
    admin, _ = face_tenant
    employee_id, _ = await _pending(client, face_tenant)
    await view_photos(client, admin, employee_id, seen)

    refused = await _decide(client, admin, employee_id, "approve")
    assert refused.status_code == 409, refused.text
    assert refused.json()["error"]["code"] == "FACE_REVIEW_PHOTOS_NOT_VIEWED"

    await view_photos(client, admin, employee_id, [a for a in ANGLES if a not in seen])
    assert (await _decide(client, admin, employee_id, "approve")).status_code == 200


async def test_photos_a_colleague_opened_do_not_count(
    client: AsyncClient, face_tenant: Tenant
) -> None:
    admin, company_id = face_tenant
    employee_id, _ = await _pending(client, face_tenant)
    other, _ = await _another_hr(company_id, await _employee(client, admin, "Hema"))
    await view_photos(client, other, employee_id)

    assert (await _decide(client, admin, employee_id, "approve")).status_code == 409
    assert (await _decide(client, other, employee_id, "approve")).status_code == 200


async def test_photos_of_an_earlier_submission_do_not_count(
    client: AsyncClient, face_tenant: Tenant
) -> None:
    """The same profile row is reused, so seeing the first set must not approve the second."""
    admin, _ = face_tenant
    employee_id, me = await _pending(client, face_tenant)
    await view_photos(client, admin, employee_id)
    assert (await _decide(client, admin, employee_id, "reject")).status_code == 200
    assert (await _open(client, admin, employee_id)).status_code == 201
    assert (await _submit(client, me)).status_code == 201

    assert (await _decide(client, admin, employee_id, "approve")).status_code == 409
    await view_photos(client, admin, employee_id)
    assert (await _decide(client, admin, employee_id, "approve")).status_code == 200


async def test_an_older_enrollment_with_only_a_front_photo_can_still_be_approved(
    client: AsyncClient, face_tenant: Tenant, fake_photo_storage: FakePhotoStorage
) -> None:
    admin, _ = face_tenant
    employee_id, _ = await _pending(client, face_tenant)
    for key in [k for k in fake_photo_storage.objects if "." in k.rsplit("/", 1)[-1]]:
        del fake_photo_storage.objects[key]

    assert (await _decide(client, admin, employee_id, "approve")).status_code == 409
    await view_photos(client, admin, employee_id, ["front"])
    assert (await _decide(client, admin, employee_id, "approve")).status_code == 200


async def test_rejecting_needs_no_photos(client: AsyncClient, face_tenant: Tenant) -> None:
    admin, _ = face_tenant
    employee_id, _ = await _pending(client, face_tenant)
    assert (await _decide(client, admin, employee_id, "reject")).status_code == 200


# --- HR is told ---------------------------------------------------------------------------------


@pytest.mark.parametrize("decision", ["approve", "reject"])
async def test_hr_is_told_once_per_submission_and_the_request_settles_when_decided(
    client: AsyncClient, face_tenant: Tenant, decision: str
) -> None:
    admin, company_id = face_tenant
    employee_id, _ = await _pending(client, face_tenant, "Asha")

    (request,) = await _requests(company_id)
    assert request.title == "Face enrollment waiting for approval"
    assert request.body.startswith("Asha")
    assert request.action_url == f"/app/employees/{employee_id}?tab=attendance"
    assert request.read_at is None

    await view_photos(client, admin, employee_id)
    assert (await _decide(client, admin, employee_id, decision)).status_code == 200
    assert [r.read_at is None for r in await _requests(company_id)] == [False]


async def test_hr_is_told_again_when_the_employee_submits_again(
    client: AsyncClient, face_tenant: Tenant
) -> None:
    admin, company_id = face_tenant
    employee_id, me = await _pending(client, face_tenant)
    assert (await _decide(client, admin, employee_id, "reject")).status_code == 200
    assert (await _open(client, admin, employee_id)).status_code == 201
    assert (await _submit(client, me)).status_code == 201
    assert [r.read_at is None for r in await _requests(company_id)] == [False, True]


async def test_hr_enrolling_their_own_face_is_not_asked_to_approve_it(
    client: AsyncClient, face_tenant: Tenant
) -> None:
    admin, company_id = face_tenant
    employee_id = await _employee(client, admin, "Hema")
    hr, hr_user_id = await _another_hr(company_id, employee_id)
    await _sql_commit(
        company_id, f"UPDATE employee SET user_id = '{hr_user_id}' WHERE id = '{employee_id}'"
    )
    assert (await _open(client, admin, employee_id)).status_code == 201
    assert (await _submit(client, hr)).status_code == 201

    recipients = [r.recipient_user_id for r in await _requests(company_id)]
    assert len(recipients) == 1 and hr_user_id not in recipients


async def test_a_notification_problem_never_fails_the_submission(
    client: AsyncClient, face_tenant: Tenant, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*args: Any, **kwargs: Any) -> list[UUID]:
        raise RuntimeError("lookup failed")

    monkeypatch.setattr(
        "hrms.modules.attendance.face_service.reviewer_user_ids_for_employee", broken
    )
    _, company_id = face_tenant
    await _pending(client, face_tenant)  # asserts the submission itself is accepted
    assert await _requests(company_id) == []


# --- the list -----------------------------------------------------------------------------------


async def _waiting(client: AsyncClient, headers: dict[str, str]) -> list[dict[str, Any]]:
    response = await client.get(ROSTER, headers=headers, params={"view": "PENDING_APPROVAL"})
    assert response.status_code == 200, response.text
    data: list[dict[str, Any]] = response.json()["data"]
    assert response.json()["pagination"]["total"] == len(data)
    return data


async def test_the_list_shows_the_longest_waiting_first_and_only_people_in_scope(
    client: AsyncClient, face_tenant: Tenant
) -> None:
    admin, company_id = face_tenant
    first, _ = await _pending(client, face_tenant, "Zoya")
    second, _ = await _pending(client, face_tenant, "Asha")
    await _employee(client, admin, "Never")

    waiting = await _waiting(client, admin)
    assert [w["employee_id"] for w in waiting] == [first, second]
    assert {w["enrollment_state"] for w in waiting} == {"PENDING_APPROVAL"}
    assert all(w["submitted_at"].endswith("Z") for w in waiting)

    narrow, _ = await _create_permission_scoped_user(
        company_id=company_id,
        permission_codes=[ATTENDANCE_FACE_ENROLLMENT_MANAGE],
        data_scope="SELF",
        caller_employee_id=UUID(second),
    )
    assert [w["employee_id"] for w in await _waiting(client, narrow)] == [second]

    await view_photos(client, admin, first)
    assert (await _decide(client, admin, first, "approve")).status_code == 200
    assert [w["employee_id"] for w in await _waiting(client, admin)] == [second]


# --- the reminder -------------------------------------------------------------------------------


async def _sql_commit(company_id: UUID, statement: str) -> None:
    from sqlalchemy import text

    async with session_scope(company_id=str(company_id)) as session:
        await session.execute(text(statement))


async def _remind(company_id: UUID) -> int:
    async with session_scope(company_id=str(company_id)) as session:
        return await remind_reviewers(session, get_settings(), company_id)


async def test_hr_is_reminded_once_when_photos_wait_two_days(
    client: AsyncClient, face_tenant: Tenant
) -> None:
    admin, company_id = face_tenant
    employee_id, _ = await _pending(client, face_tenant)
    assert await _remind(company_id) == 0

    await _sql_commit(
        company_id,
        "UPDATE employee_face_profile SET enrolled_at = now() - interval '49 hours'"
        f" WHERE employee_id = '{employee_id}'",
    )
    assert await _remind(company_id) == 1
    await _remind(company_id)  # the next day, or a repeated firing
    assert [r.title for r in await _requests(company_id)] == [
        "Face enrollment waiting for approval",
        "Face enrollment still waiting for approval",
    ]

    assert (await _decide(client, admin, employee_id, "reject")).status_code == 200
    assert await _remind(company_id) == 0


async def test_the_daily_job_reminds_hr_but_not_about_people_who_have_left(
    client: AsyncClient, face_tenant: Tenant
) -> None:
    admin, company_id = face_tenant
    stays, _ = await _pending(client, face_tenant, "Asha")
    left, _ = await _pending(client, face_tenant, "Zoya")
    await _sql_commit(
        company_id, "UPDATE employee_face_profile SET enrolled_at = now() - interval '49 hours'"
    )
    await _sql_commit(company_id, f"UPDATE employee SET is_active = false WHERE id = '{left}'")

    await _send_face_enrollment_reminders(company_id)

    reminders = [r for r in await _requests(company_id) if "still waiting" in r.title]
    assert [r.action_url for r in reminders] == [f"/app/employees/{stays}?tab=attendance"]
    assert [w["employee_id"] for w in await _waiting(client, admin)] == [stays]
