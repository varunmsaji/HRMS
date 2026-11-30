"""Shared set-up for the Automation Centre template and API tests.

`World` is one registered company with a manager (linked to the company administrator's login), an
employee with a login of their own, and helpers that seed attendance days, approval requests and
probation dates directly with the admin role. Seeding switches foreign-key triggers off for its own
transaction (`session_replication_role = replica`, a superuser setting the suite's admin role has)
because the rows it needs (policy versions, leave types) are irrelevant to the reads under test;
nothing under test runs with that setting.
"""

import json
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.modules.attendance.test_attendance_day import _register_tenant
from tests.integration.modules.attendance.test_attendance_security import (
    _cleanup_scoped_users,
    _create_permission_scoped_user,
)
from tests.integration.modules.organisation.test_registration_flow import _cleanup

NOW = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)
TODAY = date(2026, 11, 30)

_AUTOMATION_TABLES = ("automation_action_execution", "automation_execution", "automation_rule")
_SEEDED_TABLES = (
    "attendance_day",
    "attendance_regularization_request",
    "overtime_record",
    "leave_application",
)


@dataclass
class World:
    company_id: UUID
    headers: dict[str, str]
    admin_user_id: UUID
    manager_id: UUID  # employee, login = the company administrator
    worker_id: UUID  # employee, login = worker_user_id, reports to the manager
    worker_user_id: UUID
    user_id: UUID | None
    employees: list[UUID] = field(default_factory=list)
    scoped: list[tuple[dict[str, str], UUID]] = field(default_factory=list)


async def add_employee(
    admin: AsyncEngine,
    world: World,
    name: str,
    *,
    user_id: UUID | None = None,
    status: str = "ACTIVE",
    probation_end: date | None = None,
    manager_id: UUID | None = None,
) -> UUID:
    emp = uuid4()
    async with admin.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        await conn.execute(
            text(
                "INSERT INTO employee (id, company_id, employee_code, first_name, status, "
                "user_id, updated_at) VALUES (:i, :c, :code, :n, :st, :u, now())"
            ),
            {
                "i": emp,
                "c": world.company_id,
                "code": f"T{emp.hex[:8]}",
                "n": name,
                "st": status,
                "u": user_id,
            },
        )
        await conn.execute(
            text(
                "INSERT INTO employment (id, company_id, employee_id, legal_entity_id, "
                "joining_date, probation_end_date, updated_at) "
                "VALUES (gen_random_uuid(), :c, :i, :le, DATE '2026-01-01', :pe, now())"
            ),
            {"c": world.company_id, "i": emp, "le": uuid4(), "pe": probation_end},
        )
        await conn.execute(
            text(
                "INSERT INTO employee_assignment (id, company_id, employee_id, effective_from, "
                "reporting_manager_id, updated_at) "
                "VALUES (gen_random_uuid(), :c, :i, DATE '2026-01-01', :m, now())"
            ),
            {"c": world.company_id, "i": emp, "m": manager_id},
        )
    world.employees.append(emp)
    return emp


async def make_world(client: AsyncClient, admin: AsyncEngine, *, timezone: str = "UTC") -> World:
    headers, company_id, user_id = await _register_tenant(client)
    assert user_id is not None
    async with admin.begin() as conn:
        await conn.execute(
            text("UPDATE company SET timezone = :tz WHERE id = :c"),
            {"tz": timezone, "c": company_id},
        )
    from hrms.modules.attendance.permissions import ATTENDANCE_PUNCH

    worker_headers, worker_user = await _create_permission_scoped_user(
        company_id=company_id, permission_codes=[ATTENDANCE_PUNCH], data_scope="SELF"
    )
    world = World(
        company_id=company_id,
        headers=headers,
        admin_user_id=user_id,
        manager_id=uuid4(),
        worker_id=uuid4(),
        worker_user_id=worker_user,
        user_id=user_id,
        scoped=[(worker_headers, worker_user)],
    )
    world.manager_id = await add_employee(admin, world, "Maya Manager", user_id=user_id)
    world.worker_id = await add_employee(
        admin, world, "Wanda Worker", user_id=worker_user, manager_id=world.manager_id
    )
    return world


async def scoped_user(
    world: World, permissions: list[str], data_scope: str = "COMPANY"
) -> tuple[dict[str, str], UUID]:
    made = await _create_permission_scoped_user(
        company_id=world.company_id, permission_codes=permissions, data_scope=data_scope
    )
    world.scoped.append(made)
    return made


