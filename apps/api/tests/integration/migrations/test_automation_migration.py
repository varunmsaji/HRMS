"""Migration `20261126090000` (Automation Centre), proved on SCRATCH databases.

Same approach as `test_user_branch_access_migration.py`: each test works in a database it creates
inside the disposable QA Postgres (a copy of a template migrated to the revision just before the
one under test) and drops it afterwards. Rows are synthetic.

Cases
U1  clean upgrade creates the three tables with FORCE RLS, a tenant policy, composite tenant keys,
    the action CHECK and the two permissions.
U2  the backfill grants: system, non-deleted COMPANY_ADMIN both permissions, HR_ADMIN view only, in
    every company; no other role, no custom role, no deleted role. Scope is COMPANY.
U3  nothing that existed is changed by the upgrade: every pre-existing company, role, permission and
    grant is byte-identical afterwards; no existing RLS policy is weakened.
U4  downgrade removes the tables, both permissions and every grant of them (a custom role's too,
    which is documented), restores the previous revision and leaves every unrelated row and policy
    exactly as it was.
U5  re-upgrade after a downgrade restores the same grants, and a second upgrade over rows that
    already exist (a permission, a grant) is idempotent.
U6  the runtime role is not a superuser and cannot bypass RLS; with no tenant it sees nothing; it
    sees and writes only its own company's rows; it cannot delete a rule or truncate.
U7  the composite keys refuse a child that points at another company's parent, whatever the role.
U8  an empty database (no company, no role) upgrades and downgrades.
"""

# ruff: noqa: E501 - long SQL strings

import uuid
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
from psycopg import errors as pgerr

from .test_b13_migrations import (
    _admin,
    _admin_url,
    _alembic,
    _company,
    _conn,
    _insert,
    _plain,
    _url_for,
    _version,
)
from .test_shift_name_unique_migration import _prepare

REV_BEFORE = "20261125090000"
REV = "20261126090000"
TABLES = ("automation_rule", "automation_execution", "automation_action_execution")
CODES = ("AUTOMATION.VIEW", "AUTOMATION.MANAGE")


@pytest.fixture(scope="module")
def template_db() -> Iterator[str]:
    name = f"autmig_tpl_{uuid.uuid4().hex[:8]}"
    with _admin() as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    try:
        _prepare(name)
        rc, out = _alembic(name, "upgrade", REV_BEFORE)
        assert rc == 0, out[-2000:]
        yield name
    finally:
        with _admin() as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture
def scratch(template_db: str) -> Iterator[str]:
    name = f"autmig_{uuid.uuid4().hex[:8]}"
    with _admin() as admin:
        admin.execute(f'CREATE DATABASE "{name}" TEMPLATE "{template_db}"')
    try:
        yield name
    finally:
        with _admin() as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def _upgrade(db: str) -> tuple[int, str]:
    return _alembic(db, "upgrade", REV)


def _downgrade(db: str) -> tuple[int, str]:
    return _alembic(db, "downgrade", REV_BEFORE)


def _role(
    c: psycopg.Connection[Any],
    company: uuid.UUID | None,
    code: str,
    *,
    system: bool = True,
    deleted: bool = False,
) -> uuid.UUID:
    return _insert(
        c,
        "role",
        company_id=company,
        code=code,
        name=f"{code}{'' if system else ' (custom)'}{' (deleted)' if deleted else ''}",
        is_system=system,
        deleted_at="2026-01-01T00:00:00Z" if deleted else None,
    )


def _permission(c: psycopg.Connection[Any], code: str) -> uuid.UUID:
    return _insert(c, "permission", code=code, domain=code.split(".")[0], description=code)


def _grant(c: psycopg.Connection[Any], role: uuid.UUID, permission: uuid.UUID) -> None:
    c.execute(
        "INSERT INTO role_permission (role_id, permission_id, data_scope) VALUES (%s, %s, 'COMPANY')",
        (role, permission),
    )


