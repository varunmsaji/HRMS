"""F-01: who is told about a probation ending must be able to open that employee.

The probation reminder names the employee and the probation date, so it is employee information.
Recipients are therefore limited to people who (a) may act on the employee under the approvals'
branch rule and (b) may open the record under the employee screen's own visibility rule, and the
link in the message must work for every one of them. A company with two branches and several HR
users is built, the real engine runs as `hrms_app`, and the link of every notification is then
opened through the real `GET /v1/employees/{id}` as its recipient.
"""

from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any
from uuid import UUID

import jwt
import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tests.integration.branch_access_support import place_at_one_branch
from tests.integration.modules.automation import support as s

from hrms.modules.attendance.permissions import ATTENDANCE_PUNCH
from hrms.modules.automation import engine
from hrms.modules.identity.permissions import EMPLOYEE_VIEW

pytestmark = pytest.mark.asyncio

TYPE = "AUTOMATION_PROBATION_ENDING"
CONFIRM = "EMPLOYEE.CONFIRM"
RULE = {"local_time": "00:00", "lead_days": 7}


def _uid(headers: dict[str, str]) -> UUID:
    token = headers["Authorization"].split(" ", 1)[1]
    return UUID(jwt.decode(token, options={"verify_signature": False})["sub"])


@pytest.fixture
async def world(client: AsyncClient, admin_engine: AsyncEngine) -> AsyncIterator[s.World]:
    w = await s.make_world(client, admin_engine)
    try:
        yield w
    finally:
        await s.teardown(admin_engine, [w])


class Scene:
    """Two branches, one probation employee in each, one with no branch, the company
    administrator as everyone's reporting manager."""

    def __init__(self) -> None:
        self.branch_a: UUID
        self.branch_b: UUID
        self.alice: UUID  # branch A
        self.bob: UUID  # branch B
        self.nobody: UUID  # no branch


async def _scene(admin: AsyncEngine, w: s.World) -> Scene:
    sc = Scene()
    t = s.TODAY + timedelta(days=3)
    kw: dict[str, Any] = {"status": "PROBATION", "probation_end": t, "manager_id": w.manager_id}
    sc.alice = await s.add_employee(admin, w, "Alice Alpha", **kw)
    sc.bob = await s.add_employee(admin, w, "Bob Beta", **kw)
    sc.nobody = await s.add_employee(admin, w, "Nora Nobranch", **kw)
    sc.branch_a = await place_at_one_branch(w.company_id, [sc.alice])
    sc.branch_b = await place_at_one_branch(w.company_id, [sc.bob])
    await s.add_rule(admin, w, "PROBATION_ENDING", RULE)
    return sc


async def _told(admin: AsyncEngine, w: s.World, app_as_runtime_role: Any) -> dict[UUID, set[UUID]]:
    """user id -> employees that user was notified about."""
    async with app_as_runtime_role():
        await engine.run_company(w.company_id, now=s.NOW)
    out: dict[UUID, set[UUID]] = {}
    for row in await s.notes(admin, w.company_id, TYPE):
        out.setdefault(row.recipient_user_id, set()).add(row.entity_id)
    return out


async def test_branch_limited_hr_is_told_only_about_their_own_branches(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    sc = await _scene(admin_engine, world)
    hr_a = _uid(await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_a,)))
    hr_b = _uid(await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_b,)))
    hr_both = _uid(
        await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_a, sc.branch_b))
    )
    told = await _told(admin_engine, world, app_as_runtime_role)
    assert told[hr_a] == {sc.alice}  # Branch A only
    assert told[hr_b] == {sc.bob}
    assert told[hr_both] == {sc.alice, sc.bob}
    # The employee with no branch is nobody's branch: no branch-limited HR hears of them.
    assert all(sc.nobody not in told[u] for u in (hr_a, hr_b, hr_both))
    # The company administrator (everyone's reporting manager) hears of all of them.
    assert told[world.admin_user_id] == {sc.alice, sc.bob, sc.nobody}


async def test_no_text_about_an_employee_reaches_someone_who_cannot_open_them(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    sc = await _scene(admin_engine, world)
    hr_a = _uid(await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_a,)))
    await _told(admin_engine, world, app_as_runtime_role)
    rows = await s.notes(admin_engine, world.company_id, TYPE)
    mine = [r for r in rows if r.recipient_user_id == hr_a]
    assert {r.entity_id for r in mine} == {sc.alice}
    blob = " ".join(f"{r.title} {r.body} {r.action_url} {r.entity_id}" for r in mine)
    assert "Bob" not in blob and "Nora" not in blob
    assert str(sc.bob) not in blob and str(sc.nobody) not in blob


