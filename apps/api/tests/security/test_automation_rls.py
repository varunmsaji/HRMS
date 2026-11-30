"""Row-level security and grants on the Automation Centre tables (G1).

Proven with the real `hrms_app` runtime role (not SUPERUSER, not BYPASSRLS) on raw connections, so
it is the database - not application `WHERE company_id` predicates - that is being tested. Rows are
seeded with the admin role; every check that matters is then made through `hrms_app`.

Covers: all three tables isolate by company for read, insert, update and delete; a row cannot be
moved to another company; no tenant context means no rows; parent/child links cannot cross
companies even for a role that bypasses RLS (composite foreign keys); idempotency keys are unique
per company, not globally; email is not an accepted action; the runtime role cannot delete rules;
and `session_scope(company_id=...)`, the call the runner will use, establishes tenant context.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tests import rls_support
from tests.integration.modules.attendance.test_attendance_day import _register_tenant
from tests.integration.modules.organisation.test_registration_flow import _cleanup

from hrms.core.db.session import session_scope

pytestmark = pytest.mark.asyncio

_TABLES = ("automation_rule", "automation_execution", "automation_action_execution")


@dataclass
class Tenant:
    company_id: UUID
    user_id: UUID | None
    rule_id: UUID
    execution_id: UUID
    action_id: UUID
    key: str


async def _seed(admin: AsyncEngine, company_id: UUID, key: str) -> tuple[UUID, UUID, UUID]:
    rule_id, execution_id, action_id = uuid4(), uuid4(), uuid4()
    async with admin.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO automation_rule (id, company_id, template_code, params) "
                "VALUES (:id, :cid, 'PROBATION_ENDING', '{\"days_before\": 7}')"
            ),
            {"id": rule_id, "cid": company_id},
        )
        await conn.execute(
            text(
                "INSERT INTO automation_execution "
                "(id, company_id, rule_id, idempotency_key, subject_type, business_date) "
                "VALUES (:id, :cid, :rid, :key, 'EMPLOYEE', DATE '2026-11-26')"
            ),
            {"id": execution_id, "cid": company_id, "rid": rule_id, "key": key},
        )
        await conn.execute(
            text(
                "INSERT INTO automation_action_execution "
                "(id, company_id, execution_id, action_code) "
                "VALUES (:id, :cid, :eid, 'notify_in_app')"
            ),
            {"id": action_id, "cid": company_id, "eid": execution_id},
        )
    return rule_id, execution_id, action_id


async def _purge(admin: AsyncEngine, *company_ids: UUID) -> None:
    async with admin.begin() as conn:
        for table in reversed(_TABLES):
            await conn.execute(
                text(f"DELETE FROM {table} WHERE company_id = ANY(:ids)"),  # noqa: S608
                {"ids": list(company_ids)},
            )


@pytest.fixture
async def tenants(
    client: AsyncClient, admin_engine: AsyncEngine
) -> AsyncIterator[tuple[Tenant, Tenant]]:
    made: list[tuple[UUID, UUID | None]] = []
    out: list[Tenant] = []
    try:
        for _ in range(2):
            _, company_id, user_id = await _register_tenant(client)
            made.append((company_id, user_id))
            key = "shared-key-" + uuid4().hex[:6]
            rule_id, execution_id, action_id = await _seed(admin_engine, company_id, key)
            out.append(Tenant(company_id, user_id, rule_id, execution_id, action_id, key))
        yield out[0], out[1]
    finally:
        await _purge(admin_engine, *(c for c, _ in made))
        for company_id, user_id in made:
            await _cleanup(company_id=company_id, user_id=user_id)


async def _scoped(conn: AsyncConnection, company_id: UUID) -> None:
    await conn.rollback()
    await conn.execute(text(f"SET LOCAL app.company_id = '{company_id}'"))  # noqa: S608


async def _count(conn: AsyncConnection, company_id: UUID, table: str) -> int:
    await _scoped(conn, company_id)
    value = (await conn.execute(text(f"SELECT count(*) FROM {table}"))).scalar_one()  # noqa: S608
    await conn.rollback()
    return int(value)


async def test_runtime_role_is_not_privileged(runtime_engine: AsyncEngine) -> None:
    async with runtime_engine.connect() as conn:
        await rls_support.assert_role_is_unprivileged(conn)


async def test_all_three_tables_force_rls_with_a_company_policy(admin_engine: AsyncEngine) -> None:
    async with admin_engine.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, "
                    "p.policyname, p.qual "
                    "FROM pg_class c LEFT JOIN pg_policies p ON p.tablename = c.relname "
                    "WHERE c.relname = ANY(:t) AND c.relkind = 'r'"
                ),
                {"t": list(_TABLES)},
            )
        ).all()
    assert {r.relname for r in rows} == set(_TABLES)
    for r in rows:
        assert r.relrowsecurity and r.relforcerowsecurity, r.relname
        assert r.policyname == "tenant_isolation", r.relname
        assert "company_id" in r.qual and "app.company_id" in r.qual, r.relname


@pytest.mark.parametrize("table", _TABLES)
async def test_each_company_sees_only_its_own_rows(
    tenants: tuple[Tenant, Tenant], runtime_engine: AsyncEngine, table: str
) -> None:
    a, b = tenants
    async with runtime_engine.connect() as conn:
        assert await _count(conn, a.company_id, table) == 1
        assert await _count(conn, b.company_id, table) == 1
        # With the tenant gone again the same connection must fail closed: either no rows or an
        # error (a pooled connection keeps an empty-string setting, which the policy's uuid cast
        # rejects). Never another company's data.
        try:
            rows = (await conn.execute(text(f"SELECT company_id FROM {table}"))).all()  # noqa: S608
        except DBAPIError:
            rows = []
        assert rows == []
        await conn.rollback()


async def test_no_tenant_context_means_no_rows(
    tenants: tuple[Tenant, Tenant], runtime_engine: AsyncEngine
) -> None:
    async with runtime_engine.connect() as conn:
        for table in _TABLES:
            assert (await conn.execute(text(f"SELECT count(*) FROM {table}"))).scalar_one() == 0  # noqa: S608
        await conn.rollback()


async def test_company_cannot_read_by_guessing_another_companys_id(
    tenants: tuple[Tenant, Tenant], runtime_engine: AsyncEngine
) -> None:
    a, b = tenants
    async with runtime_engine.connect() as conn:
        await _scoped(conn, a.company_id)
        for table, other_id in (
            ("automation_rule", b.rule_id),
            ("automation_execution", b.execution_id),
            ("automation_action_execution", b.action_id),
        ):
            got = (
                await conn.execute(text(f"SELECT 1 FROM {table} WHERE id = :i"), {"i": other_id})  # noqa: S608
            ).first()
            assert got is None, table
        await conn.rollback()


async def test_cross_company_insert_is_denied(
    tenants: tuple[Tenant, Tenant], runtime_engine: AsyncEngine
) -> None:
    a, b = tenants
    async with runtime_engine.connect() as conn:
        await _scoped(conn, a.company_id)
        with pytest.raises(DBAPIError, match="row-level security"):
            await conn.execute(
                text(
                    "INSERT INTO automation_rule (company_id, template_code) "
                    "VALUES (:cid, 'MISSING_PUNCH')"
                ),
                {"cid": b.company_id},
            )
        await conn.rollback()


async def test_cross_company_update_and_delete_touch_nothing(
    tenants: tuple[Tenant, Tenant], runtime_engine: AsyncEngine, admin_engine: AsyncEngine
) -> None:
    a, b = tenants
    async with runtime_engine.connect() as conn:
        await _scoped(conn, a.company_id)
        upd = await conn.execute(
            text("UPDATE automation_rule SET enabled = true WHERE id = :i"), {"i": b.rule_id}
        )
        assert upd.rowcount == 0
        upd = await conn.execute(
            text("UPDATE automation_execution SET status = 'DEAD' WHERE id = :i"),
            {"i": b.execution_id},
        )
        assert upd.rowcount == 0
        dele = await conn.execute(
            text("DELETE FROM automation_execution WHERE id = :i"), {"i": b.execution_id}
        )
        assert dele.rowcount == 0
        await conn.commit()
    async with admin_engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT enabled FROM automation_rule WHERE id = :i"), {"i": b.rule_id}
            )
        ).one()
        assert row.enabled is False
        n = (
            await conn.execute(
                text("SELECT count(*) FROM automation_execution WHERE id = :i"),
                {"i": b.execution_id},
            )
        ).scalar_one()
        assert n == 1


async def test_a_row_cannot_be_moved_to_another_company(
    tenants: tuple[Tenant, Tenant], runtime_engine: AsyncEngine
) -> None:
    a, b = tenants
    async with runtime_engine.connect() as conn:
        await _scoped(conn, a.company_id)
        with pytest.raises(DBAPIError, match="row-level security"):
            await conn.execute(
                text("UPDATE automation_rule SET company_id = :b WHERE id = :i"),
                {"b": b.company_id, "i": a.rule_id},
            )
        await conn.rollback()


async def test_children_cannot_point_at_another_companys_parent_even_without_rls(
    tenants: tuple[Tenant, Tenant], admin_engine: AsyncEngine
) -> None:
    """The admin role bypasses RLS, so only the composite foreign keys can refuse this."""
    a, b = tenants
    spare_execution = uuid4()  # company B execution with no action yet, so only the FK can object
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO automation_execution "
                "(id, company_id, rule_id, idempotency_key, subject_type, business_date) "
                "VALUES (:id, :cid, :rid, 'spare', 'EMPLOYEE', DATE '2026-11-26')"
            ),
            {"id": spare_execution, "cid": b.company_id, "rid": b.rule_id},
        )
    async with admin_engine.connect() as conn:
        with pytest.raises(IntegrityError, match="automation_execution_rule_tenant_fkey"):
            await conn.execute(
                text(
                    "INSERT INTO automation_execution "
                    "(company_id, rule_id, idempotency_key, subject_type, business_date) "
                    "VALUES (:cid, :rid, 'cross', 'EMPLOYEE', DATE '2026-11-26')"
                ),
                {"cid": a.company_id, "rid": b.rule_id},
            )
        await conn.rollback()
        with pytest.raises(
            IntegrityError, match="automation_action_execution_execution_tenant_fkey"
        ):
            await conn.execute(
                text(
                    "INSERT INTO automation_action_execution "
                    "(company_id, execution_id, action_code) "
                    "VALUES (:cid, :eid, 'notify_in_app')"
                ),
                {"cid": a.company_id, "eid": spare_execution},
            )
        await conn.rollback()


async def test_idempotency_key_is_unique_per_company_not_globally(
    tenants: tuple[Tenant, Tenant], admin_engine: AsyncEngine
) -> None:
    a, b = tenants
    async with admin_engine.begin() as conn:
        # Same key text under the other company is allowed...
        await conn.execute(
            text(
                "INSERT INTO automation_execution "
                "(company_id, rule_id, idempotency_key, subject_type, business_date) "
                "VALUES (:cid, :rid, :key, 'EMPLOYEE', DATE '2026-11-26')"
            ),
            {"cid": b.company_id, "rid": b.rule_id, "key": a.key},
        )
    async with admin_engine.connect() as conn:
        # ...but repeating it inside one company is refused.
        with pytest.raises(IntegrityError, match="automation_execution_company_key_key"):
            await conn.execute(
                text(
                    "INSERT INTO automation_execution "
                    "(company_id, rule_id, idempotency_key, subject_type, business_date) "
                    "VALUES (:cid, :rid, :key, 'EMPLOYEE', DATE '2026-11-26')"
                ),
                {"cid": a.company_id, "rid": a.rule_id, "key": a.key},
            )
        await conn.rollback()


async def test_second_company_cannot_infer_a_key_exists_in_another(
    tenants: tuple[Tenant, Tenant], runtime_engine: AsyncEngine
) -> None:
    """Inserting company A's key under company B succeeds instead of raising a duplicate error,
    so a unique violation cannot be used to probe another company's keys."""
    a, b = tenants
    async with runtime_engine.connect() as conn:
        await _scoped(conn, b.company_id)
        await conn.execute(
            text(
                "INSERT INTO automation_execution "
                "(company_id, rule_id, idempotency_key, subject_type, business_date) "
                "VALUES (:cid, :rid, :key, 'EMPLOYEE', DATE '2026-11-27')"
            ),
            {"cid": b.company_id, "rid": b.rule_id, "key": a.key},
        )
        await conn.rollback()


