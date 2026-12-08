# 00 — START HERE

> **What this is.** An internal engineering textbook for the HRMS platform (product brand strings in the code: "Krewoxa" in the web UI/Prometheus alert file, "Staff Spectrum HRMS" in the SMTP sender name — the repository folder is `staff-spectrum/HRMS`).
> **Basis.** Written from the actual source tree, not from earlier planning documents. Where an older document and the code disagree, the code wins and the disagreement is called out (see `22-ARCHITECTURE-DECISIONS-AND-TRADEOFFS.md`).
> **Audit snapshot.** Branch `test`, HEAD `87ccdf9 docs(audits): add DevOps audit (2026-11-25)`, with uncommitted work by someone else in the tree (shift-related files under `apps/api`, `apps/web`; new `docs/audits/SHIFT_*.md`). This handbook did not touch any of it. The only files created are under `docs/engineering-handbook/`.

---

## 1. How trustworthy is each statement? (the legend used everywhere)

| Mark | Meaning |
|---|---|
| ✅ **Verified** | I read the code (or ran a static extraction over it) and the statement matches it. File and line references are given where practical. |
| 🧮 **Generated** | Produced by a script that parses the source (`ast` for Python, regex for TS/Dart). Exact by construction for what the script looks at, but it cannot see runtime behaviour. |
| ⚠️ **Partial** | Implemented, but with documented limits, a stub, or behaviour I have only read at signature/docstring level. |
| 📋 **Planned / ADR only** | Described in `docs/` (ADRs, plans) but I could not find it in code. Do not rely on it existing. |
| ❓ **Unverified** | Taken from a document or inferred; not confirmed in code. |

Line numbers refer to the working tree at the snapshot above. The tree is being edited by others, so line numbers drift; function and class names are the stable handle.

## 2. What the system is, in 60 seconds

HRMS is a **multi-tenant SaaS for Indian-market human-resources management**: company/branch/department setup, employee records and onboarding, **shift-based attendance** (including face-verified punching on mobile), **leave** with an append-only ledger, **payroll** (salary structures → monthly pay runs with PF/ESI/PT/LWF/TDS), notifications, and a separate **platform console** for the operator who approves and suspends tenant companies.

It ships as three clients over one API:

```mermaid
flowchart LR
  subgraph Clients
    W[Next.js web app<br/>apps/web]
    M[Flutter mobile app<br/>apps/mobile]
  end
  W -- "HTTPS JSON /v1" --> A
  M -- "HTTPS JSON /v1" --> A
  subgraph Server
    A[FastAPI modular monolith<br/>apps/api]
    C[Celery worker + beat]
  end
  A --> P[(PostgreSQL 16<br/>row-level security)]
  A --> R[(Redis 7)]
  A --> S[(MinIO / S3 objects)]
  C --> P
  C --> R
  A -. optional .-> F[Face engine: Face++ / CompreFace / in-process open-source]
```

## 3. Reading order

If you have **one afternoon**: 01 → 03 → 04 → 12 → the "Tracing a request" part of 06.
If you are **joining the team**: the order below.

| # | Document | Purpose | Status |
|---|---|---|---|
| 1 | [01-APPLICATION-OVERVIEW](01-APPLICATION-OVERVIEW.md) | What it does, roles, modules, journeys | ✅ |
| 2 | [02-TECHNOLOGY-STACK](02-TECHNOLOGY-STACK.md) | Every technology, why, where | ✅ |
| 3 | [03-SYSTEM-ARCHITECTURE](03-SYSTEM-ARCHITECTURE.md) | Diagrams of the whole system | ✅ |
| 4 | [04-DATA-FLOW-AND-REQUEST-LIFECYCLE](04-DATA-FLOW-AND-REQUEST-LIFECYCLE.md) | Login, refresh, punch — traced line by line | ✅ |
| 5 | [06-BACKEND-DEEP-DIVE](06-BACKEND-DEEP-DIVE.md) | `app.py`, tenancy, sessions, RBAC, errors, idempotency, rate limit | ✅ (core) / ⚠️ (module internals) |
| 6 | [07-DATABASE-DEEP-DIVE](07-DATABASE-DEEP-DIVE.md) + [07b data dictionary](07b-DATA-DICTIONARY.md) | RLS, roles, migrations, every table | ✅ / 🧮 |
| 7 | [05-FRONTEND-DEEP-DIVE](05-FRONTEND-DEEP-DIVE.md) | Web + mobile architecture | ✅ (infrastructure) / ⚠️ (pages) |
| 8 | [08-API-REFERENCE](08-API-REFERENCE.md) | All 430 routes | 🧮 |
| 9 | [12-SECURITY-ARCHITECTURE](12-SECURITY-ARCHITECTURE.md) | What protects what, and the gaps | ✅ |
| 10 | [10-ADVANCED-MODULES](10-ADVANCED-MODULES.md) | Attendance engine, payroll engine | ✅ (structure & rules) / ⚠️ (all branches) |
| 11 | [11-AI-AND-ML-ARCHITECTURE](11-AI-AND-ML-ARCHITECTURE.md) | Face verification + liveness (the only "AI") | ✅ / ⚠️ |
| 12 | [13](13-ERROR-HANDLING-AND-OBSERVABILITY.md), [14](14-PERFORMANCE-AND-SCALABILITY.md), [15](15-DEVOPS-AND-INFRASTRUCTURE.md), [16](16-CICD-AND-GIT-WORKFLOW.md), [17](17-TESTING-AND-DEBUGGING.md) | Operations | ✅ / ⚠️ |
| 13 | [09 concepts](09-PROGRAMMING-CONCEPTS.md), [18 how-to](18-DEVELOPER-HOW-TO-GUIDES.md), [19 interview](19-INTERVIEW-AND-ARCHITECTURE-QUESTIONS.md), [20 roadmap](20-LEARNING-ROADMAP.md) | Learning | ✅ |
| 14 | [21 file index](21-FILE-BY-FILE-INDEX.md), [22 decisions](22-ARCHITECTURE-DECISIONS-AND-TRADEOFFS.md), [23 glossary](23-GLOSSARY.md), [99 coverage report](99-COVERAGE-REPORT.md) | Reference | 🧮 / ✅ |
| 15 | [24 leave](24-LEAVE-MODULE.md), [25 attendance orchestration](25-ATTENDANCE-ORCHESTRATION.md), [26 RLS catalog](26-RLS-CATALOG.md) | The three follow-up passes from doc 99 §5 gaps 1, 2 and 4 | ✅ |
| 16 | [27 employee](27-EMPLOYEE-MODULE.md) | Person, spell, placement, import, invite-to-login | ✅ |
| 17 | [28 onboarding](28-ONBOARDING.md) | Case state machine, public token, activation into an employee | ✅ |
| 18 | [29 organisation](29-ORGANISATION.md) | Registration, shift versions, calendar classification, policy precedence | ✅ |
| 19 | [30 notifications](30-NOTIFICATIONS.md) | In-app feed, approval fan-out, FCM as a best-effort nudge | ✅ |
| 20 | [31 platform](31-PLATFORM-CONSOLE.md), [32 health](32-HEALTH.md) | Operator lifecycle, separate token, live vs ready | ✅ |
| 21 | [33 payroll orchestration](33-PAYROLL-ORCHESTRATION.md) | Pay-run states, closed attendance, maker-checker, finalise | ✅ |
| 22 | [34 leave and attendance decisions](34-LEAVE-AND-ATTENDANCE-DECISIONS.md) | Cancel reversal, overtime recompute, what blocks a close | ✅ |
| 23 | [35 decision screens and repair](35-DECISION-SCREENS-AND-REPAIR.md) | Approver screen, calendar repair, rate, geofence, arrears | ✅ |

