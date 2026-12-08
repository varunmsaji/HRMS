# 21 — File-by-File Index 🧮

> **Scope.** Every hand-written source file under `apps/api/{src,alembic,tests,scripts,entrypoints}`, `apps/web/{src,e2e,scripts}` and `apps/mobile/{lib,test,tool}`: **2,026 files, 453,101 lines**. Excluded: generated code, `node_modules`, `build/`, `.next`, caches, lock files, images/assets, native Android/iOS scaffolding, and `docs/`.
> **What each row is.** `Purpose` is the *first sentence of a doc comment the authors wrote* — the module docstring (Python), the leading or first-export doc comment (TS), or the doc comment on the class named like the file (Dart) — extracted mechanically, not paraphrased. `—` means no such comment was found (common for route `page.tsx` files and small components). `Defines` lists top-level classes/functions (Python), exports (TS) or classes (Dart). This tells you *what a file is for and where to look*; it is **not** a line-by-line explanation. Deep explanations of the business-critical files are in docs 04, 06, 10, 11, 12.
> **What is still missing** relative to the full brief (imports, callers, error handling per file): see doc 99.

| Document | Files | Lines |
|---|---:|---:|
| [21a — File Index: API core, shared, entrypoints, ops, seed](file-index/api_core.md) | 95 | 10,357 |
| [21b — File Index: API module `account_invite`](file-index/api_mod_account_invite.md) | 10 | 1,604 |
| [21b — File Index: API module `attendance`](file-index/api_mod_attendance.md) | 70 | 43,819 |
| [21b — File Index: API module `employee`](file-index/api_mod_employee.md) | 13 | 10,344 |
| [21b — File Index: API module `employee_import`](file-index/api_mod_employee_import.md) | 10 | 1,235 |
| [21b — File Index: API module `health`](file-index/api_mod_health.md) | 4 | 208 |
| [21b — File Index: API module `identity`](file-index/api_mod_identity.md) | 6 | 1,013 |
| [21b — File Index: API module `leave`](file-index/api_mod_leave.md) | 15 | 11,531 |
| [21b — File Index: API module `notification`](file-index/api_mod_notification.md) | 12 | 1,488 |
| [21b — File Index: API module `onboarding`](file-index/api_mod_onboarding.md) | 23 | 6,789 |
| [21b — File Index: API module `organisation`](file-index/api_mod_organisation.md) | 21 | 17,136 |
| [21b — File Index: API module `payroll`](file-index/api_mod_payroll.md) | 14 | 9,802 |
| [21b — File Index: API module `platform`](file-index/api_mod_platform.md) | 11 | 2,039 |
| [21c — File Index: Database migrations (Alembic)](file-index/api_migrations.md) | 150 | 13,252 |
| [21d — File Index: API tests](file-index/api_tests.md) | 496 | 139,052 |
| [21e — File Index: API scripts](file-index/api_scripts.md) | 16 | 2,973 |
| [21f — File Index: Web `src/app` (Next.js routes)](file-index/web_app.md) | 166 | 39,083 |
| [21g — File Index: Web `src/components`](file-index/web_components.md) | 308 | 45,487 |
| [21h — File Index: Web `src/lib`, `src/hooks`, middleware](file-index/web_lib.md) | 207 | 22,009 |
| [21i — File Index: Web e2e and scripts](file-index/web_e2e.md) | 7 | 1,232 |
| [21j — File Index: Mobile `lib` (Flutter)](file-index/mobile_lib.md) | 241 | 50,470 |
| [21k — File Index: Mobile `test` and `tool`](file-index/mobile_test.md) | 131 | 22,178 |

## Suggested way to use the index

1. Start at the module's `router.py` row → follow `service.py` → `repository.py` → `models.py`.
2. For a bug in a screen: web `src/app/app/<route>/page.tsx` → `src/components/<domain>/` → `src/lib/<domain>/use-*.ts` → `lib/api/client.ts`.
3. For a test: `apps/api/tests/{unit,integration,security}` mirrors module names.
