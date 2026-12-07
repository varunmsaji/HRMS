# 23 — Glossary

Terms as used **in this codebase**. Code-comment shorthand IDs (e.g. `SEC-06`, `WD-29`, `DEF-B10-01`) are references to audit/decision documents under `docs/`; search the ID in the repo to find the rationale.

## Business / HR
| Term | Meaning here |
|---|---|
| **Tenant / Company** | A customer organisation; row in `company`; all business data hangs off `company_id` |
| **Legal entity** | A registered employing entity within a company; payroll and attendance periods are per legal entity; employees have `employment` stints per entity |
| **Branch / Department / Designation / Grade** | Org masters (`modules/organisation`); an employee's placement is an effective-dated `employee_assignment` |
| **Assignment** | The time-versioned record of employee ↔ branch/department/designation/grade/manager/shift |
| **Shift** | Working-time template; types **FIXED**, **FLEXIBLE** (core hours), **SPLIT** (duty blocks); versioned (`shift_version`) |
| **Roster** | Per-employee, per-date schedule override (`shift_roster`); may mark week-off or holiday-working |
| **Punch** | An IN or OUT event (`punch`), append-only fact; sources WEB, FACE, ADMIN, regularization, device/API |
| **Attendance day** | The calculated outcome for one employee-date (`attendance_day`) |
| **Attendance status** | PRESENT, HALF_DAY, ABSENT, INCOMPLETE, NOT_EXPECTED, NOT_JOINED, EXITED, ON_DUTY, LEAVE, CONFIG_ERROR … (engine) |
| **LOP** | Loss of pay: unpaid fraction of a day |
| **Grace** | Minutes tolerated before a late/early mark |
| **Hour band / late band / early-departure band** | Policy tables mapping worked/late/early minutes to PRESENT/HALF_DAY/ABSENT |
| **Mark credit ceiling** | Max minutes a late/early mark may credit to the hour-band lookup (default 59) |
| **Regularization** | Employee/HR correction request that creates synthetic punches after approval |
| **On-duty (OD)** | Approved off-site work counted as present |
| **Weekly off / half weekly off** | Recurring days off; half-day variant credits the off half as paid |
| **Overtime (OT)** | Worked beyond schedule; detected vs approved; classes NORMAL/WEEKLY_OFF/HOLIDAY/NIGHT; multipliers from OT policy |
| **Comp-off** | Compensatory leave earned from off-day work |
| **Attendance period** | Month/range per legal entity that can be **closed** (freezes summaries) and **reopened** |
| **Leave ledger** | Append-only entries (accrual, deduction, adjustment, encashment, carry-forward); balance = sum |
| **Approval stage** | MANAGER → HOD → HR chain for leave |
| **Pay run** | Monthly payroll batch: DRAFT → INPUTS_LOCKED → COMPUTED → APPROVED → FINALISED → PAID |
| **Maker–checker (D9)** | The person who computed a run cannot approve it |
| **Arrears** | Differences from earlier finalised months paid in the current run (`ARR_<component>`) |
| **PF / EPF / EPS / EDLI / VPF** | Provident fund contributions (employee/employer split, pension scheme, insurance, voluntary) |
| **ESI** | Employees' State Insurance contribution |
| **PT** | Professional tax (state slabs) |
| **LWF** | Labour welfare fund |
| **TDS** | Tax deducted at source on salary (new regime only in v1) |
| **Paise / minor units** | 1/100 rupee; money stored as integers |
| **CTC** | Cost to company (annual package); structure lines split it |
| **Payslip** | Employee-facing view of a finalised pay-run employee's lines |
| **Bank advice** | Payment file for a finalised run; full account numbers; COMPANY_ADMIN only |
| **Onboarding case** | Pre-joining workflow with sections, documents, HR review; accessed by public token |
| **Account invite** | Token link that lets staff/employees set up login |
| **Platform admin / console** | Operator-level login to approve/suspend companies; separate from tenant users |
| **Company status** | PENDING_APPROVAL, TRIAL/ACTIVE, SUSPENDED, REJECTED, TERMINATED (read-only / blocked rules in `company_access`) |

