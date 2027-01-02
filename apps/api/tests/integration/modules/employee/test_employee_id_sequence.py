"""How new employees are numbered: the company's setting, and an ID chosen while adding someone."""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import func, select

from hrms.core.audit.models import AuditLog
from hrms.core.db.session import get_session_factory
from hrms.modules.employee.models import NumberSeries

from ..organisation.test_registration_flow import _cleanup
from .test_employee import _cleanup_employees, _create_employee, _register_tenant
from .test_employee_data_scope import _create_scoped_actor

pytestmark = pytest.mark.asyncio

URL = "/v1/employees/id-sequence"


@dataclass
class Company:
    client: AsyncClient
    headers: dict[str, str]
    id: UUID

    async def add(self, **body: Any) -> Response:
        return await self.client.post(
            "/v1/employees", headers=self.headers, json={"first_name": "Asha", **body}
        )

    async def next_code(self) -> str:
        """The ID the next person really gets, not what a preview says."""
        return str((await _create_employee(self.client, self.headers))["employee_code"])

    async def set_sequence(self, prefix: str, next_number: str) -> Response:
        return await self.client.put(
            URL, headers=self.headers, json={"prefix": prefix, "next_number": next_number}
        )

    async def get(self, path: str = "", **params: str) -> dict[str, Any]:
        response = await self.client.get(f"{URL}{path}", headers=self.headers, params=params)
        assert response.status_code == 200, response.text
        return dict(response.json()["data"])


