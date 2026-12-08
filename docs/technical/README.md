# HRMS Technical Knowledge Base

**Purpose:** teach the whole HRMS application — how it is built, how data moves through it, and how to change it safely.
**Last verified:** 2026-12-08 against branch `test`, HEAD `d82a86e` plus the uncommitted working tree (see [Platform module note](#platform-module-note)).
**Method:** statements come from reading source files. Nothing here was verified by running tests, migrations or the app.

## How this relates to existing docs

The repository already has [`docs/engineering-handbook/`](../engineering-handbook/00-START-HERE.md) (36 documents, including a mechanical index of every source file) and 15 ADRs in [`docs/adr/`](../adr/README.md). This knowledge base does **not** copy them. It links to them, and it adds three things they lack: per-feature implementation walkthroughs, frontend/mobile architecture, and end-to-end workflows. Where a handbook or ADR claim disagrees with the code, the disagreement is recorded in the [Drift register](#drift-register).

Three kinds of material are kept apart, so you know what you are reading:

| Kind | What it answers | Where |
|---|---|---|
| Product | What does the application do, for whom? | `01-overview/application-overview.md`, later `05-features/*` §Overview |
| Technical architecture | How is it built and why? | `01-overview/`, `02-platform-systems/` |
| Developer learning | How do I trace, change, debug it? | walkthroughs and "Code navigation" tables in each page; later `09-developer-guide/` |

## Evidence labels

| Label | Meaning |
|---|---|
| **Verified** | Confirmed by reading the cited source file. |
| **Tested** | Confirmed by an executed test. *No tests have been executed for this knowledge base so far, so nothing is labelled Tested.* |
| **Inferred** | Reasonable reading of the code, not directly stated. |
| **Unverified** | Not confirmed (for example, taken from an existing doc only). |
| **Planned / Deprecated** | Described in docs but not implemented / no longer meant to be used. |
| **Inconsistent** | Two parts of the system or the docs disagree. |

Source references use `path:line` relative to the repository root. Where a page has already named a directory, a shorter path is used relative to it (for example `core/auth/jwt.py` means `apps/api/src/hrms/core/auth/jwt.py`, and `leave/tasks.py` means `apps/api/src/hrms/modules/leave/tasks.py`). Line numbers are as of the verification date and drift as files change; the function or class name is the stable anchor.

## Index

### Phase 1 — Architecture (written)

| Page | Contents |
|---|---|
| [Application overview](01-overview/application-overview.md) | What the product is, roles, modules, how web/mobile/API fit together |
| [System architecture](01-overview/system-architecture.md) | Runtime components, middleware stack, request lifecycle, deployment topology (with diagrams) |
| [Technology stack](01-overview/technology-stack.md) | Each technology: what, where, why (if documented), configuration |
| [Project structure](01-overview/project-structure.md) | Directory-by-directory guide |
| [Authentication and authorization](02-platform-systems/authentication-and-authorization.md) | Login, tokens, refresh rotation, lockout, RBAC, data scope, company lifecycle gate, frontend vs backend enforcement |
| [Multi-tenancy and data isolation](02-platform-systems/multi-tenancy.md) | Company model, tenant context, Postgres RLS, Celery context, known exceptions |

### Later phases (not yet written)

| Phase | Planned content |
|---|---|
| 2 | Backend patterns, database/ERDs, Celery beat schedule, shared infrastructure, integrations |
| 3 | Web architecture, mobile architecture, web/mobile parity |
| 4 | `05-features/`: attendance, leave, organisation, payroll, employee, onboarding, then automation, notification, platform, identity, account invite |
| 5 | Workflows, settings dependency map, business calculations |
| 6 | Developer guide: setup, adding features, debugging |
| 7 | Verification pass and `COVERAGE_REPORT.md` |

## Platform module note

On the verification date the working tree has **uncommitted changes** to `apps/api/src/hrms/modules/platform/` (a platform-admin role feature, with an untracked migration `20261208090000_platform_admin_role.py`). Anything about the platform console in this knowledge base describes the working tree, not a commit, and may change.

## Drift register

Disagreements between existing documentation and the code, found so far. Each should be re-checked when the relevant feature page is written.

| # | Existing claim | What the code shows | Source |
|---|---|---|---|
| D1 | [ADR-0007](../adr/0007-separate-ingestion-service.md) title and `docs/product` describe a separate ingestion service | `hrms/ingestion/routes.py` contains only `GET /ingestion/health` returning `{"status": "ok"}`. It is not registered in `create_app()`; only `apps/api/entrypoints/ingestion.py` mounts it (at `/v1`) on top of the normal app. So the "ingestion service" is, in code, the same API with one extra health route. No ingestion logic found. **Verified** as a stub. | `apps/api/src/hrms/ingestion/routes.py:1-7`, `apps/api/entrypoints/ingestion.py`, `apps/api/src/hrms/app.py:232-254` |
| D2 | `jwt_refresh_secret` setting exists | Refresh tokens are opaque random strings (`secrets.token_urlsafe(48)`) stored as SHA-256 hashes; no code read so far signs anything with `jwt_refresh_secret`. Whether the setting is used elsewhere: **Unverified**. | `core/config/settings.py:130`, `core/auth/tokens.py:5-10` |
| D3 | Comment in `core/auth/refresh_cookie.py` says "no TLS termination anywhere yet… Docker/Nginx/HTTPS is a later phase" | The repo now has `infra/nginx/` and `certbot` in `docker-compose.prod.yml`; the comment is out of date (the `Secure` logic itself is still correct). | `core/auth/refresh_cookie.py:11-19`, `docker-compose.prod.yml` |
| D4 | `core/auth/passwords.py` docstring says "intentionally simple until a dedicated password policy is defined" | The function also applies a common-password blocklist and a 128-char cap; the docstring is partly stale. Rules are documented correctly in the auth page. | `core/auth/passwords.py:26-42` |
| D5 | Handbook `26-RLS-CATALOG.md` counts (130 tables, 110 with RLS) | Taken from a live dev DB at migration head `20261125090000`. Repo now has later migrations (head file `20261208090000` is uncommitted). Counts may be out of date. **Unverified** until re-run. | `docs/engineering-handbook/26-RLS-CATALOG.md` |
