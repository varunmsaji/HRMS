"""Integration tests for the Shift (identity) API.

W2 trimmed `Shift` to identity-only (name/code/active) — the nine legacy schedule/
evaluation fields moved to `ShiftVersion` (see test_shift_version.py for that surface).
Covers `/v1/shifts`: create (incl. auto-created initial draft version), list, get, update,
mass-assignment rejection, deactivation/reactivation, audit records, and not-found behavior.
Tenant isolation and permission-matrix coverage live in the sibling
`test_cross_tenant_isolation.py` / `test_permission_matrix.py` files.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text

from hrms.core.audit.models import AuditLog
from hrms.core.db.session import get_session_factory, set_rls_company_id

from .test_registration_flow import _cleanup, _register


async def _register_tenant(
    client: AsyncClient, **overrides: Any
) -> tuple[dict[str, str], UUID, UUID | None]:
    response, company_id, user_id = await _register(client, **overrides)
    assert response.status_code == 201
    assert company_id is not None
    data = response.json()["data"]
    return (
        {
            "Authorization": f"Bearer {data['access_token']}",
            "X-Company-Id": str(company_id),
        },
        company_id,
        user_id,
    )


async def _create_shift(
    client: AsyncClient, headers: dict[str, str], **extra: Any
) -> dict[str, Any]:
    payload = {"name": "General Shift", **extra}
    response = await client.post("/v1/shifts", headers=headers, json=payload)
    assert response.status_code == 201
    return dict(response.json()["data"])


async def _cleanup_shifts(*, company_id: UUID) -> None:
    factory = get_session_factory()
    async with factory() as session:
        # A pooled connection that has ever had `app.company_id` set reverts to `''` (not
        # NULL) once its transaction ends — a Postgres custom-GUC-placeholder quirk, not an
        # RLS bug. Setting it explicitly here avoids `invalid input syntax for type uuid: ""`
        # on this unscoped raw cleanup query.
        await set_rls_company_id(session, str(company_id))
        await session.execute(
            text("DELETE FROM shift_version WHERE company_id = :cid"), {"cid": str(company_id)}
        )
        await session.execute(
            text("DELETE FROM shift WHERE company_id = :cid"), {"cid": str(company_id)}
        )
        await session.commit()


@pytest.mark.asyncio
async def test_list_shifts_empty_state(client: AsyncClient, seeded_plan_catalogue: None) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        response = await client.get("/v1/shifts", headers=headers)
        assert response.status_code == 200
        assert response.json()["data"] == []
    finally:
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_create_shift_auto_assigns_sequential_code(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        codes = []
        for name in ("Morning", "Evening", "Night"):
            response = await client.post("/v1/shifts", headers=headers, json={"name": name})
            assert response.status_code == 201
            codes.append(response.json()["data"]["code"])
        assert codes == ["SHF-001", "SHF-002", "SHF-003"]

        # A client-supplied code is refused; the sequence is never disturbed.
        refused = await client.post(
            "/v1/shifts", headers=headers, json={"name": "Custom", "code": "GEN"}
        )
        assert refused.status_code == 422
        after = await client.post("/v1/shifts", headers=headers, json={"name": "Next"})
        assert after.json()["data"]["code"] == "SHF-004"
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_create_shift_success(client: AsyncClient, seeded_plan_catalogue: None) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        response = await client.post("/v1/shifts", headers=headers, json={"name": "General Shift"})
        assert response.status_code == 201
        data = response.json()["data"]
        assert data["code"] == "SHF-001"
        assert data["is_active"] is True
        assert data["version"] == 1
        assert data["company_id"] == str(company_id)
        # An empty DRAFT ShiftVersion is created in the same transaction — a shift with no
        # schedule at all is meaningless downstream.
        assert data["draft_version_id"] is not None
        assert data["current_version_id"] is None

        listed = await client.get("/v1/shifts", headers=headers)
        assert len(listed.json()["data"]) == 1
        assert listed.json()["data"][0]["draft_version_id"] == data["draft_version_id"]

        factory = get_session_factory()
        async with factory() as session:
            await set_rls_company_id(session, str(company_id))
            audit_rows = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.company_id == company_id,
                            AuditLog.entity_type == "shift",
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(audit_rows) == 1
            assert audit_rows[0].action == "SHIFT_CREATED"

            version_audit_rows = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.company_id == company_id,
                            AuditLog.entity_type == "shift_version",
                            AuditLog.action == "SHIFT_VERSION_CREATED",
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(version_audit_rows) == 1
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_create_shift_rejects_legacy_schedule_fields(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    """`extra="forbid"` on `ShiftCreate` — the nine legacy schedule/evaluation fields the
    pre-W2 API used to accept are now a 422, not just ignored."""
    headers, company_id, user_id = await _register_tenant(client)
    try:
        response = await client.post(
            "/v1/shifts",
            headers=headers,
            json={"name": "Bad Shift", "start_time": "09:00", "end_time": "18:00"},
        )
        assert response.status_code == 422
    finally:
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_create_shift_same_code_different_tenant_allowed(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    """No uniqueness constraint on `code` — see docs/modules/shift-rules/
    00_SHIFT_RULES_AUDIT.md §2 (unlike Grade's DB-level constraint)."""
    headers_a, company_a, user_a = await _register_tenant(client)
    headers_b, company_b, user_b = await _register_tenant(client)
    try:
        await _create_shift(client, headers_a)
        response = await client.post(
            "/v1/shifts", headers=headers_b, json={"name": "General Shift"}
        )
        assert response.status_code == 201
    finally:
        await _cleanup_shifts(company_id=company_a)
        await _cleanup_shifts(company_id=company_b)
        await _cleanup(company_id=company_a, user_id=user_a)
        await _cleanup(company_id=company_b, user_id=user_b)


@pytest.mark.asyncio
async def test_create_shift_missing_required_fields_rejected(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        response = await client.post("/v1/shifts", headers=headers, json={})
        assert response.status_code == 422
    finally:
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_create_shift_mass_assignment_rejected(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        response = await client.post(
            "/v1/shifts",
            headers=headers,
            json={"name": "General Shift", "is_active": False, "version": 99},
        )
        assert response.status_code == 422
    finally:
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_update_shift_mass_assignment_rejected(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _create_shift(client, headers)
        response = await client.patch(
            f"/v1/shifts/{shift['id']}",
            headers={**headers, "If-Match": str(shift["version"])},
            json={"id": str(uuid4()), "company_id": str(uuid4())},
        )
        assert response.status_code == 422

        after = await client.get(f"/v1/shifts/{shift['id']}", headers=headers)
        assert after.json()["data"]["id"] == shift["id"]
        assert after.json()["data"]["company_id"] == str(company_id)
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_get_shift_not_found(client: AsyncClient, seeded_plan_catalogue: None) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        response = await client.get(f"/v1/shifts/{uuid4()}", headers=headers)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"
    finally:
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_update_shift_success(client: AsyncClient, seeded_plan_catalogue: None) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _create_shift(client, headers)
        response = await client.patch(
            f"/v1/shifts/{shift['id']}",
            headers={**headers, "If-Match": str(shift["version"])},
            json={"name": "Renamed Shift"},
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["name"] == "Renamed Shift"
        assert data["version"] == 2
        assert data["code"] == "SHF-001"
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_update_shift_stale_version_conflict(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _create_shift(client, headers)
        response = await client.patch(
            f"/v1/shifts/{shift['id']}",
            headers={**headers, "If-Match": "999"},
            json={"name": "Renamed"},
        )
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "STALE_RESOURCE"
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_deactivate_shift_success(client: AsyncClient, seeded_plan_catalogue: None) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _create_shift(client, headers)
        response = await client.request(
            "DELETE",
            f"/v1/shifts/{shift['id']}",
            headers={**headers, "If-Match": str(shift["version"])},
        )
        assert response.status_code == 200
        assert response.json()["data"]["is_active"] is False

        factory = get_session_factory()
        async with factory() as session:
            await set_rls_company_id(session, str(company_id))
            audit_rows = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.entity_id == UUID(shift["id"]),
                            AuditLog.action == "SHIFT_DEACTIVATED",
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(audit_rows) == 1
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_reactivate_shift_via_patch(client: AsyncClient, seeded_plan_catalogue: None) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _create_shift(client, headers)
        deactivated = await client.request(
            "DELETE",
            f"/v1/shifts/{shift['id']}",
            headers={**headers, "If-Match": str(shift["version"])},
        )
        assert deactivated.json()["data"]["is_active"] is False
        version_after_deactivate = deactivated.json()["data"]["version"]

        reactivated = await client.patch(
            f"/v1/shifts/{shift['id']}",
            headers={**headers, "If-Match": str(version_after_deactivate)},
            json={"is_active": True},
        )
        assert reactivated.status_code == 200
        assert reactivated.json()["data"]["is_active"] is True

        factory = get_session_factory()
        async with factory() as session:
            await set_rls_company_id(session, str(company_id))
            audit_rows = (
                (
                    await session.execute(
                        select(AuditLog).where(
                            AuditLog.entity_id == UUID(shift["id"]),
                            AuditLog.action == "SHIFT_REACTIVATED",
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(audit_rows) == 1
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_multiple_shifts_supported(client: AsyncClient, seeded_plan_catalogue: None) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        await _create_shift(client, headers, name="Shift A")
        await _create_shift(client, headers, name="Shift B")
        listed = await client.get("/v1/shifts", headers=headers)
        codes = {row["code"] for row in listed.json()["data"]}
        assert codes == {"SHF-001", "SHF-002"}
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_delete_shift_safeguards(client: AsyncClient, seeded_plan_catalogue: None) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _create_shift(client, headers, name="Delete Me")
        sid = shift["id"]
        good = {
            "confirm_name": "Delete Me",
            "reason": "Created by mistake during setup",
            "acknowledge_irreversible": True,
        }

        # 1. Preview: an active shift is blocked, with the reason itemised.
        check = (await client.get(f"/v1/shifts/{sid}/deletion-check", headers=headers)).json()[
            "data"
        ]
        assert check["can_delete"] is False
        assert [b["code"] for b in check["blockers"]] == ["SHIFT_STILL_ACTIVE"]

        # 2. Deleting while active is refused.
        response = await client.post(
            f"/v1/shifts/{sid}/delete", headers={**headers, "If-Match": "1"}, json=good
        )
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "SHIFT_DELETE_BLOCKED"

        # 3. Deactivate, then every body-level safeguard still applies.
        deact = await client.delete(f"/v1/shifts/{sid}", headers={**headers, "If-Match": "1"})
        assert deact.status_code == 200
        version = str(deact.json()["data"]["version"])
        url = f"/v1/shifts/{sid}/delete"
        h = {**headers, "If-Match": version}
        wrong_name = await client.post(url, headers=h, json={**good, "confirm_name": "nope"})
        assert wrong_name.status_code == 422
        assert wrong_name.json()["error"]["code"] == "SHIFT_DELETE_CONFIRMATION_MISMATCH"
        short = await client.post(url, headers=h, json={**good, "reason": "too short"})
        assert short.status_code == 422
        no_ack = await client.post(url, headers=h, json={**good, "acknowledge_irreversible": False})
        assert no_ack.status_code == 422
        stale = await client.post(url, headers={**headers, "If-Match": "1"}, json=good)
        assert stale.status_code == 409
        assert stale.json()["error"]["code"] == "STALE_RESOURCE"
        still_there = await client.get(f"/v1/shifts/{sid}", headers=headers)
        assert still_there.status_code == 200

        # 4. All guards satisfied -> deleted, gone from list and get, audit-logged.
        done = await client.post(url, headers=h, json=good)
        assert done.status_code == 204
        assert (await client.get(f"/v1/shifts/{sid}", headers=headers)).status_code == 404
        listed = (await client.get("/v1/shifts", headers=headers)).json()["data"]
        assert all(row["id"] != sid for row in listed)
        factory = get_session_factory()
        async with factory() as session:
            await set_rls_company_id(session, str(company_id))
            count = (
                await session.execute(
                    text(
                        "SELECT count(*) FROM audit_log WHERE entity_id = :i "
                        "AND action = 'SHIFT_DELETED'"
                    ),
                    {"i": sid},
                )
            ).scalar_one()
        assert count == 1
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


# --- SH-21: shift validation ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_shift_names_are_unique_per_company_ignoring_case(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        await _create_shift(client, headers, name="Morning")
        dup = await client.post("/v1/shifts", headers=headers, json={"name": "  morning "})
        assert dup.status_code == 409, dup.text
        assert dup.json()["error"]["code"] == "SHIFT_NAME_ALREADY_EXISTS"
        evening = await _create_shift(client, headers, name="Evening")
        renamed = await client.patch(
            f"/v1/shifts/{evening['id']}",
            headers={**headers, "If-Match": str(evening["version"])},
            json={"name": "MORNING"},
        )
        assert renamed.status_code == 409, renamed.text
        # Renaming a shift to its own name (different case) is not a clash.
        same = await client.patch(
            f"/v1/shifts/{evening['id']}",
            headers={**headers, "If-Match": str(evening["version"])},
            json={"name": "EVENING"},
        )
        assert same.status_code == 200, same.text
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.parametrize("minutes", [0, 1441])
@pytest.mark.asyncio
async def test_required_minutes_must_be_one_minute_to_a_day(
    client: AsyncClient, seeded_plan_catalogue: None, minutes: int
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _create_shift(client, headers)
        response = await client.patch(
            f"/v1/shifts/{shift['id']}/versions/{shift['draft_version_id']}",
            headers={**headers, "If-Match": "1"},
            json={"required_minutes": minutes},
        )
        assert response.status_code == 422, response.text
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_breaks_as_long_as_the_shift_cannot_be_published(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _create_shift(client, headers)
        draft_id = shift["draft_version_id"]
        patched = await client.patch(
            f"/v1/shifts/{shift['id']}/versions/{draft_id}",
            headers={**headers, "If-Match": "1"},
            json={
                "shift_type": "FIXED",
                "effective_from": "2026-01-01",
                "start_time": "09:00",
                "end_time": "11:00",
                "breaks": [
                    {
                        "name": "One",
                        "break_kind": "FIXED_WINDOW",
                        "start_time": "09:00",
                        "end_time": "10:00",
                        "is_paid": False,
                    },
                    {
                        "name": "Two",
                        "break_kind": "FIXED_WINDOW",
                        "start_time": "10:00",
                        "end_time": "11:00",
                        "is_paid": False,
                    },
                ],
            },
        )
        assert patched.status_code == 200, patched.text
        published = await client.post(
            f"/v1/shifts/{shift['id']}/versions/{draft_id}/publish",
            headers={**headers, "If-Match": "2"},
            json={},
        )
        assert published.status_code == 422, published.text
        assert published.json()["error"]["code"] == "INVALID_SHIFT_BREAK"
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)


@pytest.mark.asyncio
async def test_the_shift_list_carries_the_published_timing_for_pick_lists(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    """RW-06 - a pick-list can label a shift with its hours without a request per shift."""
    headers, company_id, user_id = await _register_tenant(client)
    try:
        shift = await _create_shift(client, headers, name="Evening")
        listed = (await client.get("/v1/shifts", headers=headers)).json()["data"]
        row = next(s for s in listed if s["id"] == shift["id"])
        assert row["current_start_time"] is None and row["current_shift_type"] is None

        url = f"/v1/shifts/{shift['id']}/versions/{shift['draft_version_id']}"
        saved = await client.patch(
            url,
            headers={**headers, "If-Match": "1"},
            json={
                "shift_type": "FIXED",
                "effective_from": "2026-01-01",
                "start_time": "14:00",
                "end_time": "22:00",
            },
        )
        assert saved.status_code == 200, saved.text
        published = await client.post(
            f"{url}/publish", headers={**headers, "If-Match": "2"}, json={}
        )
        assert published.status_code == 200, published.text

        for body in (
            (await client.get("/v1/shifts", headers=headers)).json()["data"],
            [(await client.get(f"/v1/shifts/{shift['id']}", headers=headers)).json()["data"]],
        ):
            row = next(s for s in body if s["id"] == shift["id"])
            assert (
                row["current_shift_type"],
                row["current_start_time"],
                row["current_end_time"],
            ) == (
                "FIXED",
                "14:00",
                "22:00",
            )
    finally:
        await _cleanup_shifts(company_id=company_id)
        await _cleanup(company_id=company_id, user_id=user_id)