@pytest.fixture
async def company(client: AsyncClient, seeded_plan_catalogue: None) -> AsyncIterator[Company]:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        yield Company(client, headers, company_id)
    finally:
        await _cleanup_employees(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


async def _sequence_audits(company_id: UUID) -> list[AuditLog]:
    async with get_session_factory()() as session:
        stmt = select(AuditLog).where(
            AuditLog.company_id == company_id, AuditLog.action == "EMPLOYEE_ID_SEQUENCE_CHANGED"
        )
        return list((await session.execute(stmt)).scalars().all())


async def test_default_numbering_and_looking_at_it_uses_nothing_up(company: Company) -> None:
    for _ in range(2):
        assert await company.get() == {
            "prefix": "EMP-",
            "next_number": "0001",
            "next_codes": ["EMP-0001", "EMP-0002", "EMP-0003"],
        }
        await company.get("/preview", prefix="SS-", next_number="0101")
        await company.get("/check", employee_code="SS-0101")
    async with get_session_factory()() as session:
        stmt = select(func.count()).where(NumberSeries.company_id == company.id)
        assert (await session.execute(stmt)).scalar_one() == 0
    assert await company.next_code() == "EMP-0001"


async def test_setting_the_format_numbers_new_employees_only(company: Company) -> None:
    existing = await _create_employee(company.client, company.headers)
    preview = await company.get("/preview", prefix="SS-", next_number="0101")
    saved = await company.set_sequence("SS-", "0101")
    assert saved.status_code == 200, saved.text
    assert saved.json()["data"] == preview
    assert preview["next_codes"] == ["SS-0101", "SS-0102", "SS-0103"]

    assert await company.next_code() == "SS-0101"
    assert await company.next_code() == "SS-0102"
    unchanged = await company.client.get(f"/v1/employees/{existing['id']}", headers=company.headers)
    assert unchanged.json()["data"]["employee_code"] == "EMP-0001"

    (audit,) = await _sequence_audits(company.id)
    assert audit.before_json == {"next_employee_id": "EMP-0002"}
    assert audit.after_json == {"next_employee_id": "SS-0101"}


async def test_numbers_without_a_prefix(company: Company) -> None:
    assert (await company.set_sequence("", "1001")).status_code == 200
    assert [await company.next_code(), await company.next_code()] == ["1001", "1002"]


@pytest.mark.parametrize(
    ("prefix", "next_number"),
    [
        ("ABCDEFGHIJK", "1"),
        ("-SS", "1"),
        ("a@b", "1"),
        ("SS-", ""),
        ("SS-", "12a"),
        ("SS-", "-1"),
        ("SS-", "1234567890"),
    ],
)
async def test_invalid_formats_are_refused(company: Company, prefix: str, next_number: str) -> None:
    assert (await company.set_sequence(prefix, next_number)).status_code == 422
    assert await company.next_code() == "EMP-0001"


async def test_chosen_id_for_one_employee_leaves_the_sequence_alone(company: Company) -> None:
    assert await company.next_code() == "EMP-0001"
    check = await company.get("/check", employee_code="CEO-01")
    assert check == {
        "employee_code": "CEO-01",
        "in_use": False,
        "next_code": "EMP-0002",
        "next_code_if_continued": "CEO-02",
    }
    added = await company.add(employee_code=" CEO-01 ")
    assert added.status_code == 201, added.text
    assert added.json()["data"]["employee_code"] == "CEO-01"
    assert await company.next_code() == "EMP-0002"
    assert await _sequence_audits(company.id) == []


async def test_continuing_from_a_chosen_id(company: Company) -> None:
    added = await company.add(employee_code="SS-0450", continue_from_employee_code=True)
    assert added.status_code == 201, added.text
    assert added.json()["data"]["employee_code"] == "SS-0450"
    assert await company.next_code() == "SS-0451"
    (audit,) = await _sequence_audits(company.id)
    assert audit.after_json == {"next_employee_id": "SS-0451"}


async def test_an_id_with_no_number_can_be_used_once_but_not_continued(company: Company) -> None:
    assert (await company.get("/check", employee_code="RAVI"))["next_code_if_continued"] is None
    refused = await company.add(employee_code="RAVI", continue_from_employee_code=True)
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "EMPLOYEE_CODE_NOT_SEQUENTIAL"
    assert (await company.add(employee_code="RAVI")).status_code == 201
    assert await company.next_code() == "EMP-0001"


async def test_continuing_needs_an_id(company: Company) -> None:
    assert (await company.add(continue_from_employee_code=True)).status_code == 422


async def test_an_id_in_use_is_refused_and_moves_nothing(company: Company) -> None:
    assert (await company.add(employee_code="SS-0450")).status_code == 201
    assert (await company.get("/check", employee_code="ss-0450"))["in_use"] is True
    for continuing in (False, True):
        refused = await company.add(employee_code="ss-0450", continue_from_employee_code=continuing)
        assert refused.status_code == 409
        assert refused.json()["error"]["code"] == "DUPLICATE_EMPLOYEE_CODE"
    assert await company.next_code() == "EMP-0001"


async def test_previews_skip_ids_in_use_exactly_as_numbering_does(company: Company) -> None:
    for code in ("ss-0101", "SS-0103"):
        assert (await company.add(employee_code=code)).status_code == 201
    saved = await company.set_sequence("SS-", "0101")
    expected = ["SS-0102", "SS-0104", "SS-0105"]
    assert saved.json()["data"]["next_number"] == "0102"
    assert saved.json()["data"]["next_codes"] == expected
    assert [await company.next_code() for _ in expected] == expected


async def test_choosing_the_very_next_id_previews_the_one_after(company: Company) -> None:
    check = await company.get("/check", employee_code="emp-0001")
    assert check["next_code"] == "EMP-0002"
    assert check["next_code_if_continued"] == "emp-0002"


async def test_people_added_at_the_same_moment_get_different_ids(company: Company) -> None:
    responses = await asyncio.gather(
        *(company.add() for _ in range(4)),
        company.add(employee_code="EMP-0002"),
        company.add(employee_code="EMP-0050", continue_from_employee_code=True),
    )
    codes = [r.json()["data"]["employee_code"] for r in responses if r.status_code == 201]
    # Only the typed EMP-0002 can lose, to someone who was given it automatically.
    assert {r.status_code for r in responses[:4]} == {201}
    assert responses[4].status_code in (201, 409)
    assert responses[5].status_code == 201
    assert len(codes) == len(set(codes))


async def test_who_may_see_and_change_the_numbering(company: Company) -> None:
    async def actor(*codes: str) -> dict[str, str]:
        headers, _user = await _create_scoped_actor(
            company_id=company.id,
            role_grants=[[(code, "COMPANY") for code in codes]],
            employee_id=None,
        )
        return headers

    body = {"prefix": "SS-", "next_number": "1"}
    adder = await actor("EMPLOYEE.CREATE", "EMPLOYEE.VIEW")
    viewer = await actor("EMPLOYEE.VIEW", "EMPLOYEE.VIEW_ALL")
    assert (await company.client.get(URL, headers=adder)).status_code == 200
    assert (await company.client.put(URL, headers=adder, json=body)).status_code == 403
    for path in ("", "/check?employee_code=A1", "/preview?next_number=1"):
        assert (await company.client.get(f"{URL}{path}", headers=viewer)).status_code == 403
    assert (await company.client.put(URL, headers=viewer, json=body)).status_code == 403
