# 21b — File Index: API module `health`

`apps/api/src/hrms/modules/health/`

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `src/hrms/modules/health/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `__init__.py` | 1 | — | — |
| `router.py` | 44 | — | `async health_check()`, `async liveness_check()`, `async readiness_check()` |
| `service.py` | 132 | — | `_log_dependency_failure()`, `class HealthData`, `class ReadinessData`, `class HealthService`, `async _check_database()`, `async _check_redis()`, `_check_storage_configured()`, `build_health_envelope()` … (+1) |
| `tasks.py` | 31 | — | `ping()`, `scheduler_heartbeat()` |

**Totals for this document:** 4 files, 208 lines.