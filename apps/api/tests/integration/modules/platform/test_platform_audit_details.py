"""The audit log says what an action changed, and to which company."""

import json
from typing import Any
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import text

from hrms.core.db.session import get_session_factory

from .conftest import PLATFORM_PASSWORD, PlatformAdminCtx

P = "/v1/platform"


async def _entries(client: AsyncClient, admin: PlatformAdminCtx, **params: Any) -> list[Any]:
    r = await client.get(f"{P}/audit-log", headers=admin.headers, params={"per_page": 50, **params})
    assert r.status_code == 200, r.text
    return list(r.json()["data"])


async def _insert(action: str, details: Any, company_id: UUID | None = None) -> str:
    entry_id = str(uuid4())
    async with get_session_factory()() as session:
        await session.execute(
            text(
                "INSERT INTO platform_audit_log (id, action, company_id, details) "
                "VALUES (:i, :a, :c, CAST(:d AS jsonb))"
            ),
            {
                "i": entry_id,
                "a": action,
                "c": str(company_id) if company_id else None,
                "d": json.dumps(details),
            },
        )
        await session.commit()
    return entry_id


async def _approved(client: AsyncClient, admin: PlatformAdminCtx, make_tenant: Any) -> Any:
    tenant = await make_tenant()
    r = await client.post(
        f"{P}/companies/{tenant.company_id}/approve", json={}, headers=admin.headers
    )
    assert r.status_code == 200, r.text
    return tenant


async def test_subscription_entry_shows_plan_seats_and_trial(
    client: AsyncClient,
    make_tenant: Any,
    platform_admin: PlatformAdminCtx,
    plain_platform_admin: PlatformAdminCtx,
) -> None:
    tenant = await _approved(client, platform_admin, make_tenant)
    company = f"{P}/companies/{tenant.company_id}"
    start = (await client.get(company, headers=platform_admin.headers)).json()["data"]
    old = start["subscription"]
    plans = (await client.get(f"{P}/plans", headers=platform_admin.headers)).json()["data"]
    new_plan = next(p for p in plans if p["code"] != old["plan_code"])

    r = await client.patch(
        f"{company}/subscription",
        headers=platform_admin.headers,
        json={
            "plan_code": new_plan["code"],
            "extend_trial_days": 10,
            "seat_limit_override": 25,
        },
    )
    assert r.status_code == 200, r.text
    trial_end = r.json()["data"]["subscription"]["trial_ends_at"]
    cleared = await client.patch(
        f"{company}/subscription",
        headers=platform_admin.headers,
        json={"seat_limit_override": None},
    )
    assert cleared.status_code == 200, cleared.text

    # A plain admin manages subscriptions too, so sees the same.
    for admin in (platform_admin, plain_platform_admin):
        entries = await _entries(client, admin, company_id=str(tenant.company_id))
        assert {e["company_name"] for e in entries} == {tenant.name}
        latest, first, approved = entries
        assert first["details"]["plan"] == {"before": old["plan_name"], "after": new_plan["name"]}
        assert first["details"]["seat_limit"] == {"before": None, "after": 25}
        assert first["details"]["trial_ends_at"] == {
            "before": old["trial_ends_at"],
            "after": trial_end,
        }
        # Back to the plan's limit is a change; the plan and trial were not touched.
        assert latest["details"]["seat_limit"] == {"before": 25, "after": None}
        assert latest["details"]["plan"] is None and latest["details"]["trial_ends_at"] is None
        assert approved["details"] is None


async def test_old_and_unexpected_entries_do_not_break_the_page(
    client: AsyncClient, make_tenant: Any, platform_admin: PlatformAdminCtx
) -> None:
    tenant = await make_tenant()
    cid = tenant.company_id
    old_id = await _insert(
        "SUBSCRIPTION_CHANGED", {"trial_ends_at": "2026-12-20T10:00:00+00:00"}, cid
    )
    retired_id = await _insert(
        "SUBSCRIPTION_CHANGED", {"plan_code": {"from": "GONE", "to": "ALSO_GONE"}}, cid
    )
    odd = [
        await _insert("SUBSCRIPTION_CHANGED", value, cid)
        for value in (
            {"secret_note": "do not show"},
            {"trial_ends_at": "not a date", "plan_code": "FREE", "seat_limit_override": 3},
            ["a", "list"],
            {},
        )
    ]

    found = {e["id"]: e for e in await _entries(client, platform_admin, company_id=str(cid))}
    trial = found[old_id]["details"]["trial_ends_at"]
    assert trial["before"] is None and trial["after"].startswith("2026-12-20T10:00:00")
    assert found[retired_id]["details"]["plan"] == {"before": "GONE", "after": "ALSO_GONE"}
    assert all(found[i]["details"] is None for i in odd)


async def test_admin_names_and_email_types_are_for_super_admins(
    client: AsyncClient,
    platform_admin: PlatformAdminCtx,
    plain_platform_admin: PlatformAdminCtx,
) -> None:
    username = f"new-{uuid4().hex[:8]}"
    email_id = str(uuid4())
    resent = await _insert("EMAIL_RESENT", {"email_id": email_id, "kind": "onboarding_invite"})
    try:
        created = await client.post(
            f"{P}/admins",
            json={"username": username, "password": PLATFORM_PASSWORD, "role": "ADMIN"},
            headers=platform_admin.headers,
        )
        assert created.status_code == 201, created.text
        off = await client.post(
            f"{P}/admins/{created.json()['data']['id']}/disable", headers=platform_admin.headers
        )
        assert off.status_code == 200, off.text

        entries = await _entries(client, platform_admin)
        by_action = {
            e["action"]: e["details"]
            for e in entries
            if e["details"] and e["details"]["admin_username"] == username
        }
        assert by_action["PLATFORM_ADMIN_CREATED"]["admin_role"] == "ADMIN"
        assert "PLATFORM_ADMIN_DISABLED" in by_action
        email = next(e for e in entries if e["id"] == resent)
        assert email["details"]["email_kind"] == "onboarding_invite"
        assert email_id not in json.dumps(entries)

        plain = await _entries(client, plain_platform_admin)
        assert next(e for e in plain if e["id"] == resent)["details"] is None
        assert username not in json.dumps(plain)
    finally:
        async with get_session_factory()() as session:
            await session.execute(
                text("DELETE FROM platform_admin WHERE username = :u"), {"u": username}
            )
            await session.commit()