async def hr_admin_user(
    admin: AsyncEngine,
    world: World,
    *,
    role_code: str = "HR_ADMIN",
    extra_permissions: tuple[str, ...] = (),
    branched: bool = False,
    branch_ids: tuple[UUID, ...] = (),
) -> dict[str, str]:
    """A login holding the company's real system `HR_ADMIN` role (not a test role).

    `role_code="BRANCH_MANAGER"` gives the other branch-restricted role: the company's own
    system role when it has one, else a system role of that code, granted `AUTOMATION.VIEW`.
    `extra_permissions` adds company-scope grants to that role, to prove that holding a permission
    does not unlock what the branch restriction withholds. `branched=True` assigns the user one
    branch (`user_branch_access`): a branch-limited HR administrator rather than a company-wide
    one. `branch_ids` assigns existing branches instead."""
    from hrms.core.auth.jwt import create_access_token
    from hrms.core.auth.passwords import hash_password

    uid, sid, ucid = uuid4(), uuid4(), uuid4()
    async with admin.begin() as conn:
        role = (
            await conn.execute(
                text("SELECT id FROM role WHERE company_id = :c AND code = :code"),
                {"c": world.company_id, "code": role_code},
            )
        ).scalar_one_or_none()
        if role is None:
            role = (
                await conn.execute(
                    text(
                        "INSERT INTO role (id, company_id, code, name, is_system, updated_at) "
                        "VALUES (gen_random_uuid(), :c, :code, :code, true, now()) RETURNING id"
                    ),
                    {"c": world.company_id, "code": role_code},
                )
            ).scalar_one()
        for perm in ("AUTOMATION.VIEW", *extra_permissions):
            await conn.execute(
                text(
                    "INSERT INTO role_permission (role_id, permission_id, data_scope) "
                    "SELECT :r, id, 'COMPANY' FROM permission WHERE code = :p "
                    "ON CONFLICT (role_id, permission_id) DO NOTHING"
                ),
                {"r": role, "p": perm},
            )
        await conn.execute(
            text(
                'INSERT INTO "user" (id, email, password_hash, status, created_at, updated_at) '
                "VALUES (:i, :e, :p, 'ACTIVE', now(), now())"
            ),
            {
                "i": uid,
                "e": f"scoped-{uid.hex[:8]}@example.com",
                "p": hash_password("CorrectHorse9"),
            },
        )
        await conn.execute(
            text(
                "INSERT INTO user_company (id, user_id, company_id, is_primary, status, "
                "created_at, updated_at) VALUES (:i, :u, :c, true, 'ACTIVE', now(), now())"
            ),
            {"i": ucid, "u": uid, "c": world.company_id},
        )
        await conn.execute(
            text(
                "INSERT INTO user_role (id, user_company_id, role_id) "
                "VALUES (gen_random_uuid(), :u, :r)"
            ),
            {"u": ucid, "r": role},
        )
        await conn.execute(
            text(
                "INSERT INTO session (id, user_id, company_id, expires_at) "
                "VALUES (:s, :u, :c, now() + interval '1 day')"
            ),
            {"s": sid, "u": uid, "c": world.company_id},
        )
    if branched and not branch_ids:
        from tests.integration.branch_access_support import make_branch

        branch_ids = (await make_branch(world.company_id),)
    for branch_id in branch_ids:
        async with admin.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO user_branch_access (company_id, user_id, branch_id) "
                    "VALUES (:c, :u, :b)"
                ),
                {"c": world.company_id, "u": uid, "b": branch_id},
            )
    token = create_access_token(
        user_id=uid, company_id=world.company_id, session_id=sid, employee_id=None
    )
    return {"Authorization": f"Bearer {token}", "X-Company-Id": str(world.company_id)}


async def teardown(admin: AsyncEngine, worlds: list[World]) -> None:
    ids = [w.company_id for w in worlds]
    async with admin.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        for table in (*_AUTOMATION_TABLES, *_SEEDED_TABLES):
            await conn.execute(
                text(f"DELETE FROM {table} WHERE company_id = ANY(:i)"),  # noqa: S608
                {"i": ids},
            )
        for w in worlds:
            for table in ("employee_assignment", "employment"):
                await conn.execute(
                    text(f"DELETE FROM {table} WHERE employee_id = ANY(:e)"),  # noqa: S608
                    {"e": w.employees},
                )
        await conn.execute(text("DELETE FROM notification WHERE company_id = ANY(:i)"), {"i": ids})
        # Branches made for branch-limited HR users (`hr_admin_user(branched=True)`).
        for table in ("user_branch_access", "branch"):
            await conn.execute(
                text(f"DELETE FROM {table} WHERE company_id = ANY(:i)"),  # noqa: S608
                {"i": ids},
            )
        await conn.execute(
            text("DELETE FROM employee WHERE id = ANY(:e)"),
            {"e": [e for w in worlds for e in w.employees]},
        )
    await _cleanup_scoped_users()
    for w in worlds:
        await _cleanup(company_id=w.company_id, user_id=w.user_id)


# ------------------------------------------------------------------------------------- seeding