def _seed(db: str) -> dict[str, Any]:
    """Companies A and B with the four system roles each; company C with a custom role that uses an
    admin code and a deleted system HR role; a global system role; and ordinary grants that must
    survive everything. (`role` is unique on company and code, so the look-alikes live in C.)"""
    with _conn(db) as c:
        a, b, third = _company(c, "A"), _company(c, "B"), _company(c, "C")
        emp_view = _permission(c, "EMPLOYEE.VIEW")
        leave_view = _permission(c, "LEAVE.VIEW")
        roles: dict[str, uuid.UUID] = {}
        for co, tag in ((a, "a"), (b, "b")):
            for code in ("COMPANY_ADMIN", "HR_ADMIN", "BRANCH_MANAGER", "EMPLOYEE"):
                roles[f"{code}_{tag}"] = _role(c, co, code)
        roles["custom_admin_c"] = _role(c, third, "COMPANY_ADMIN", system=False)
        roles["deleted_hr_c"] = _role(c, third, "HR_ADMIN", deleted=True)
        roles["global_admin"] = _role(c, None, "COMPANY_ADMIN")
        for key, role in roles.items():
            _grant(c, role, emp_view)
            if key.startswith(("HR_ADMIN", "COMPANY_ADMIN")):
                _grant(c, role, leave_view)
        return {
            "a": a,
            "b": b,
            "c": third,
            "roles": roles,
            "emp_view": emp_view,
            "leave_view": leave_view,
        }


def _automation_grants(db: str) -> set[tuple[uuid.UUID, str, str]]:
    with _conn(db) as c:
        rows = c.execute(
            "SELECT rp.role_id, p.code, rp.data_scope FROM role_permission rp "
            "JOIN permission p ON p.id = rp.permission_id WHERE p.code LIKE 'AUTOMATION.%'"
        ).fetchall()
    return {(r[0], r[1], r[2]) for r in rows}


def _digest(db: str, sql: str) -> tuple[int, str]:
    """A count and an order-independent hash of whatever `sql` selects (a text column per row)."""
    with _conn(db) as c:
        row = c.execute(
            f"SELECT count(*), coalesce(md5(string_agg(x, '|' ORDER BY x)), '') FROM ({sql}) s(x)"
        ).fetchone()
    assert row is not None
    return int(row[0]), str(row[1])


#: Everything that existed before, apart from the Automation codes, must never change.
UNRELATED = {
    "company": "SELECT to_jsonb(t)::text FROM company t",
    "role": "SELECT to_jsonb(t)::text FROM role t",
    "permission": "SELECT to_jsonb(t)::text FROM permission t WHERE code NOT LIKE 'AUTOMATION.%'",
    "role_permission": (
        "SELECT to_jsonb(rp)::text FROM role_permission rp JOIN permission p "
        "ON p.id = rp.permission_id WHERE p.code NOT LIKE 'AUTOMATION.%'"
    ),
}


def _unrelated(db: str) -> dict[str, tuple[int, str]]:
    return {name: _digest(db, sql) for name, sql in UNRELATED.items()}


def _policies(db: str) -> set[tuple[str, str, str]]:
    """Every RLS policy outside the Automation tables: (table, policy, expression)."""
    with _conn(db) as c:
        rows = c.execute(
            "SELECT tablename, policyname, coalesce(qual, '') || '/' || coalesce(with_check, '') "
            "FROM pg_policies WHERE tablename NOT LIKE 'automation_%'"
        ).fetchall()
    return {(r[0], r[1], r[2]) for r in rows}


def _rls_flags(db: str) -> dict[str, tuple[bool, bool]]:
    with _conn(db) as c:
        rows = c.execute(
            "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
            "WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace "
            "AND relname NOT LIKE 'automation_%'"
        ).fetchall()
    return {r[0]: (r[1], r[2]) for r in rows}


def _tables_present(db: str) -> set[str]:
    with _conn(db) as c:
        rows = c.execute(
            "SELECT relname FROM pg_class WHERE relkind = 'r' AND relname LIKE 'automation_%'"
        ).fetchall()
    return {r[0] for r in rows}


def _runtime_url(db: str) -> str:
    parts = urlsplit(_admin_url())
    return _plain(
        urlunsplit(
            parts._replace(
                netloc=f"hrms_app:migtest-only@{parts.hostname}:{parts.port}", path=f"/{db}"
            )
        )
    )


def test_u1_clean_upgrade_creates_the_tables_with_forced_rls_and_the_permissions(
    scratch: str,
) -> None:
    rc, out = _upgrade(scratch)
    assert rc == 0, out[-2000:]
    assert _version(scratch) == REV
    assert _tables_present(scratch) == set(TABLES)
    with _conn(scratch) as c:
        for table in TABLES:
            assert c.execute(
                "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = %s",
                (table,),
            ).fetchone() == (True, True), table
            assert c.execute(
                "SELECT count(*) FROM pg_policies WHERE tablename = %s AND policyname = 'tenant_isolation'",
                (table,),
            ).fetchone() == (1,), table
        fks = {
            r[0]
            for r in c.execute(
                "SELECT conname FROM pg_constraint WHERE conname IN "
                "('automation_execution_rule_tenant_fkey', 'automation_action_execution_execution_tenant_fkey')"
            ).fetchall()
        }
        assert len(fks) == 2
        check = c.execute(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = 'automation_action_execution_action_check'"
        ).fetchone()
        assert check is not None and "notify_in_app" in check[0] and "email" not in check[0].lower()
        assert c.execute(
            "SELECT count(*) FROM permission WHERE code = ANY(%s)", (list(CODES),)
        ).fetchone() == (2,)


