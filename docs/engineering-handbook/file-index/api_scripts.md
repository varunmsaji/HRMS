# 21e — File Index: API scripts

`apps/api/scripts/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `scripts/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `attendance_mark_credit_dry_run.py` | 344 | R-2 (owner decision D-01b) - late / early mark credit: | `_frac()`, `_transition()`, `async _fingerprint()`, `async _companies()`, `async _company_rows()`, `_write_csv()`, `_summarise()`, `async main()` |
| `check_error_exposure.py` | 262 | CI guard: an exception's own text must not be copied into something a user can see. | `class Allowed`, `class Violation`, `_is_tainted()`, `_names()`, `_is_logging_call()`, `_is_error_class_call()`, `_handler_findings()`, `_dedupe()` … (+3) |
| `create_platform_admin.py` | 74 | Create (or reset the password of) a platform super admin. | `async main()` |
| `provision_encryption_key.py` | 43 | RELEASE_HARDENING_PHASE_3B — the one-time operator step DATA-01's own plan documented but never shipped a runnable entrypoint for (`core/crypto/provisioning.py`'s own docstring: | `async main()` |
| `seed.py` | 30 | Seed B1 identity foundation data (demo companies, users, RBAC). | `async main()` |
| `seed_mock_breaks_recalc.py` | 48 | Run the attendance engine over the days `seed_company_mock_breaks.sql` wrote break events for, so the engine writes the break rows (and any excess-break flags). | `async main()` |
| `seed_mock_overtime_apply.py` | 135 | Finish `seed_company_mock_overtime.sql`: | `async main()` |
| `seed_mock_payroll.py` | 925 | Mock payroll history for the company behind varunmsaji@gmail.com (Varun Company), LOCAL DEV ONLY. | `h()`, `log()`, `class Api`, `async token_for()`, `async backfill_days()`, `async write_punches()`, `_punch_rows()`, `async calculate_days()` … (+13) |
| `seed_mock_swaps.py` | 154 | Mock shift-swap requests for the company behind varunmsaji@gmail.com (Varun Company), LOCAL DEV ONLY, made through the running API (http://localhost:8000) so the roster, audit trail, notifications and recalculation requests are exactly what the app writes: | `async main()` |
| `seed_plans.py` | 30 | Seed the platform plan catalogue (plan + plan_feature). | `async main()` |

## `scripts/face/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `fetch_opensource_assets.py` | 39 | Provision the open-source face engine's model files (YuNet + SFace) into a directory. | `main()` |
| `provider_benchmark.py` | 172 | Provider-level latency / concurrency benchmark for the face providers. | `pct()`, `async drive()`, `load_images()`, `async run()`, `main()` |

## `scripts/liveness/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `build_minifasnet_assets.py` | 185 | Builds the face-liveness model assets (`models/liveness/minifasnet-v1/`) from pinned upstream sources. | `_sha256()`, `_download()`, `main()` |
| `evaluate_captures.py` | 125 | Measure the liveness engine on a labelled, consented capture set (staging gate B-21). | `class Tally`, `rates()`, `percentile()`, `async evaluate()`, `main()` |
| `summarise_trials.py` | 351 | Summarise end-to-end face-attendance trial results (staging gate, docs/operations/ FACE_ATTENDANCE_STAGING_READINESS_PLAN.md §C). | `class TrialsError`, `wilson()`, `percentile()`, `load()`, `check_split_discipline()`, `_rate()`, `_participant_bootstrap()`, `_latency()` … (+5) |
| `verify_assets.py` | 56 | Verify (and optionally exercise) the face-liveness model assets. | `main()` |

**Totals for this document:** 16 files, 2,973 lines.