async def add_incomplete_day(
    admin: AsyncEngine,
    world: World,
    employee_id: UUID,
    day: date,
    *,
    status: str = "INCOMPLETE",
    locked: bool = False,
    calendar_day_type: str | None = None,
) -> None:
    async with admin.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        await conn.execute(
            text(
                "INSERT INTO attendance_day (id, company_id, employee_id, attendance_date, "
                "timezone, attendance_status, is_locked, calendar_day_type) "
                "VALUES (gen_random_uuid(), :c, :e, :d, 'UTC', :s, :l, :t)"
            ),
            {
                "c": world.company_id,
                "e": employee_id,
                "d": day,
                "s": status,
                "l": locked,
                "t": calendar_day_type,
            },
        )


async def add_regularization(
    admin: AsyncEngine,
    world: World,
    employee_id: UUID,
    *,
    age_days: int,
    status: str = "SUBMITTED",
    stage: str | None = "MANAGER",
    manager_id: UUID | None = None,
) -> UUID:
    rid = uuid4()
    async with admin.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        await conn.execute(
            text(
                "INSERT INTO attendance_regularization_request (id, company_id, employee_id, "
                "attendance_date, request_type, approval_chain, regularization_policy_version_id, "
                "submitted_at, status, approval_stage, resolved_approver_manager_id, updated_at) "
                "VALUES (:i, :c, :e, :ad, 'MISSING_PUNCH', 'MANAGER', "
                "gen_random_uuid(), :sub, :st, :stg, :m, now())"
            ),
            {
                "i": rid,
                "c": world.company_id,
                "e": employee_id,
                "ad": date(2026, 1, 1) + timedelta(days=rid.int % 300),  # one live request per day
                "sub": NOW - timedelta(days=age_days),
                "st": status,
                "stg": stage,
                "m": manager_id,
            },
        )
    return rid


async def add_overtime(
    admin: AsyncEngine, world: World, employee_id: UUID, *, age_days: int, stage: str = "HR"
) -> UUID:
    oid = uuid4()
    async with admin.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        await conn.execute(
            text(
                "INSERT INTO overtime_record (id, company_id, employee_id, attendance_day_id, "
                "attendance_date, overtime_policy_version_id, status, approval_chain, "
                "approval_stage, minutes_detected, created_at, updated_at) VALUES (:i, :c, :e, "
                "gen_random_uuid(), DATE '2026-11-20', gen_random_uuid(), 'PENDING', "
                "'MANAGER_THEN_HR', :stg, 90, :ts, now())"
            ),
            {
                "i": oid,
                "c": world.company_id,
                "e": employee_id,
                "stg": stage,
                "ts": NOW - timedelta(days=age_days),
            },
        )
    return oid


async def add_leave(
    admin: AsyncEngine,
    world: World,
    employee_id: UUID,
    *,
    age_days: int,
    manager_id: UUID,
) -> UUID:
    lid = uuid4()
    async with admin.begin() as conn:
        await conn.execute(text("SET LOCAL session_replication_role = replica"))
        await conn.execute(
            text(
                "INSERT INTO leave_application (id, company_id, employee_id, leave_type_id, "
                "leave_policy_version_id, start_date, end_date, total_days, approval_chain, "
                "submitted_at, status, approval_stage, resolved_approver_manager_id, updated_at) "
                "VALUES (:i, :c, :e, gen_random_uuid(), gen_random_uuid(), DATE '2026-12-10', "
                "DATE '2026-12-11', 2, 'MANAGER', :sub, 'SUBMITTED', 'MANAGER', :m, now())"
            ),
            {
                "i": lid,
                "c": world.company_id,
                "e": employee_id,
                "sub": NOW - timedelta(days=age_days),
                "m": manager_id,
            },
        )
    return lid


async def add_rule(
    admin: AsyncEngine,
    world: World,
    code: str,
    params: dict[str, Any] | None = None,
    *,
    enabled: bool = True,
) -> UUID:
    rid = uuid4()
    async with admin.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO automation_rule (id, company_id, template_code, enabled, params) "
                "VALUES (:i, :c, :code, :en, CAST(:p AS jsonb))"
            ),
            {
                "i": rid,
                "c": world.company_id,
                "code": code,
                "en": enabled,
                "p": json.dumps(params or {"local_time": "00:00"}),
            },
        )
    return rid


async def notes(admin: AsyncEngine, company_id: UUID, type_code: str) -> list[Any]:
    async with admin.connect() as conn:
        return list(
            (
                await conn.execute(
                    text(
                        "SELECT recipient_user_id, title, body, read_at, entity_id, action_url "
                        "FROM notification WHERE company_id = :c AND type = :t "
                        "ORDER BY created_at, id"
                    ),
                    {"c": company_id, "t": type_code},
                )
            ).all()
        )


async def count(admin: AsyncEngine, sql: str, **p: Any) -> int:
    async with admin.connect() as conn:
        return int((await conn.execute(text(sql), p)).scalar_one())