async def test_email_is_not_an_accepted_action(
    tenants: tuple[Tenant, Tenant], admin_engine: AsyncEngine
) -> None:
    a, _ = tenants
    async with admin_engine.connect() as conn:
        for code in ("send_email", "SEND_EMAIL", "email"):
            with pytest.raises(IntegrityError, match="automation_action_execution_action_check"):
                await conn.execute(
                    text(
                        "INSERT INTO automation_action_execution "
                        "(company_id, execution_id, action_code) VALUES (:c, :e, :a)"
                    ),
                    {"c": a.company_id, "e": a.execution_id, "a": code},
                )
            await conn.rollback()


async def test_runtime_role_cannot_delete_rules_or_truncate(
    tenants: tuple[Tenant, Tenant], runtime_engine: AsyncEngine
) -> None:
    a, _ = tenants
    async with runtime_engine.connect() as conn:
        await _scoped(conn, a.company_id)
        with pytest.raises(DBAPIError, match="permission denied"):
            await conn.execute(text("DELETE FROM automation_rule WHERE id = :i"), {"i": a.rule_id})
        await conn.rollback()
        for table in _TABLES:
            with pytest.raises(DBAPIError, match="permission denied"):
                await conn.execute(text(f"TRUNCATE {table}"))  # noqa: S608
            await conn.rollback()


