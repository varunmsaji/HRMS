"""Migration `20261224090000` (dates on extra workplaces), proved on a scratch database: existing
rows stay open-ended, the order check holds, and a downgrade never revives lapsed access."""

import uuid
from collections.abc import Iterator

import pytest
from psycopg import errors as pgerr

from .test_b13_migrations import _admin, _alembic, _company, _conn, _insert
from .test_shift_name_unique_migration import _prepare

REV_BEFORE = "20261223100000"
REV = "20261224090000"
TABLE = "employee_workplace_authorization"


@pytest.fixture
def scratch() -> Iterator[str]:
    name = f"wadmig_{uuid.uuid4().hex[:8]}"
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


def test_existing_rows_and_downgrade(scratch: str) -> None:
    with _conn(scratch) as c:
        company = _company(c, "A")
        old = _insert(c, TABLE, company_id=company)
    rc, out = _alembic(scratch, "upgrade", REV)
    assert rc == 0, out[-2000:]
    with _conn(scratch) as c:
        row = c.execute(f"SELECT effective_from, effective_to FROM {TABLE}").fetchall()
        assert row == [(None, None)]
        current = _insert(c, TABLE, company_id=company, effective_from="2020-01-01")
        _insert(c, TABLE, company_id=company, effective_to="2020-01-01")
        _insert(c, TABLE, company_id=company, effective_from="2999-01-01")
        with pytest.raises(pgerr.CheckViolation):
            _insert(
                c,
                TABLE,
                company_id=company,
                effective_from="2026-02-02",
                effective_to="2026-02-01",
            )
    rc, out = _alembic(scratch, "downgrade", REV_BEFORE)
    assert rc == 0, out[-2000:]
    with _conn(scratch) as c:
        assert {r[0] for r in c.execute(f"SELECT id FROM {TABLE}").fetchall()} == {old, current}