## Architecture / backend
| Term | Meaning |
|---|---|
| **Modular monolith** | One deployable, strictly separated modules |
| **Envelope** | Standard response wrapper: `{data, meta}`, list adds `pagination`; errors `{error:{…}}` |
| **DataScope** | Set of levels (SELF/REPORTEES/REPORTEE_TREE/BRANCH/ASSIGNED_BRANCHES/COMPANY) a permission grant gives |
| **Permission code** | String `FAMILY.ACTION`, e.g. `LEAVE.TYPE_MANAGE` |
| **Dependency (FastAPI)** | Function resolved per request via `Depends` |
| **GUC** | PostgreSQL "grand unified configuration" variable; here `app.company_id` |
| **RLS** | Row-level security |
| **`hrms` / `hrms_app`** | Owner/migration DB role vs runtime role without BYPASSRLS |
| **Advisory lock** | Application-defined PG lock (`pg_advisory_xact_lock`) |
| **SAVEPOINT** | Nested transaction (`begin_nested`) |
| **Idempotency key** | Client token making a retried write safe |
| **Outbox** | Durable DB row representing a message to deliver after commit (e-mail) |
| **Post-commit action** | In-memory deferred call after commit; at-most-once |
| **Fan-out task** | Task whose job is to enqueue per-company tasks |
| **Beat** | Celery's scheduler |
| **Sweep** | Idempotent periodic task that catches up missed work |
| **Fail closed** | On doubt, deny |
| **Oracle (security)** | An observable difference that leaks secrets (e.g. different login errors) |
| **Request id** | `X-Request-Id` correlation id; also `audit_log.request_id` |
| **Reference (`ERR-XXXXXXXX`)** | Short support code derived from request id for 5xx |
| **Security event** | Structured log line `security.*` for detection (login.failed, …) |
| **Engine version** | Integer identifying attendance algorithm version; stored per day |
| **Computation snapshot** | JSON of inputs/decisions stored with a calculated day |
| **Trace (payroll)** | Per-line JSON of formula, inputs and parts |
| **Effective dating** | Rows valid for a date range; history preserved |
| **DEK / master key / AAD** | Data-encryption key / key that wraps DEKs / additional authenticated data binding ciphertext to its context |
| **Nonce** | Per-encryption random value (12 bytes) |
| **Contract fixtures** | JSON exported from API schemas and consumed by mobile tests |

## Face / AI
| Term | Meaning |
|---|---|
| **Enrollment (window)** | Time-boxed period to capture reference faces; needs HR approval |
| **Provider (face)** | Engine that matches faces: Face++, CompreFace, Azure, open-source (YuNet+SFace) |
| **Shadow provider** | Second engine run for observation only |
| **Liveness (PAD)** | Presentation-attack detection: real face vs photo/screen |
| **MiniFASNet** | The anti-spoofing model used (Silent-Face-Anti-Spoofing) |
| **Embedding / cosine similarity** | Vector representing a face / dot product of normalised vectors |
| **Replay (capture)** | Re-submitting earlier frames; detected via SHA-256 digests |

## Frontend
| Term | Meaning |
|---|---|
| **App Router** | Next.js file-system routing under `src/app` |
| **Nonce / CSP** | Per-response script token / Content-Security-Policy |
| **Web Lock** | Browser API (`navigator.locks`) used to serialise refresh across tabs |
| **Provider (React)** | Context provider (`AuthProvider`, `ToastProvider`) |
| **Riverpod provider** | Dart DI/state unit |
| **Surface (mobile)** | Employee vs manager/admin UI mode |

## Ops
| Term | Meaning |
|---|---|
| **VPS** | Single Hostinger virtual server hosting the Compose stack |
| **Profile (compose)** | Optional service group: `tools` (migrate), `compreface` |
| **RPO / RTO** | Max data loss / time to restore |
| **AOF** | Redis append-only file persistence |
| **age / rclone** | Encryption tool / cloud sync tool used by backups |
| **Heartbeat** | Beat-written Redis key proving the scheduler path is alive |

## Repository conventions
| Term | Meaning |
|---|---|
| **`test` branch** | Working branch; PR → `main` |
| **Protected paths** | `.github/`, `.gitleaks.toml`, `AGENTS.md`, `CLAUDE.md`, `apps/api/alembic/` — human merge |
| **Audit IDs** | `SEC-*` security, `OPS-*` ops, `LOG-*` logging, `DEF-*` defects, `PAY-*` payroll, `WD-*`/`AR-*`/`SH-*` attendance/shift decisions, `ED-*` employee decisions, `DATA-*` data protection |