## 4. Important facts to know before you read anything else

1. **There is no LLM, vector database, semantic search, resume parser or payment gateway in this codebase.** I searched the API, web and mobile sources and dependency manifests. The only machine-learning features are *face recognition* and *face liveness* (see doc 11). The prompt that requested this handbook lists those other topics generically; they are marked "not present" rather than invented. (Searching for `llm` produces false hits on words like "enrollment".)
2. **The repo path moves.** It lives on `/media/varun/varunNN/...` where `NN` changes between mounts; some mounts show an empty `infra/` stub only. This audit used `/media/varun/varun29/work/staff-spectrum/HRMS`.
3. **Branch rules matter.** `main` is release-only; all edits happen on `test`; merges to `main` happen through a CI-gated PR (doc 16). Do not push to `main`.
4. **The backend is the authority.** The web app hides buttons using the permission list from `/auth/me`, but real enforcement is server-side (`core/rbac`) plus PostgreSQL row-level security.
5. **Migrations touching `apps/api/alembic/` always need a human merge** (doc 16).

## 5. Scale of the codebase (🧮 counted by script, excludes `node_modules`, build output, caches)

| Area | Files | Lines |
|---|---:|---:|
| API `src/hrms` (core+modules+shared+seed) | 436 | ≈ 117k |
| API Alembic migrations | 150 | 13,252 |
| API tests | 496 | 139,052 |
| Web `src` (app, components, lib) | 681 | ≈ 106k |
| Mobile `lib` | 241 | 50,470 |
| Mobile tests/tools | 131 | 22,178 |
| **All indexed source** | **2,026** | **453,101** |

Full per-file listing: [21-FILE-BY-FILE-INDEX](21-FILE-BY-FILE-INDEX.md).

## 6. Handbook progress tracker

| Chapter | State | Notes |
|---|---|---|
| 00–04, 06, 07, 08, 12, 15, 16 | **Written, verified against code** | Core architecture and flows |
| 05 Frontend | **Written (infrastructure level)** | Web API client, auth, CSP, mobile client read in full; individual pages are index-level only |
| 09, 18, 19, 20, 23 | **Written** | Concepts are tied to real files |
| 10 Advanced modules | **Attendance engine + payroll engine + face** covered | Leave formulas are [24](24-LEAVE-MODULE.md). Attendance orchestration is [25](25-ATTENDANCE-ORCHESTRATION.md). Still index-level: onboarding, employee_import, organisation calendar resolution, notification internals, platform console internals. |
| 11 AI/ML | Written | Face providers + liveness |
| 24 Leave | **Written from the service** | Accrual, year-end, comp-off, submit, approval debit, reconciliation rules. Router and repository bodies not read. |
| 25 Attendance orchestration | **Written from `calculate`, the input builder, recalc, and period close** | Regularization apply, overtime decision body, and validation buckets not read line by line. |
| 26 RLS catalog | **Queried on local `hrms_dev`** | 110 forced policies; identity result is in the chapter. Runtime suite not run. |
| 13, 14, 17 | Written | Observability and tests: structure verified, individual test files only indexed |
| 21 File index | 🧮 Complete for 2,026 source files | Purpose strings are from each file's own docstring; 'blank' = file has none |
| 99 Coverage report | Written | States exactly what was and was not verified |

See [99-COVERAGE-REPORT](99-COVERAGE-REPORT.md) for the honest list of gaps and a recommended next-pass plan.
