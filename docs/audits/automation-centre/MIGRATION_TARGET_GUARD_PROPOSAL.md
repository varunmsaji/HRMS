# Migration-target guard: proposal (not implemented)

**Status: a proposal. `alembic/env.py` was not changed and no migration was run to write this.**

## What happened

`alembic/env.py` chooses the migration database as: the OS environment's `MIGRATIONS_DATABASE_URL`, else `MIGRATIONS_DATABASE_URL` in `.env`, else the application's `DATABASE_URL`. A command that exported only `DATABASE_URL` for a scratch database therefore ran against whatever `.env:17` names, here the shared `hrms_dev`, and applied the already-committed revision `20261126090000` there. Nothing printed which database was targeted.

## Proposed guard

1. **Say where it is going.** Before any command, print the effective host, port and database (password masked) and which of the three sources supplied it.
2. **Refuse a mismatch.** If `DATABASE_URL` and the chosen migration URL name different databases, stop unless `ALEMBIC_ALLOW_TARGET_MISMATCH=1`. This alone would have prevented the incident.
3. **Confirm a protected target.** For `hrms_dev` and any name matching a production pattern, require `ALEMBIC_CONFIRM_DATABASE=<exact name>`; otherwise stop.
4. **A wrapper.** `scripts/migrate --database <name> <alembic args>`: the database name is required and must equal the effective URL's, so a wrong source is caught before Alembic starts. Disposable-stack scripts use it.
5. **Tests.** A unit test over the pure decision function with fake environments: no database, no Alembic.
6. **Documentation.** One line in the test docs: a disposable stack must export `MIGRATIONS_DATABASE_URL` explicitly.

## Decision needed

Whether to implement it, and whether the protected-name list should be configuration or code. Until then every disposable-database command in this phase exports `MIGRATIONS_DATABASE_URL` explicitly and checks the name before running (`ABOUT TO MIGRATE: db=...`).
