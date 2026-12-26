"""An admin changing an employee's ID through `PATCH /v1/employees/{id}`."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select

from hrms.core.audit.models import AuditLog
from hrms.core.db.session import get_session_factory

from ..account_invite.test_account_invite import _teardown
from ..account_invite.test_employee_id_login import _employee_with_login, _login_code
from ..organisation.test_registration_flow import VALID_PASSWORD, _cleanup
from .test_employee import _cleanup_employees, _create_employee, _register_tenant

pytestmark = pytest.mark.asyncio


async def _change_code(
    client: AsyncClient, headers: dict[str, str], employee: dict[str, Any], code: str | None
) -> Response:
    return await client.patch(
        f"/v1/employees/{employee['id']}",
        headers={**headers, "If-Match": str(employee["version"])},
        json={"employee_code": code},
    )


async def test_change_is_saved_and_audited(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        employee = await _create_employee(client, headers)
        response = await _change_code(client, headers, employee, "  SS/104 ")
        assert response.status_code == 200, response.text
        assert response.json()["data"]["employee_code"] == "SS/104"

        async with get_session_factory()() as session:
            audit = (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.entity_id == UUID(employee["id"]),
                        AuditLog.action == "EMPLOYEE_UPDATED",
                    )
                )
            ).scalar_one()
        assert audit.before_json is not None and audit.after_json is not None
        assert audit.before_json["employee_code"] == employee["employee_code"]
        assert audit.after_json["employee_code"] == "SS/104"
    finally:
        await _cleanup_employees(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_code_in_use_is_rejected_whatever_its_case(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        first = await _create_employee(client, headers)
        second = await _create_employee(client, headers, first_name="Ravi")
        for code in (first["employee_code"], first["employee_code"].lower()):
            response = await _change_code(client, headers, second, code)
            assert response.status_code == 409, response.text
            assert response.json()["error"]["code"] == "DUPLICATE_EMPLOYEE_CODE"

        # Only the case of their own code: not a clash with themselves.
        own = await _change_code(client, headers, second, second["employee_code"].lower())
        assert own.status_code == 200, own.text
    finally:
        await _cleanup_employees(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_same_code_in_another_company_is_allowed(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers_a, company_a, user_a = await _register_tenant(client)
    headers_b, company_b, user_b = await _register_tenant(client)
    try:
        for headers in (headers_a, headers_b):
            employee = await _create_employee(client, headers)
            response = await _change_code(client, headers, employee, "SHARED-1")
            assert response.status_code == 200, response.text
    finally:
        for company_id, user_id in ((company_a, user_a), (company_b, user_b)):
            await _cleanup_employees(company_id=company_id)
            await _cleanup(company_id=company_id, user_id=user_id)


async def test_invalid_codes_are_rejected(client: AsyncClient, seeded_plan_catalogue: None) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        employee = await _create_employee(client, headers)
        # `a@b` would be read as an email address on the sign-in screens.
        for code in (None, "", "   ", "X" * 31, "a@b", "-1"):
            response = await _change_code(client, headers, employee, code)
            assert response.status_code == 422, (code, response.text)
    finally:
        await _cleanup_employees(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_new_employees_skip_codes_already_taken(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        first = await _create_employee(client, headers)
        assert first["employee_code"] == "EMP-0001"
        changed = await _change_code(client, headers, first, "emp-0002")
        assert changed.status_code == 200, changed.text

        second = await _create_employee(client, headers, first_name="Ravi")
        third = await _create_employee(client, headers, first_name="Meera")
        assert second["employee_code"] == "EMP-0003"
        assert third["employee_code"] == "EMP-0004"
    finally:
        await _cleanup_employees(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def test_sign_in_uses_the_new_id(client: AsyncClient, seeded_plan_catalogue: None) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    email = f"newid-{uuid4().hex[:8]}@example.com"
    try:
        created = await _employee_with_login(client, headers, email)
        current = await client.get(f"/v1/employees/{created['id']}", headers=headers)
        employee = current.json()["data"]
        changed = await _change_code(client, headers, employee, "SS-104")
        assert changed.status_code == 200, changed.text

        company_code = await _login_code(client, headers)
        for code, expected in (("SS-104", 200), (employee["employee_code"], 401)):
            response = await client.post(
                "/v1/auth/login",
                json={
                    "company_code": company_code,
                    "employee_code": code,
                    "password": VALID_PASSWORD,
                },
            )
            assert response.status_code == expected, (code, response.text)
    finally:
        await _teardown(company_id=company_id, user_id=user_id, extra_emails=[email])
