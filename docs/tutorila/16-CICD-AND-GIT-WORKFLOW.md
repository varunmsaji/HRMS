# 16 — CI/CD and Git Workflow

Sources read: `AGENTS.md`, `.github/workflows/ci.yml` (≈600 lines), `.github/workflows/auto-merge.yml`, `.gitleaks.toml`, `.git/hooks/pre-push` (local, not versioned). **Do not change this workflow** — it is documented here only.

## 1. Branch model ✅

| Branch | Role | Rules (from `AGENTS.md`) |
|---|---|---|
| `main` | Release branch | Nobody commits/pushes directly. A local `pre-push` hook refuses any push whose remote ref is `refs/heads/main`. Merges happen only via PR from `test`. |
| `test` | Working branch | **All edits happen here.** Never deleted. Pull with `git pull --ff-only origin test` before starting and before pushing. |
| `claude/*`, `dependabot/*` | Remote branches seen (`origin/claude/tender-gauss-5xrf9z`, Dependabot npm/uv PRs) | Tool-generated; not part of the human flow |

Other rules: stage files **by name** (no `git add .`/`-A`, so one agent's work is not swept into another's commit); never force-push or rewrite pushed history; never weaken a check (tests, lint, secret scan) to get green; if the tree has changes you did not make, leave them and tell the user.

> The pre-push hook is *local to a checkout* ("git does not copy hooks with the repository") — a fresh clone has no such protection; the human rule and the CI/auto-merge design are what actually guard `main`.

## 2. Journey of a change ✅

```mermaid
flowchart TD
  A[git status / branch --show-current → be on test] --> B[git pull --ff-only origin test]
  B --> C[edit code + tests]
  C --> D[run the checks for the apps you touched — see ci.yml commands]
  D --> E[git add <named files>; git commit]
  E --> F[git pull again; push test]
  F --> G[open / update PR test → main]
  G --> H[CI workflow runs on every push while PR open]
  H -->|fail| C
  H -->|pass| I{auto-merge.yml:<br/>changed files include .github/, .gitleaks.toml,<br/>AGENTS.md, CLAUDE.md, apps/api/alembic/ ?}
  I -->|no| J[gh pr merge --merge --match-head-commit TESTED_SHA<br/>then fast-forward test to the merge commit]
  I -->|yes| K[PR comment: 'not merged automatically' — a person merges with a MERGE COMMIT]
  J --> L[git pull --ff-only origin test]
  K --> L
  L --> M[MANUAL: user tries the app, then releases/deploys]
```

Important: **merging to `main` does not deploy anything** (`AGENTS.md`: "it must stay that way: the user tries the app before releasing it"). CI does not click through the web app nor run the mobile app on a device.

## 3. CI jobs (`.github/workflows/ci.yml`, trigger: `pull_request` to `main`) ✅

| Job | What it runs | Notes |
|---|---|---|
| **api** | `uv sync --all-groups --extra liveness` → **mobile contract fixture check** (`python ../mobile/tool/export_contract_fixtures.py` and fail if `apps/mobile/test/fixtures/contract` changes) → `ruff check` → `ruff format --check` → `mypy src/hrms` (strict) → `lint-imports` → apply Postgres init scripts (creates `hrms_app`) → `alembic upgrade head` → verify `hrms_app` is NOSUPERUSER/NOBYPASSRLS → RLS harness guard tests → unit tests (no DB) → start disposable MinIO → integration + security tests → upload reports | `TZ=UTC` on purpose. Services: `postgres:16-alpine` on host port 5433, `redis:7-alpine` on 6380 — ports/credentials are **load-bearing** because tests hard-code them. |
| **migrations** | Migration tests against a disposable Postgres (admin `migtest_admin`, db `hrms_qa_migtest`, port 15432); "a skip fails the job"; final step asserts no scratch DB left behind | protects the 150-revision chain |
| **web** | `npm ci` → ESLint (**non-blocking**, `continue-on-error: true`, documented as a known backlog) → Next typegen → `tsc` typecheck → Vitest → `next build` | lint is the only non-gating web check |
| **mobile** | Flutter 3.29.2 stable → `flutter pub get` → `flutter analyze` → `flutter test` | `test/live` opt-in tests skip without env |
| **security-scan** | Gitleaks (`gitleaks detect --no-git`, config `.gitleaks.toml` with narrow path allowlist) | |
| **dependency-scan** | `pip-audit` on a `uv export`, and `npm audit --omit=dev --audit-level=high` | |

Why the **two-role database** appears in CI: the RLS tests are only meaningful when the app connects as a role that *cannot* bypass RLS. The job therefore applies `infra/docker/postgres/init/*.sql|*.sh` **before** `alembic upgrade head` so default privileges on tables the migration creates are granted to `hrms_app` (comment in the YAML explains reversing the order would fail tests "for a permissions reason rather than proving anything").

