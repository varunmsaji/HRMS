"""An employee's extra workplaces: start/end dates, bulk assignment, the employee's own list and
the list of people with nowhere to punch. Company dates are the company's own (Asia/Kolkata)."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from tests.integration.modules.attendance.test_attendance_day import (
    _cleanup_attendance_day,
    _register_tenant,
)
from tests.integration.modules.attendance.test_attendance_security import (
    _create_permission_scoped_user,
)
from tests.integration.modules.attendance.test_geofence import (
    KOCHI,
    RADIUS,
    _punch,
    _self,
    _sql,
    _wire,
    fix,
    north,
    tenant,
)
from tests.integration.modules.organisation.test_registration_flow import _cleanup

from hrms.core.db.session import get_session_factory, set_rls_company_id
from hrms.modules.attendance.geofence_service import GeofenceService
from hrms.modules.attendance.permissions import (
    ATTENDANCE_POLICY_MANAGE,
    ATTENDANCE_WORKPLACE_ASSIGN,
)
from hrms.shared.business_time import business_today

__all__ = ["tenant"]
pytestmark = pytest.mark.asyncio

AUTH = "/v1/attendance/workplace-authorizations"
TENANT = tuple[dict[str, str], UUID]


def today() -> date:
    return business_today("Asia/Kolkata")


def day(offset: int) -> str:
    return (today() + timedelta(days=offset)).isoformat()


async def _site(
    client: AsyncClient, admin: dict[str, str], wired: dict[str, Any], name: str, metres: float
) -> str:
    at = north(metres)
    created = await client.post(
        "/v1/branches",
        headers=admin,
        json={
            "legal_entity_id": wired["legal_entity_id"],
            "name": name,
            "timezone": "UTC",
            "latitude": at[0],
            "longitude": at[1],
            "geofence_radius_m": RADIUS,
        },
    )
    assert created.status_code == 201, created.text
    return str(created.json()["data"]["id"])


async def _grant(client: AsyncClient, admin: dict[str, str], **body: Any) -> Any:
    return await client.post(AUTH, headers=admin, json=body)


async def _bulk(client: AsyncClient, admin: dict[str, str], **body: Any) -> dict[str, int]:
    response = await client.post(f"{AUTH}/bulk", headers=admin, json=body)
    assert response.status_code == 200, response.text
    data: dict[str, int] = response.json()["data"]
    return data


async def _applicable(company_id: UUID, employee_id: str, at: datetime, direction: str) -> set[str]:
    async with get_session_factory()() as session:
        await set_rls_company_id(session, str(company_id))
        places = await GeofenceService(session).resolve_workplaces(
            company_id, UUID(employee_id), at, direction=direction
        )
        return {p.name for p in places}


async def test_dates_decide_whether_a_punch_is_accepted(
    client: AsyncClient, tenant: TENANT
) -> None:
    admin, company_id = tenant
    wired = await _wire(client, admin, mode="REQUIRED")
    site = await _site(client, admin, wired, "Site B", 5000)
    me = await _self(company_id, wired["employee_id"])
    created = await _grant(
        client, admin, employee_id=wired["employee_id"], branch_id=site, effective_from=day(1)
    )
    assert created.status_code == 201, created.text
    row = created.json()["data"]
    assert (row["status"], row["effective_from"], row["effective_to"]) == ("UPCOMING", day(1), None)
    assert (await _punch(client, me, location=fix(north(5000)))).status_code == 422

    async def patch(**body: Any) -> Any:
        return await client.patch(f"{AUTH}/{row['id']}", headers=admin, json=body)

    # A field left out keeps its value; null clears it.
    started = await patch(effective_from=day(0), effective_to=day(0))
    assert started.json()["data"]["status"] == "ACTIVE"
    ok = await _punch(client, me, location=fix(north(5000)))
    assert ok.status_code == 201, ok.text
    assert ok.json()["data"]["workplace_name"] == "Site B"

    cleared = (await patch(effective_from=None)).json()["data"]
    assert (cleared["effective_from"], cleared["effective_to"]) == (None, day(0))
    ended = (await patch(effective_to=day(-2))).json()["data"]
    assert ended["status"] == "EXPIRED"
    assert (await _punch(client, me, "OUT", location=fix(north(5000)))).status_code == 422
    # The assigned branch is unaffected.
    assert (await _punch(client, me, "OUT", location=fix(KOCHI))).status_code == 201

    backwards = await patch(effective_from=day(3))
    assert backwards.status_code == 422
    listed = (await client.get(AUTH, headers=admin)).json()["data"]
    assert [r["status"] for r in listed] == ["EXPIRED"]
    audited = await _sql(
        company_id,
        "SELECT count(*) FROM audit_log WHERE company_id = :cid "
        "AND action = 'WORKPLACE_AUTHORIZATION_UPDATED'",
    )
    assert audited[0][0] == 3


async def test_invalid_dates_are_refused(client: AsyncClient, tenant: TENANT) -> None:
    admin, _ = tenant
    wired = await _wire(client, admin, mode="REQUIRED")
    site = await _site(client, admin, wired, "Site B", 5000)
    ids = {"employee_id": wired["employee_id"], "branch_id": site}
    reversed_ = await _grant(client, admin, **ids, effective_from=day(3), effective_to=day(1))
    assert reversed_.status_code == 422
    assert (await _grant(client, admin, **ids, effective_to=day(-1))).status_code == 422
    assert (await client.get(AUTH, headers=admin)).json()["data"] == []
    missing = await client.patch(f"{AUTH}/{uuid4()}", headers=admin, json={"effective_to": day(1)})
    assert missing.status_code == 404


async def test_days_turn_at_company_midnight_and_a_night_shift_can_sign_out(
    client: AsyncClient, tenant: TENANT
) -> None:
    admin, company_id = tenant
    wired = await _wire(client, admin, mode="REQUIRED")
    site = await _site(client, admin, wired, "Site B", 5000)
    granted = await _grant(
        client,
        admin,
        employee_id=wired["employee_id"],
        branch_id=site,
        effective_from="2099-03-10",
        effective_to="2099-03-11",
    )
    assert granted.status_code == 201, granted.text

    async def allowed(at: datetime, direction: str) -> bool:
        return "Site B" in await _applicable(company_id, wired["employee_id"], at, direction)

    # Kolkata midnight is 18:30 UTC: the UTC date is still the 9th when access starts.
    assert not await allowed(datetime(2099, 3, 9, 18, 29, tzinfo=UTC), "IN")
    assert await allowed(datetime(2099, 3, 9, 18, 31, tzinfo=UTC), "IN")
    assert await allowed(datetime(2099, 3, 11, 18, 29, tzinfo=UTC), "IN")
    # After the last day: no new sign-in, but the shift that began there can end there.
    assert not await allowed(datetime(2099, 3, 11, 18, 31, tzinfo=UTC), "IN")
    assert await allowed(datetime(2099, 3, 12, 0, 30, tzinfo=UTC), "OUT")
    assert not await allowed(datetime(2099, 3, 12, 18, 31, tzinfo=UTC), "OUT")


async def test_bulk_creates_renews_and_never_shortens(client: AsyncClient, tenant: TENANT) -> None:
    admin, company_id = tenant
    wired = await _wire(client, admin, mode="REQUIRED")
    other = (await client.post("/v1/employees", headers=admin, json={"first_name": "Bala"})).json()[
        "data"
    ]["id"]
    b = await _site(client, admin, wired, "Site B", 5000)
    c = await _site(client, admin, wired, "Site C", 9000)
    me = wired["employee_id"]
    # Open-ended at B, expired at C.
    assert (await _grant(client, admin, employee_id=me, branch_id=b)).status_code == 201
    at_c = (await _grant(client, admin, employee_id=me, branch_id=c)).json()["data"]["id"]
    await client.patch(f"{AUTH}/{at_c}", headers=admin, json={"effective_to": day(-1)})

    body = {
        "employee_ids": [me, other, other],
        "branch_ids": [b, c],
        "effective_from": day(0),
        "effective_to": day(5),
    }
    assert await _bulk(client, admin, **body) == {"created": 2, "renewed": 1, "unchanged": 1}
    assert await _bulk(client, admin, **body) == {"created": 0, "renewed": 0, "unchanged": 4}
    rows = (await client.get(AUTH, headers=admin, params={"employee_id": me})).json()["data"]
    ends = {r["branch_id"]: r["effective_to"] for r in rows}
    assert ends == {b: None, c: day(5)}
    audited = await _sql(
        company_id,
        "SELECT entity_id FROM audit_log WHERE company_id = :cid "
        "AND action = 'WORKPLACE_AUTHORIZATION_BULK_ADDED'",
    )
    assert {str(r[0]) for r in audited} == {me, other} and len(audited) == 2


async def test_bulk_is_all_or_nothing_and_stays_in_the_company(
    client: AsyncClient, tenant: TENANT
) -> None:
    admin, _ = tenant
    wired = await _wire(client, admin, mode="REQUIRED")
    site = await _site(client, admin, wired, "Site B", 5000)
    headers_b, company_b, user_b = await _register_tenant(client)
    try:
        wired_b = await _wire(client, headers_b, mode=None, name="Bala")
        for employees, branches in (
            ([wired["employee_id"], wired_b["employee_id"]], [site]),
            ([wired["employee_id"]], [site, wired_b["branch_id"]]),
        ):
            refused = await client.post(
                f"{AUTH}/bulk",
                headers=admin,
                json={"employee_ids": employees, "branch_ids": branches},
            )
            assert refused.status_code == 404
        assert (await client.get(AUTH, headers=admin)).json()["data"] == []
        mine = (
            await _grant(client, admin, employee_id=wired["employee_id"], branch_id=site)
        ).json()["data"]["id"]
        url = f"{AUTH}/{mine}"
        foreign = await client.patch(url, headers=headers_b, json={"effective_to": day(1)})
        assert foreign.status_code == 404
        read = await client.get(
            f"/v1/attendance/employees/{wired['employee_id']}/workplaces", headers=headers_b
        )
        assert read.status_code == 404
    finally:
        await _cleanup_attendance_day(company_id=company_b)
        await _cleanup(company_id=company_b, user_id=user_b)


async def test_workplaces_of_an_employee(client: AsyncClient, tenant: TENANT) -> None:
    admin, company_id = tenant
    wired = await _wire(client, admin, mode="OPTIONAL")
    b = await _site(client, admin, wired, "Site B", 5000)
    c = await _site(client, admin, wired, "Site C", 9000)
    me = await _self(company_id, wired["employee_id"])
    eid = wired["employee_id"]
    await _grant(client, admin, employee_id=eid, branch_id=b, effective_from=day(2))
    gone = (await _grant(client, admin, employee_id=eid, branch_id=c)).json()["data"]["id"]
    await client.patch(f"{AUTH}/{gone}", headers=admin, json={"effective_to": day(-1)})

    mine = await client.get("/v1/attendance/workplaces/me", headers=me)
    assert mine.status_code == 200, mine.text
    data = mine.json()["data"]
    assert data["mode"] == "OPTIONAL"
    assert [(w["name"], w["status"], w["is_assigned_branch"]) for w in data["workplaces"]] == [
        ("HQ", "ACTIVE", True),
        ("Site B", "UPCOMING", False),
    ]
    assert "latitude" not in mine.text
    managed = await client.get(f"/v1/attendance/employees/{eid}/workplaces", headers=admin)
    assert [w["status"] for w in managed.json()["data"]["workplaces"]] == [
        "ACTIVE",
        "UPCOMING",
        "EXPIRED",
    ]
    for method, url in (
        ("GET", f"/v1/attendance/employees/{eid}/workplaces"),
        ("GET", "/v1/attendance/employees-without-workplace"),
        ("PATCH", f"{AUTH}/{gone}"),
        ("POST", f"{AUTH}/bulk"),
    ):
        assert (await client.request(method, url, headers=me, json={})).status_code == 403, url


async def test_people_with_nowhere_to_punch(client: AsyncClient, tenant: TENANT) -> None:
    admin, company_id = tenant
    # Asha's own branch has no coordinates.
    wired = await _wire(client, admin, mode="REQUIRED", branch_geo={})
    site = await _site(client, admin, wired, "Site B", 5000)
    bala = (await client.post("/v1/employees", headers=admin, json={"first_name": "Bala"})).json()[
        "data"
    ]["id"]
    url = "/v1/attendance/employees-without-workplace"

    async def missing() -> dict[str, str]:
        response = await client.get(url, headers=admin)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["pagination"]["total"] == len(body["data"])
        assert {r["mode"] for r in body["data"]} <= {"REQUIRED"}
        return {r["name"]: r["reason"] for r in body["data"]}

    # Bala has not joined yet, so is not expected to punch.
    assert await missing() == {"Asha": "WORKPLACE_NOT_USABLE"}
    await _sql(
        company_id,
        "UPDATE employee SET status = 'ACTIVE' WHERE company_id = :cid AND id = :eid",
        eid=bala,
    )
    assert await missing() == {"Asha": "WORKPLACE_NOT_USABLE", "Bala": "NO_WORKPLACE"}
    await _bulk(
        client,
        admin,
        employee_ids=[bala, wired["employee_id"]],
        branch_ids=[site],
        effective_from=day(1),
    )
    # Starting tomorrow does not help today.
    assert set(await missing()) == {"Asha", "Bala"}
    for row in (await client.get(AUTH, headers=admin)).json()["data"]:
        await client.patch(f"{AUTH}/{row['id']}", headers=admin, json={"effective_from": None})
    assert await missing() == {}


async def test_only_unexpired_access_blocks_switching_a_branch_off(
    client: AsyncClient, tenant: TENANT
) -> None:
    admin, _ = tenant
    wired = await _wire(client, admin, mode="REQUIRED")
    site = await _site(client, admin, wired, "Site B", 5000)
    row = (
        await _grant(
            client, admin, employee_id=wired["employee_id"], branch_id=site, effective_from=day(3)
        )
    ).json()["data"]

    async def used() -> int:
        places = (await client.get("/v1/attendance/geofences", headers=admin)).json()["data"]
        return next(p["authorized_employee_count"] for p in places if p["branch_id"] == site)

    async def switch_off() -> Any:
        version = (await client.get(f"/v1/branches/{site}", headers=admin)).json()["data"][
            "version"
        ]
        return await client.patch(
            f"/v1/branches/{site}",
            headers={**admin, "If-Match": str(version)},
            json={"is_active": False},
        )

    assert await used() == 0
    blocked = await switch_off()
    assert blocked.status_code == 409, blocked.text
    assert blocked.json()["error"]["code"] == "BRANCH_HAS_WORKPLACE_AUTHORIZATIONS"
    url = f"{AUTH}/{row['id']}"
    ended = await client.patch(
        url, headers=admin, json={"effective_from": None, "effective_to": day(-1)}
    )
    assert ended.status_code == 200, ended.text
    assert (await switch_off()).status_code == 200
    # Expired access at a closed branch cannot be brought back.
    revived = await client.patch(url, headers=admin, json={"effective_to": None})
    assert revived.status_code == 422


async def test_hr_admin_assigns_workplaces_only_for_their_own_branch(
    client: AsyncClient, tenant: TENANT
) -> None:
    """HR holds `WORKPLACE_ASSIGN`, not `POLICY_MANAGE`, and covers only the assigned branches. An
    employee elsewhere looks exactly like one that does not exist, on every endpoint."""
    admin, company_id = tenant
    wired = await _wire(client, admin, mode="REQUIRED")
    mine = wired["employee_id"]
    site = await _site(client, admin, wired, "Site B", 5000)
    created = await client.post("/v1/employees", headers=admin, json={"first_name": "Bala"})
    other = created.json()["data"]["id"]
    await _sql(
        company_id, "UPDATE employee SET status='ACTIVE' WHERE company_id=:cid AND id=:e", e=other
    )
    foreign = await _grant(client, admin, employee_id=other, branch_id=site)
    foreign_id = foreign.json()["data"]["id"]

    # The real HR_ADMIN role, covering only the first employee's branch.
    hr, hr_user = await _create_permission_scoped_user(
        company_id=company_id, permission_codes=[ATTENDANCE_WORKPLACE_ASSIGN]
    )
    await _sql(
        company_id,
        "UPDATE user_role SET role_id = (SELECT id FROM role WHERE company_id = :cid "
        "AND code = 'HR_ADMIN') WHERE user_company_id = "
        "(SELECT id FROM user_company WHERE user_id = :u AND company_id = :cid)",
        u=str(hr_user),
    )
    await _sql(
        company_id,
        "INSERT INTO user_branch_access (company_id, user_id, branch_id) VALUES (:cid, :u, :b)",
        u=str(hr_user),
        b=wired["branch_id"],
    )
    assert (await client.get("/v1/attendance-policies", headers=hr)).status_code == 403

    # Their own employee: full control, at any approved site of the company.
    assert await _bulk(client, hr, employee_ids=[mine], branch_ids=[site]) == {
        "created": 1,
        "renewed": 0,
        "unchanged": 0,
    }
    rows = (await client.get(AUTH, headers=hr)).json()
    assert [r["employee_id"] for r in rows["data"]] == [mine]
    assert rows["pagination"]["total"] == 1
    own_id = rows["data"][0]["id"]
    assert (
        await client.patch(f"{AUTH}/{own_id}", headers=hr, json={"effective_to": day(5)})
    ).status_code == 200
    assert (
        await client.get(f"/v1/attendance/employees/{mine}/workplaces", headers=hr)
    ).status_code == 200

    # Someone outside the branch: refused everywhere, and a mixed batch changes nothing.
    refused = [
        await client.get(f"/v1/attendance/employees/{other}/workplaces", headers=hr),
        await _grant(client, hr, employee_id=other, branch_id=wired["branch_id"]),
        await client.post(
            f"{AUTH}/bulk",
            headers=hr,
            json={"employee_ids": [mine, other], "branch_ids": [wired["branch_id"]]},
        ),
        await client.patch(f"{AUTH}/{foreign_id}", headers=hr, json={"effective_to": day(1)}),
        await client.delete(f"{AUTH}/{foreign_id}", headers=hr),
    ]
    assert [r.status_code for r in refused] == [404] * 5
    listed = await client.get(AUTH, headers=hr, params={"employee_id": other})
    assert listed.json()["data"] == []
    everyone = (await client.get(AUTH, headers=admin)).json()["data"]
    assert {(r["employee_id"], r["branch_id"], r["effective_to"]) for r in everyone} == {
        (mine, site, day(5)),
        (other, site, None),
    }

    # Counts and the missing list leave out people HR does not cover.
    def counts(response: Any) -> int:
        (row,) = [g for g in response.json()["data"] if g["branch_id"] == site]
        return int(row["authorized_employee_count"])

    assert counts(await client.get("/v1/attendance/geofences", headers=hr)) == 1
    assert counts(await client.get("/v1/attendance/geofences", headers=admin)) == 2
    assert (await client.delete(f"{AUTH}/{foreign_id}", headers=admin)).status_code == 204
    missing = "/v1/attendance/employees-without-workplace"
    assert other in {
        r["employee_id"] for r in (await client.get(missing, headers=admin)).json()["data"]
    }
    assert (await client.get(missing, headers=hr)).json()["data"] == []
    await _sql(company_id, "DELETE FROM user_branch_access WHERE company_id = :cid")


async def test_policy_manage_alone_no_longer_assigns_workplaces(
    client: AsyncClient, tenant: TENANT
) -> None:
    _, company_id = tenant
    policy_only, _ = await _create_permission_scoped_user(
        company_id=company_id, permission_codes=[ATTENDANCE_POLICY_MANAGE]
    )
    assert (await client.get(AUTH, headers=policy_only)).status_code == 403