async def test_runtime_role_can_delete_executions_for_retention(
    tenants: tuple[Tenant, Tenant], runtime_engine: AsyncEngine
) -> None:
    a, _ = tenants
    async with runtime_engine.connect() as conn:
        await _scoped(conn, a.company_id)
        await conn.execute(
            text("DELETE FROM automation_execution WHERE id = :i"), {"i": a.execution_id}
        )
        left = (
            await conn.execute(text("SELECT count(*) FROM automation_action_execution"))
        ).scalar_one()
        assert left == 0  # the action rows went with their execution
        await conn.rollback()


async def test_rules_start_disabled_and_status_values_are_constrained(
    tenants: tuple[Tenant, Tenant], admin_engine: AsyncEngine
) -> None:
    a, _ = tenants
    async with admin_engine.connect() as conn:
        enabled = (
            await conn.execute(
                text("SELECT enabled FROM automation_rule WHERE id = :i"), {"i": a.rule_id}
            )
        ).scalar_one()
        assert enabled is False
        with pytest.raises(IntegrityError, match="automation_execution_status_check"):
            await conn.execute(
                text("UPDATE automation_execution SET status = 'DONE' WHERE id = :i"),
                {"i": a.execution_id},
            )
        await conn.rollback()
        with pytest.raises(IntegrityError, match="automation_execution_lease_check"):
            await conn.execute(
                text("UPDATE automation_execution SET status = 'RUNNING' WHERE id = :i"),
                {"i": a.execution_id},
            )
        await conn.rollback()
        with pytest.raises(IntegrityError, match="automation_rule_params_size_check"):
            await conn.execute(
                text(
                    "UPDATE automation_rule SET params = jsonb_build_object('x', repeat('a', 5000))"
                )
            )
        await conn.rollback()