def test_u2_the_backfill_grants_only_system_admin_and_hr_roles(scratch: str) -> None:
    s = _seed(scratch)
    rc, out = _upgrade(scratch)
    assert rc == 0, out[-2000:]
    r = s["roles"]
    expected: set[tuple[uuid.UUID, str, str]] = set()
    with _conn(scratch) as c:
        perm = {
            row[0]: row[1]
            for row in c.execute("SELECT code, id FROM permission WHERE code LIKE 'AUTOMATION.%'")
        }
    got = _automation_grants(scratch)
    for role in (r["COMPANY_ADMIN_a"], r["COMPANY_ADMIN_b"], r["global_admin"]):
        expected |= {(role, "AUTOMATION.VIEW", "COMPANY"), (role, "AUTOMATION.MANAGE", "COMPANY")}
    for role in (r["HR_ADMIN_a"], r["HR_ADMIN_b"]):
        expected |= {(role, "AUTOMATION.VIEW", "COMPANY")}
    assert got == expected
    assert set(perm) == set(CODES)
    # Not granted: branch managers, employees, a custom role with an admin code, deleted roles.
    granted_roles = {g[0] for g in got}
    for none in (
        "BRANCH_MANAGER_a",
        "BRANCH_MANAGER_b",
        "EMPLOYEE_a",
        "EMPLOYEE_b",
        "custom_admin_c",
        "deleted_hr_c",
    ):
        assert r[none] not in granted_roles, none


def test_u3_nothing_that_existed_changes_and_no_policy_is_weakened(scratch: str) -> None:
    _seed(scratch)
    before = _unrelated(scratch)
    policies, flags = _policies(scratch), _rls_flags(scratch)
    assert before["role"][0] > 0 and before["role_permission"][0] > 0
    rc, out = _upgrade(scratch)
    assert rc == 0, out[-2000:]
    assert _unrelated(scratch) == before
    assert _policies(scratch) == policies
    assert _rls_flags(scratch) == flags


def test_u4_downgrade_removes_only_automation_and_keeps_everything_else(scratch: str) -> None:
    s = _seed(scratch)
    before = _unrelated(scratch)
    policies, flags = _policies(scratch), _rls_flags(scratch)
    rc, out = _upgrade(scratch)
    assert rc == 0, out[-2000:]
    with _conn(scratch) as c:  # a custom role granted an Automation code after the upgrade
        view = c.execute("SELECT id FROM permission WHERE code = 'AUTOMATION.VIEW'").fetchone()
        assert view is not None
        _grant(c, s["roles"]["custom_admin_c"], view[0])
    assert any(g[0] == s["roles"]["custom_admin_c"] for g in _automation_grants(scratch))
    rc, out = _downgrade(scratch)
    assert rc == 0, out[-2000:]
    assert _version(scratch) == REV_BEFORE
    assert _tables_present(scratch) == set()
    assert _automation_grants(scratch) == set()  # the custom role's grant goes too (documented)
    with _conn(scratch) as c:
        assert c.execute(
            "SELECT count(*) FROM permission WHERE code LIKE 'AUTOMATION.%'"
        ).fetchone() == (0,)
    assert _unrelated(scratch) == before
    assert _policies(scratch) == policies
    assert _rls_flags(scratch) == flags


def test_u5_reupgrade_restores_the_same_state_and_is_idempotent(scratch: str) -> None:
    s = _seed(scratch)
    rc, out = _upgrade(scratch)
    assert rc == 0, out[-2000:]
    first = _automation_grants(scratch)
    rc, out = _downgrade(scratch)
    assert rc == 0, out[-2000:]
    # A permission row and a grant that already exist before the second upgrade.
    with _conn(scratch) as c:
        view = _permission(c, "AUTOMATION.VIEW")
        _grant(c, s["roles"]["COMPANY_ADMIN_a"], view)
    rc, out = _upgrade(scratch)
    assert rc == 0, out[-2000:]
    assert _version(scratch) == REV
    assert _automation_grants(scratch) == first
    with _conn(scratch) as c:
        assert c.execute(
            "SELECT count(*) FROM permission WHERE code = 'AUTOMATION.VIEW'"
        ).fetchone() == (1,)
        assert c.execute(
            "SELECT count(*) FROM role_permission rp JOIN permission p ON p.id = rp.permission_id "
            "WHERE p.code = 'AUTOMATION.VIEW' AND rp.role_id = %s",
            (s["roles"]["COMPANY_ADMIN_a"],),
        ).fetchone() == (1,)
    assert _tables_present(scratch) == set(TABLES)


