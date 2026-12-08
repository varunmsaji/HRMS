# 21i — File Index: Web e2e and scripts



_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `e2e/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `global-setup.ts` | 53 | — | `globalSetup` |
| `policy-followers.e2e.ts` | 71 | — | — |
| `support.ts` | 229 | — | `API`, `PASSWORD`, `stackCmd`, `Hashes`, `rowHashes`, `api`, `dataOf`, `registerTenant` … (+4) |
| `work-calendar.e2e.ts` | 456 | — | — |

## `scripts/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `error-exposure-guard.ts` | 301 | CI guard: a raw error must not reach a user-facing surface, and a failure must not disappear. | `Violation`, `Allowed`, `ALLOWLIST`, `check`, `applyAllowlist`, `loadProgram`, `isProductionSource` |
| `generate-settings-guide.mjs` | 65 | Writes docs/user-guide/SETTINGS_GUIDE.md from the same content the in-app Settings Guide shows. | — |
| `landing-shots.cjs` | 57 | Regenerates the product screenshots on the landing page from a running local app. | — |

**Totals for this document:** 7 files, 1,232 lines.