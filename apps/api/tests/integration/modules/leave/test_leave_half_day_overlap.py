"""The same half of a day can be booked only once. Two bookings of one half add up to a whole day,
so the per-date total alone let the second one through and charged a full day."""

from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from tests.integration.modules.leave.test_leave_application import (
    _cleanup,
    _get_balance,
    _give_balance,
    _register_tenant,
    _setup_full,
    _setup_leave_policy,
    _submit,
    _teardown,
)

from hrms.core.db.session import get_session_factory, set_rls_company_id

pytestmark = pytest.mark.asyncio


def _assert_overlap(response: Any) -> None:
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "LEAVE_APPLICATION_OVERLAP"


async def test_the_same_half_is_refused_and_the_other_half_is_not(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        ctx = await _setup_full(client, headers)
        ids = {"employee_id": ctx["employee"]["id"], "leave_type_id": ctx["leave_type"]["id"]}
        first = await _submit(client, headers, **ids, half_day="FIRST_HALF")
        assert first.status_code == 201, first.text

        _assert_overlap(await _submit(client, headers, **ids, half_day="FIRST_HALF"))
        assert await _get_balance(client, headers, ids["employee_id"]) == "19.50"

        second = await _submit(client, headers, **ids, half_day="SECOND_HALF")
        assert second.status_code == 201, second.text
        assert await _get_balance(client, headers, ids["employee_id"]) == "19.00"

        # A cancelled half can be booked again.
        cancelled = await client.post(
            f"/v1/leave-applications/{first.json()['data']['id']}/cancel",
            headers={**headers, "If-Match": str(first.json()["data"]["version"])},
            json={"reason": "Plans changed"},
        )
        assert cancelled.status_code == 200, cancelled.text
        again = await _submit(client, headers, **ids, half_day="FIRST_HALF")
        assert again.status_code == 201, again.text
    finally:
        await _teardown(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_the_same_half_is_refused_across_leave_types(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        ctx = await _setup_full(client, headers)
        employee_id = ctx["employee"]["id"]
        other = (
            await client.post(
                "/v1/leave-types", headers=headers, json={"name": "Sick Leave", "code": "SLX"}
            )
        ).json()["data"]
        await _setup_leave_policy(client, headers, leave_type_id=other["id"])
        await _give_balance(client, headers, employee_id=employee_id, leave_type_id=other["id"])

        first = await _submit(
            client,
            headers,
            employee_id=employee_id,
            leave_type_id=ctx["leave_type"]["id"],
            half_day="FIRST_HALF",
        )
        assert first.status_code == 201, first.text
        same = {"employee_id": employee_id, "leave_type_id": other["id"]}
        _assert_overlap(await _submit(client, headers, **same, half_day="FIRST_HALF"))
        allowed = await _submit(client, headers, **same, half_day="SECOND_HALF")
        assert allowed.status_code == 201, allowed.text
    finally:
        await _teardown(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def _make_first_half(company_id: UUID, application_id: str) -> None:
    async with get_session_factory()() as session:
        await set_rls_company_id(session, str(company_id))
        await session.execute(
            text(
                "UPDATE leave_application_day SET half = 'FIRST_HALF' "
                "WHERE leave_application_id = CAST(:a AS uuid)"
            ),
            {"a": application_id},
        )
        await session.commit()


async def test_duplicate_halves_already_waiting_cannot_both_be_approved(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    """Requests submitted before the check existed: the second approval is refused in full."""
    headers, company_id, user_id = await _register_tenant(client)
    try:
        ctx = await _setup_full(client, headers, approval_chain="HR")
        ids = {"employee_id": ctx["employee"]["id"], "leave_type_id": ctx["leave_type"]["id"]}
        waiting = []
        for half in ("FIRST_HALF", "SECOND_HALF"):
            response = await _submit(client, headers, **ids, half_day=half)
            assert response.status_code == 201, response.text
            waiting.append(response.json()["data"])
        await _make_first_half(company_id, waiting[1]["id"])

        results = [
            await client.post(
                f"/v1/leave-applications/{a['id']}/approve",
                headers={**headers, "If-Match": str(a["version"])},
                json={},
            )
            for a in waiting
        ]
        assert results[0].status_code == 200, results[0].text
        assert results[1].status_code == 409, results[1].text
        assert results[1].json()["error"]["code"] == "LEAVE_PROJECTION_OVERLAP"
        assert await _get_balance(client, headers, ids["employee_id"]) == "19.50"
    finally:
        await _teardown(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)