def _two_companies_with_rules(db: str) -> dict[str, Any]:
    with _conn(db) as c:
        a, b = _company(c, "A"), _company(c, "B")
        rule_a = _insert(c, "automation_rule", company_id=a, template_code="PROBATION_ENDING")
        rule_b = _insert(c, "automation_rule", company_id=b, template_code="PROBATION_ENDING")
        ex_a = _insert(
            c,
            "automation_execution",
            company_id=a,
            rule_id=rule_a,
            idempotency_key="k1",
            subject_type="RULE",
            business_date="2026-11-30",
            status="PENDING",
        )
    return {"a": a, "b": b, "rule_a": rule_a, "rule_b": rule_b, "ex_a": ex_a}


def test_u6_the_runtime_role_is_unprivileged_and_isolated(scratch: str) -> None:
    rc, out = _upgrade(scratch)
    assert rc == 0, out[-2000:]
    s = _two_companies_with_rules(scratch)
    with psycopg.connect(_runtime_url(scratch), autocommit=True) as app:
        role = app.execute(
            "SELECT rolsuper, rolbypassrls, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname = current_user"
        ).fetchone()
        assert role == (False, False, False, False)
        assert app.execute("SELECT count(*) FROM automation_rule").fetchone() == (0,)  # no tenant
        app.execute("SELECT set_config('app.company_id', %s, false)", (str(s["a"]),))
        assert app.execute("SELECT DISTINCT company_id FROM automation_rule").fetchall() == [
            (s["a"],)
        ]
        with pytest.raises(pgerr.InsufficientPrivilege):  # cannot write the other company's rows
            app.execute(
                "INSERT INTO automation_rule (company_id, template_code) VALUES (%s, 'MISSING_PUNCH')",
                (s["b"],),
            )
        with pytest.raises(pgerr.InsufficientPrivilege):  # rules are never deleted
            app.execute("DELETE FROM automation_rule WHERE id = %s", (s["rule_a"],))
        with pytest.raises(pgerr.InsufficientPrivilege):
            app.execute("TRUNCATE automation_execution")
        # Executions may be deleted (retention), but only the tenant's own.
        assert app.execute(
            "DELETE FROM automation_execution WHERE id = %s RETURNING id", (s["ex_a"],)
        ).fetchall() == [(s["ex_a"],)]
        app.execute("SELECT set_config('app.company_id', %s, false)", (str(s["b"]),))
        assert app.execute("SELECT count(*) FROM automation_rule").fetchone() == (1,)


def test_u7_the_composite_keys_refuse_a_child_of_another_companys_parent(scratch: str) -> None:
    rc, out = _upgrade(scratch)
    assert rc == 0, out[-2000:]
    s = _two_companies_with_rules(scratch)
    with _conn(scratch, enforce=True) as c:  # owner role (bypasses RLS): the keys still hold
        with pytest.raises(pgerr.ForeignKeyViolation):
            c.execute(
                "INSERT INTO automation_execution (company_id, rule_id, idempotency_key, subject_type, business_date) "
                "VALUES (%s, %s, 'k2', 'RULE', '2026-11-30')",
                (s["a"], s["rule_b"]),  # company A execution, company B rule
            )
        with pytest.raises(pgerr.ForeignKeyViolation):
            c.execute(
                "INSERT INTO automation_action_execution (company_id, execution_id, action_code) "
                "VALUES (%s, %s, 'notify_in_app')",
                (s["b"], s["ex_a"]),  # company B action, company A execution
            )
        with pytest.raises(pgerr.CheckViolation):  # no email action
            c.execute(
                "INSERT INTO automation_action_execution (company_id, execution_id, action_code) "
                "VALUES (%s, %s, 'email')",
                (s["a"], s["ex_a"]),
            )


def test_u8_an_empty_database_upgrades_and_downgrades(scratch: str) -> None:
    rc, out = _upgrade(scratch)
    assert rc == 0, out[-2000:]
    assert _automation_grants(scratch) == set()
    rc, out = _downgrade(scratch)
    assert rc == 0, out[-2000:]
    assert _version(scratch) == REV_BEFORE
    assert _url_for(scratch)  # keeps the helper import honest