async def test_session_scope_sets_tenant_context_for_the_runner(
    tenants: tuple[Tenant, Tenant], app_as_runtime_role
) -> None:  # type: ignore[no-untyped-def]
    """`session_scope(company_id=...)` is the call the runner's per-company task will make. Under
    `hrms_app` it must see exactly that company's rows and write only to it."""
    a, b = tenants
    async with app_as_runtime_role():
        async with session_scope(company_id=str(a.company_id)) as s:
            ids = (await s.execute(text("SELECT id FROM automation_rule"))).scalars().all()
            assert ids == [a.rule_id]
            who = (await s.execute(text("SELECT current_user"))).scalar_one()
            assert who != "hrms"
        async with session_scope(company_id=str(b.company_id)) as s:
            ids = (await s.execute(text("SELECT id FROM automation_rule"))).scalars().all()
            assert ids == [b.rule_id]
            n = (
                await s.execute(
                    text("SELECT count(*) FROM automation_execution WHERE id = :i"),
                    {"i": a.execution_id},
                )
            ).scalar_one()
            assert n == 0
        # Writing a row for another company from inside company A's scope is refused.
        with pytest.raises(DBAPIError, match="row-level security"):
            async with session_scope(company_id=str(a.company_id)) as s:
                await s.execute(
                    text(
                        "INSERT INTO automation_rule (company_id, template_code) "
                        "VALUES (:cid, 'MISSING_PUNCH')"
                    ),
                    {"cid": b.company_id},
                )