async def test_every_link_opens_for_the_person_who_received_it(
    world: s.World,
    admin_engine: AsyncEngine,
    client: AsyncClient,
    app_as_runtime_role: Any,
) -> None:
    sc = await _scene(admin_engine, world)
    hr_a_h = await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_a,))
    hr_b_h = await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_b,))
    wide_h, wide = await s.scoped_user(world, [CONFIRM, EMPLOYEE_VIEW])
    headers = {world.admin_user_id: world.headers, _uid(hr_a_h): hr_a_h, _uid(hr_b_h): hr_b_h}
    headers[wide] = wide_h
    async with app_as_runtime_role():
        await engine.run_company(world.company_id, now=s.NOW)
        rows = await s.notes(admin_engine, world.company_id, TYPE)
        assert {r.recipient_user_id for r in rows} == set(headers)
        for row in rows:
            assert row.action_url == f"/app/employees/{row.entity_id}"
            opened = await client.get(
                f"/v1/employees/{row.entity_id}", headers=headers[row.recipient_user_id]
            )
            assert opened.status_code == 200, (row.recipient_user_id, row.entity_id)
        # And the reverse: nobody was left out who could not have opened it anyway. Branch HR
        # cannot open the other branch's employee, so telling them would have been a dead link.
        refused = await client.get(f"/v1/employees/{sc.bob}", headers=hr_a_h)
        assert refused.status_code == 404


async def test_a_company_wide_confirmer_is_told_about_everyone(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    sc = await _scene(admin_engine, world)
    _, wide = await s.scoped_user(world, [CONFIRM, EMPLOYEE_VIEW])
    told = await _told(admin_engine, world, app_as_runtime_role)
    assert told[wide] == {sc.alice, sc.bob, sc.nobody}


async def test_a_confirmer_who_cannot_view_employees_is_not_told(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """Holding the confirm permission without employee visibility is not enough: the message
    would name an employee the person cannot open."""
    await _scene(admin_engine, world)
    _, blind = await s.scoped_user(world, [CONFIRM])
    told = await _told(admin_engine, world, app_as_runtime_role)
    assert blind not in told


async def test_hr_without_a_branch_assignment_is_told_nothing(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    """Fails closed, as everywhere else: an HR administrator with no branch sees no employees."""
    await _scene(admin_engine, world)
    hr = _uid(await s.hr_admin_user(admin_engine, world))
    told = await _told(admin_engine, world, app_as_runtime_role)
    assert hr not in told


async def test_a_removed_or_inactive_branch_assignment_stops_the_notices(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    sc = await _scene(admin_engine, world)
    removed = _uid(await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_a,)))
    closed = _uid(await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_b,)))
    intact = _uid(await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_a,)))
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE user_branch_access SET deleted_at = now() "
                "WHERE user_id = :u AND branch_id = :b"
            ),
            {"u": removed, "b": sc.branch_a},
        )
        await conn.execute(
            text("UPDATE branch SET is_active = false WHERE id = :b"), {"b": sc.branch_b}
        )
    told = await _told(admin_engine, world, app_as_runtime_role)
    assert removed not in told  # the assignment was withdrawn
    assert closed not in told  # the branch is no longer active
    assert told[intact] == {sc.alice}  # an unaffected HR still is told


async def test_a_branch_change_moves_who_is_told(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    sc = await _scene(admin_engine, world)
    hr_a = _uid(await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_a,)))
    hr_b = _uid(await s.hr_admin_user(admin_engine, world, branch_ids=(sc.branch_b,)))
    async with admin_engine.begin() as conn:  # Alice moves from branch A to branch B
        await conn.execute(
            text(
                "UPDATE employee_assignment SET branch_id = :b WHERE employee_id = :e "
                "AND effective_to IS NULL AND deleted_at IS NULL"
            ),
            {"b": sc.branch_b, "e": sc.alice},
        )
    told = await _told(admin_engine, world, app_as_runtime_role)
    assert hr_a not in told
    assert told[hr_b] == {sc.alice, sc.bob}


async def test_the_reporting_manager_is_told_when_they_can_open_the_employee(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    sc = await _scene(admin_engine, world)
    _, mgr_user = await s.scoped_user(world, [EMPLOYEE_VIEW], data_scope="REPORTEES")
    mgr = await s.add_employee(admin_engine, world, "Mia Manager", user_id=mgr_user)
    report = await s.add_employee(
        admin_engine,
        world,
        "Rhea Report",
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=2),
        manager_id=mgr,
    )
    told = await _told(admin_engine, world, app_as_runtime_role)
    assert told[mgr_user] == {report}  # their own report, and only that
    assert sc.alice not in told[mgr_user]


async def test_a_manager_who_cannot_view_employees_is_not_told(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await _scene(admin_engine, world)
    _, mgr_user = await s.scoped_user(world, [ATTENDANCE_PUNCH], data_scope="SELF")
    mgr = await s.add_employee(admin_engine, world, "Mark Manager", user_id=mgr_user)
    await s.add_employee(
        admin_engine,
        world,
        "Ria Report",
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=2),
        manager_id=mgr,
    )
    told = await _told(admin_engine, world, app_as_runtime_role)
    assert mgr_user not in told  # the link would be dead, and the text names the employee


async def test_an_employee_is_never_told_about_their_own_probation_even_with_company_scope(
    world: s.World, admin_engine: AsyncEngine, app_as_runtime_role: Any
) -> None:
    await _scene(admin_engine, world)
    _, user = await s.scoped_user(world, [CONFIRM, EMPLOYEE_VIEW])
    me = await s.add_employee(
        admin_engine,
        world,
        "Self Seeker",
        user_id=user,
        status="PROBATION",
        probation_end=s.TODAY + timedelta(days=2),
        manager_id=world.manager_id,
    )
    told = await _told(admin_engine, world, app_as_runtime_role)
    assert me not in told.get(user, set())