Mobile contract fixtures: the API's Pydantic schemas are exported to JSON fixtures that the Flutter tests read, so changing a schema without regenerating the fixtures **fails the api job** — the cheapest guard against API/mobile drift.

## 4. Auto-merge (`.github/workflows/auto-merge.yml`) ✅

* Trigger: `workflow_run` of workflow "CI" completed. It always runs the file **as on `main`**, so a PR cannot edit the rules that merge it ("No step checks out or runs code from the pull request").
* Preconditions (all in the `if:`): conclusion `success`; event `pull_request`; `head_branch == 'test'`; head repo is this repo.
* Then: find the open PR test→main; abort if its head SHA ≠ the tested SHA ("a newer push has its own CI run"); **list changed files fail-closed** (error ⇒ don't merge; empty list ⇒ don't merge); if any path matches `^(.github/|.gitleaks.toml$|AGENTS.md$|CLAUDE.md$|apps/api/alembic/)` ⇒ post a comment and stop; else `gh pr merge --merge --match-head-commit "$TESTED_SHA"`; then fast-forward `test` to the merge commit via the refs API with `force=false`.
* Permissions are minimal: `permissions: {}` at workflow level, `contents: write` + `pull-requests: write` only on the job.

**Why protected paths need a human:** CI config/secret-scan config/agent rules can weaken the checks; Alembic migrations are "hard to undo" once applied to production.

## 5. Secrets ✅/❓

* No secrets in the repo by policy: Gitleaks enforces it in CI. Dev compose uses fixed, repo-visible *dev-only* passwords (e.g. `hrms_dev_password`) deliberately; production values come from `apps/api/env/.env.production` (not committed; `apps/api/env/README.md` documents it) and compose `${VAR:?required}` expansions that **fail the stack if missing** (e.g. `HRMS_APP_PASSWORD`, `MINIO_ROOT_PASSWORD`).
* Non-development boot guard: `Settings._guard_non_development_config` (`settings.py:742`, 34 `raise ValueError`s in the file) refuses to start with dev-default JWT secrets / PII master key etc.
* A root `.env` file exists in the working tree (not read for this handbook; ❓ confirm it is git-ignored — `git status` did not list it as untracked, which suggests it is ignored).

## 6. Build and deployment pipeline ⚠️ (manual by design)

There is **no CD pipeline** in `.github/workflows`. Deployment is a documented manual runbook (`docs/deployment/PRODUCTION_DEPLOYMENT.md`, `HOSTINGER_DEPLOYMENT_RUNBOOK.md` ❓ not re-verified line by line). The mechanics visible in code:

1. On the VPS: `git pull` the released commit; set `IMAGE_TAG`.
2. `docker compose -f docker-compose.prod.yml build` (api image: multi-stage, non-root user `hrms` uid 1000, liveness model assets checksum-verified at build by `scripts/liveness/verify_assets.py`; web image gets `NEXT_PUBLIC_API_URL` as a build arg).
3. **`docker compose -f docker-compose.prod.yml run --rm migrate`** (`alembic upgrade head`) — explicit, before new containers take traffic.
4. `docker compose up -d` (api, worker, beat, web, nginx).
5. Check `/health/ready`, Prometheus alerts, logs.

**Rollback strategy (as designed, ❓ partially):** images are tagged (`hrms-api:${IMAGE_TAG:-latest}`) so reverting means redeploying the previous tag; **database rollbacks are not automatic** — migrations are forward-only in practice ("Applied migrations are never rewritten", ruff config comment), so a bad migration needs a restore from backup (`infra/backup/pg_restore.sh`) or a corrective forward migration. `docs/deployment/DISASTER_RECOVERY.md` exists ❓.

## 7. Release management ❓

No tags/changelog automation found in the repo files I read. Releasing = "user tries the app, then deploys" (AGENTS.md). Treat any statement of semantic versioning as unverified (`pyproject.toml` version is a static `0.1.0`; `app.py` `version="0.1.0"`).

## 8. Practical checklists

**Before pushing (API change):**
```bash
cd apps/api
uv run ruff check . && uv run ruff format --check .
uv run mypy src/hrms
uv run lint-imports
uv run pytest tests/unit
# with docker compose up (postgres :5433, redis :6380, minio):
uv run pytest tests/integration tests/security
# if you changed a Pydantic schema the mobile app uses:
uv run python ../mobile/tool/export_contract_fixtures.py   # then commit the fixture diff
```
**Web:** `cd apps/web && npx tsc --noEmit && npx vitest run && npx next build` (ESLint advisory). **Mobile:** `cd apps/mobile && flutter analyze && flutter test`.

**If CI fails:** open the failed step; the API job's step names map 1:1 to the commands above. A "RLS harness" failure usually means the DB init scripts weren't applied or `hrms_app` has wrong attributes (see doc 07 §3 and doc 17).
