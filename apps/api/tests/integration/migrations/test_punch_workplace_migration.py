"""Migration `20261223100000` (the workplace on a punch), proved on a scratch database: the backfill
takes only punches evaluated INSIDE a workplace, in every company, and the new constraints hold."""

import uuid
from collections.abc import Iterator

import psycopg
import pytest
from psycopg import errors as pgerr

from .test_b13_migrations import _admin, _alembic, _company, _conn, _insert
from .test_shift_name_unique_migration import _prepare

REV_BEFORE = "20261223090000"
REV = "20261223100000"


@pytest.fixture
def scratch() -> Iterator[str]:
    name = f"pwmig_{uuid.uuid4().hex[:8]}"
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


def test_backfill_and_constraints(scratch: str) -> None:
    expected: dict[uuid.UUID, tuple[uuid.UUID | None, str | None]] = {}
    branches: dict[str, tuple[uuid.UUID, uuid.UUID]] = {}
    with _conn(scratch) as c:
        for tag in ("A", "B"):
            company = _company(c, tag)
            branch = _insert(c, "branch", company_id=company, name=f"Site {tag}")
            branches[tag] = (company, branch)
            for outcome in ("INSIDE", "OUTSIDE_GEOFENCE", None):
                punch = _insert(c, "punch", company_id=company, direction="IN", source="WEB")
                if outcome is not None:
                    _insert(
                        c,
                        "geofence_attempt",
                        company_id=company,
                        punch_id=punch,
                        direction="IN",
                        mode="OPTIONAL",
                        outcome=outcome,
                        accepted=True,
                        branch_id=branch,
                    )
                inside = outcome == "INSIDE"
                expected[punch] = (branch, f"Site {tag}") if inside else (None, None)

    rc, out = _alembic(scratch, "upgrade", REV)
    assert rc == 0, out[-2000:]
    with _conn(scratch, enforce=True) as c:
        rows = c.execute("SELECT id, workplace_branch_id, workplace_name FROM punch").fetchall()
        assert {r[0]: (r[1], r[2]) for r in rows} == expected

        bare = next(p for p, site in expected.items() if site == (None, None))
        company_of_bare = c.execute(
            "SELECT company_id FROM punch WHERE id = %s", (bare,)
        ).fetchone()
        assert company_of_bare is not None
        foreign = next(b for co, b in branches.values() if co != company_of_bare[0])
        _refused(c, pgerr.ForeignKeyViolation, bare, foreign, "Elsewhere")
        _refused(c, pgerr.CheckViolation, bare, None, "No branch")

    rc, out = _alembic(scratch, "downgrade", REV_BEFORE)
    assert rc == 0, out[-2000:]
    with _conn(scratch) as c:
        count = c.execute("SELECT count(*) FROM punch").fetchone()
        assert count is not None and count[0] == len(expected)


def _refused(
    c: psycopg.Connection[tuple[object, ...]],
    error: type[psycopg.Error],
    punch: uuid.UUID,
    branch: uuid.UUID | None,
    name: str,
) -> None:
    with pytest.raises(error):
        c.execute(
            "UPDATE punch SET workplace_branch_id = %s, workplace_name = %s WHERE id = %s",
            (branch, name, punch),
        )
