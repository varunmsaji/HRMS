"""The demo seed grants the Automation Centre permissions to the right role and nothing else."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.db.session import get_session_factory
from hrms.seed.bootstrap import seed_b1_foundation

_GRANTS = (
    "SELECT r.code AS role, p.code AS perm FROM role_permission rp "
    "JOIN role r ON r.id = rp.role_id JOIN permission p ON p.id = rp.permission_id "
    "WHERE p.code LIKE 'AUTOMATION.%' ORDER BY 1, 2"
)


async def _grants(session: AsyncSession) -> list[tuple[str, str]]:
    return [(r.role, r.perm) for r in (await session.execute(text(_GRANTS))).all()]


async def test_demo_admin_gets_view_and_manage_and_no_other_role_gets_anything(
    db_session: AsyncSession,
) -> None:
    assert await _grants(db_session) == [
        ("COMPANY_ADMIN", "AUTOMATION.MANAGE"),
        ("COMPANY_ADMIN", "AUTOMATION.VIEW"),
    ]


async def test_seeding_again_changes_nothing(db_session: AsyncSession) -> None:
    before = await _grants(db_session)
    total_before = (
        await db_session.execute(text("SELECT count(*) FROM role_permission"))
    ).scalar_one()
    async with get_session_factory()() as session:
        await seed_b1_foundation(session)
        await seed_b1_foundation(session)
        await session.commit()
    async with get_session_factory()() as session:
        assert await _grants(session) == before
        total_after = (
            await session.execute(text("SELECT count(*) FROM role_permission"))
        ).scalar_one()
    assert total_after == total_before
    assert (
        await db_session.execute(
            text("SELECT count(*) FROM permission WHERE code LIKE 'AUTOMATION.%'")
        )
    ).scalar_one() == 2
