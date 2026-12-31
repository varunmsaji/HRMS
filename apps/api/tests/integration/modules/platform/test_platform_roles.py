"""Two platform tiers: ADMIN runs the platform and never sees logs/errors/emails or admin
management; SUPER_ADMIN sees everything. The role is read from the database on every request."""

import asyncio
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.config.settings import get_settings
from hrms.core.db.locks import lock_platform_admin_status
from hrms.core.db.session import get_session_factory

from .conftest import (
    PLATFORM_PASSWORD,
    PlatformAdminCtx,
    _delete_platform_admin,
    _make_platform_admin,
    login_platform,
)

P = "/v1/platform"

SUPER_ONLY_GETS = [f"{P}/logs/files", f"{P}/logs/entries", f"{P}/emails", f"{P}/admins"]


@pytest.mark.parametrize("path", SUPER_ONLY_GETS)
async def test_admin_cannot_read_super_admin_areas(
    client: AsyncClient, plain_platform_admin: PlatformAdminCtx, path: str
) -> None:
    response = await client.get(path, headers=plain_platform_admin.headers)
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "PERMISSION_DENIED"


@pytest.mark.parametrize("path", SUPER_ONLY_GETS)
async def test_super_admin_can_read_super_admin_areas(
    client: AsyncClient,
    platform_admin: PlatformAdminCtx,
    path: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A real, empty log directory: CI has no `apps/api/logs`, and this test is about access.
    monkeypatch.setenv("LOG_DIR", str(tmp_path))
    get_settings.cache_clear()
    response = await client.get(path, headers=platform_admin.headers)
    assert response.status_code == 200, response.text


async def test_admin_cannot_manage_admin_accounts(
    client: AsyncClient, plain_platform_admin: PlatformAdminCtx, platform_admin: PlatformAdminCtx
) -> None:
    h = plain_platform_admin.headers
    other = platform_admin.admin_id
    create = await client.post(
        f"{P}/admins",
        json={"username": "mint-me-1", "password": PLATFORM_PASSWORD, "role": "SUPER_ADMIN"},
        headers=h,
    )
    assert create.status_code == 403, create.text
    for action, body in (
        ("disable", None),
        ("enable", None),
        ("reset-password", {"password": "x"}),
    ):
        response = await client.post(f"{P}/admins/{other}/{action}", json=body, headers=h)
        assert response.status_code == 403, (action, response.text)


async def test_admin_still_runs_the_platform(
    client: AsyncClient, plain_platform_admin: PlatformAdminCtx
) -> None:
    h = plain_platform_admin.headers
    for path in (f"{P}/dashboard", f"{P}/companies", f"{P}/plans", f"{P}/audit-log"):
        response = await client.get(path, headers=h)
        assert response.status_code == 200, (path, response.text)
    me = await client.get(f"{P}/auth/me", headers=h)
    assert me.json()["data"]["role"] == "ADMIN"


async def test_login_and_me_report_role(
    client: AsyncClient, platform_admin: PlatformAdminCtx
) -> None:
    login = await login_platform(client, platform_admin.username, PLATFORM_PASSWORD)
    assert login.json()["data"]["role"] == "SUPER_ADMIN"
    me = await client.get(f"{P}/auth/me", headers=platform_admin.headers)
    assert me.json()["data"]["role"] == "SUPER_ADMIN"


async def test_super_admin_creates_a_plain_admin_by_default(
    client: AsyncClient, platform_admin: PlatformAdminCtx
) -> None:
    username = f"new-{platform_admin.username[3:]}"
    try:
        created = await client.post(
            f"{P}/admins",
            json={"username": username, "password": PLATFORM_PASSWORD},
            headers=platform_admin.headers,
        )
        assert created.status_code == 201, created.text
        assert created.json()["data"]["role"] == "ADMIN"
        login = await login_platform(client, username, PLATFORM_PASSWORD)
        token = login.json()["data"]["access_token"]
        denied = await client.get(f"{P}/logs/files", headers={"Authorization": f"Bearer {token}"})
        assert denied.status_code == 403
    finally:
        async with get_session_factory()() as session:
            await session.execute(
                text("DELETE FROM platform_admin WHERE username = :u"), {"u": username}
            )
            await session.commit()


async def test_demotion_takes_effect_on_the_existing_token(
    client: AsyncClient, platform_admin: PlatformAdminCtx
) -> None:
    assert (await client.get(f"{P}/logs/files", headers=platform_admin.headers)).status_code == 200
    async with get_session_factory()() as session:
        await session.execute(
            text("UPDATE platform_admin SET role = 'ADMIN' WHERE id = :i"),
            {"i": str(platform_admin.admin_id)},
        )
        await session.commit()
    assert (await client.get(f"{P}/logs/files", headers=platform_admin.headers)).status_code == 403


async def test_last_active_super_admin_cannot_be_disabled(
    client: AsyncClient, platform_admin: PlatformAdminCtx
) -> None:
    """Disabling a SUPER_ADMIN is refused when it would leave none active. Other accounts in the
    shared test database may also be super admins, so make this one the only active one."""
    factory = get_session_factory()
    async with factory() as session:
        others: Any = (
            (
                await session.execute(
                    text(
                        "SELECT id FROM platform_admin WHERE role='SUPER_ADMIN' "
                        "AND status='ACTIVE' AND id <> :i"
                    ),
                    {"i": str(platform_admin.admin_id)},
                )
            )
            .scalars()
            .all()
        )
    if others:
        pytest.skip("other active super admins exist in this database")
    response = await client.post(
        f"{P}/admins/{platform_admin.admin_id}/disable", headers=platform_admin.headers
    )
    assert response.status_code == 409, response.text


async def test_two_super_admins_cannot_disable_each_other_at_once(
    client: AsyncClient, platform_admin: PlatformAdminCtx
) -> None:
    other, other_id = await _make_platform_admin(client, "SUPER_ADMIN")
    ours = [str(platform_admin.admin_id), str(other_id)]
    factory = get_session_factory()
    async with factory() as session:  # any other super admin steps aside for the test
        aside = [
            str(i)
            for (i,) in await session.execute(
                text(
                    "UPDATE platform_admin SET status = 'DISABLED' WHERE status = 'ACTIVE' "
                    "AND role = 'SUPER_ADMIN' AND NOT id = ANY(CAST(:ours AS uuid[])) RETURNING id"
                ),
                {"ours": ours},
            )
        ]
        await session.commit()
    try:
        # Both requests are held at the lock, past every earlier check, then let go together.
        async with factory() as holder:
            await lock_platform_admin_status(holder)
            both = [
                asyncio.create_task(
                    client.post(f"{P}/admins/{target}/disable", headers=caller.headers)
                )
                for caller, target in ((platform_admin, ours[1]), (other, ours[0]))
            ]
            await _wait_for_blocked(holder, 2)
            await holder.rollback()
        codes = sorted(r.status_code for r in await asyncio.gather(*both))
        assert codes[0] == 200 and codes[1] >= 400, codes
        async with factory() as session:
            active = await session.execute(
                text(
                    "SELECT count(*) FROM platform_admin "
                    "WHERE status = 'ACTIVE' AND id = ANY(CAST(:ours AS uuid[]))"
                ),
                {"ours": ours},
            )
            assert active.scalar_one() == 1
    finally:
        async with factory() as session:
            await session.execute(
                text(
                    "UPDATE platform_admin SET status = 'ACTIVE' "
                    "WHERE id = ANY(CAST(:aside AS uuid[]))"
                ),
                {"aside": aside},
            )
            await session.commit()
        await _delete_platform_admin(other_id)


async def _wait_for_blocked(session: AsyncSession, count: int) -> None:
    for _ in range(100):
        waiting = await session.execute(
            text("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted")
        )
        if waiting.scalar_one() >= count:
            return
        await asyncio.sleep(0.02)
    raise AssertionError("the requests never reached the lock")
