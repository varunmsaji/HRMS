# 18 — Developer How-To Guides

All recipes follow patterns **found in the repo**. Before any change: read `AGENTS.md` (work on `test`, stage files by name, never push `main`). Examples use a hypothetical "Asset" feature; swap names. Where I could not confirm a step in code, it is marked ❓.

## 1. Set up and run locally ✅
```bash
cd <repo>                      # e.g. /media/varun/varun29/work/staff-spectrum/HRMS
git status && git branch --show-current          # must be `test`
git pull --ff-only origin test
docker compose up -d postgres redis minio minio-init      # dev ports 5433 / 6380 / 9000
cp apps/api/.env.example apps/api/.env                    # local settings (never commit)
cd apps/api && uv sync --all-groups && uv run alembic upgrade head
uv run python scripts/seed.py                             # demo data ❓ confirm flags in file header
cd ../.. && npm run dev        # → scripts/dev.sh starts API :8000 and web :3000
```
Check: `curl localhost:8000/health/ready`; Swagger UI at `/docs` (development only). Mobile: `cd apps/mobile && flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000` (Android emulator).
**Run the API as the restricted DB role** to exercise RLS locally: set `DATABASE_URL=postgresql://hrms_app:hrms_app_dev_password@localhost:5433/hrms_dev` and `MIGRATIONS_DATABASE_URL=postgresql://hrms:hrms_dev_password@localhost:5433/hrms_dev`.

## 2. Add a database table + migration
1. **Model** in `apps/api/src/hrms/modules/<module>/models.py`:
```python
class Asset(Base, TimestampMixin):
    __tablename__ = "asset"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    company_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("company.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
```
2. **Migration** `apps/api/alembic/versions/<YYYYMMDDHHMMSS>_asset.py` (follow neighbours; find the head with `uv run alembic heads` and set `down_revision`):
```python
def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS asset (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            company_id UUID NOT NULL REFERENCES company(id),
            code VARCHAR(30) NOT NULL,
            name VARCHAR(120) NOT NULL,
            deleted_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE UNIQUE INDEX IF NOT EXISTS asset_company_code_key ON asset (company_id, code) WHERE deleted_at IS NULL;
        ALTER TABLE asset ENABLE ROW LEVEL SECURITY;
        ALTER TABLE asset FORCE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS tenant_isolation ON asset;
        CREATE POLICY tenant_isolation ON asset
          USING (company_id = current_setting('app.company_id', true)::uuid);
    """)
def downgrade() -> None: op.execute("DROP TABLE IF EXISTS asset;")
```
`hrms_app` automatically gets DML via default privileges (no GRANT needed).
3. **Hand-write the SQL** (as above). `alembic/env.py` sets `target_metadata = Base.metadata` but imports only `Base`, not the model modules, so `alembic revision --autogenerate` would see an empty metadata unless you import models yourself; the repo's migrations are evidently hand-written raw SQL (`op.execute`). Import the new model module from wherever the app imports its models so SQLAlchemy relationships resolve at runtime.
4. Test: migration test in `tests/integration/migrations/` if schema logic is non-trivial; run `uv run alembic upgrade head` on a scratch DB.
5. **PR note:** a change under `apps/api/alembic/` is never auto-merged; tell the user it needs a human merge.

## 3. Add a backend API endpoint (the complete path)
Files under `modules/<module>/`:
1. **Permission** (if new) — see §4.
2. **Schemas** (`schemas.py`):
```python
class AssetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")        # reject unknown fields, like PayrollSettingUpdate
    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=120)
class AssetRead(BaseModel):
    id: UUID; code: str; name: str
```
3. **Repository** (`repository.py`): always scope by `company_id` and `deleted_at IS NULL`:
```python
class AssetRepository:
    async def list(self, session, *, company_id, limit, offset):
        stmt = select(Asset).where(Asset.company_id == company_id, Asset.deleted_at.is_(None)).order_by(Asset.code).limit(limit).offset(offset)
        return (await session.execute(stmt)).scalars().all()
```
4. **Service** (`service.py`): `class AssetService: def __init__(self, session): ...`; enforce business rules, raise `ConflictError`/`ValidationError` subclasses (define in `exceptions.py` with a stable `code`), write `AuditService().record(...)`.
5. **Dependencies** (`dependencies.py`): `def get_asset_service(session: Annotated[AsyncSession, Depends(get_session, scope="function")]) -> AssetService`.
6. **Router** (`router.py`):
```python
@router.post("/assets", status_code=status.HTTP_201_CREATED)
async def create_asset(
    body: AssetCreate,
    tenant: Annotated[TenantContext, Depends(get_tenant_context)],
    scope: Annotated[DataScope, Depends(require_permission(ASSET_MANAGE))],
    service: Annotated[AssetService, Depends(get_asset_service)],
) -> DataEnvelope[AssetRead]:
    data = await service.create(tenant.company_id, body, actor_user_id=tenant.user_id)
    return DataEnvelope(data=data, meta=build_meta(current_request_id() or "unknown"))
```
   Lists use `PageParams` via `Depends(pagination_params)` and `ListEnvelope`. Retried mutations: add the `Idempotency-Key` dependency from `core/idempotency.py`. Concurrent PATCH: `If-Match` (`shared/if_match.py`).
7. **Mount**: new module ⇒ add `include_router(..., prefix="/v1")` in `app.py` (mind ordering when paths overlap, e.g. `/rosters/{id}`); existing router ⇒ nothing.
8. **Tests:** integration test using `client`; add to authorization matrix expectations ❓; unit test the service rules.
9. **Mobile contract:** if the mobile app consumes it, `uv run python apps/mobile/tool/export_contract_fixtures.py` and commit the fixture diff (CI fails otherwise).
10. Check: `ruff`, `mypy --strict`, `lint-imports` (do not import another module's internals).

## 4. Add a permission
1. Constant in `modules/<m>/permissions.py`: `ASSET_MANAGE = "ASSET.MANAGE"`; add a row `(ASSET_MANAGE, "ASSET", "Manage assets")` to the module's permissions list (see `PAYROLL_PERMISSIONS`).
2. **New companies:** permissions/roles are created in code by `OrganisationService.register_company` (`organisation/service.py` ≈ lines 520–700): it `get_or_create_permission(...)`s each list and `insert_role_permission(...)` for `COMPANY_ADMIN`; default-role grants for `HR_ADMIN`, `REPORTING_MANAGER`, `BRANCH_MANAGER`, `EMPLOYEE` follow below it. Add your list there and decide which roles get it and with which `data_scope` (`SELF/REPORTEES/…/COMPANY`).
3. **Existing companies:** a **backfill migration** (pattern: `20260920090000_default_roles_backfill.py`, `20261010090000_leave_default_role_grants.py`) inserting into `permission` and `role_permission` with `ON CONFLICT DO NOTHING`. Without it only *new* companies get the permission.
4. Demo seed: `seed/bootstrap.py` lists permission groups ❓ add if demo data should have it.
5. Web: `can("ASSET.MANAGE")` to show/hide UI. Mobile: constants in `core/auth/permissions.dart`.
6. Test: role matrix tests (`test_leave_rbac_matrix.py` is a model).

## 5. Add a service-only business rule
Put the rule in the service (or a pure function if it is calculation), raise a typed error with a stable `code`, add a unit test of the pure function and an integration test of the endpoint, update the human docs under `docs/business-rules/` if user-visible. For attendance/payroll *calculation* rules: **bump `ENGINE_VERSION`** (attendance) if outputs change, add a changelog line in the docstring, add fixture cases, and expect recalculation of history to differ.

## 6. Add a background job
1. Task in `modules/<m>/tasks.py`, following existing tasks: sync Celery task wrapping `run_task(async_body())`; per-company work via `session_scope(company_id=…)`.
2. Classify retry behaviour: use `IDEMPOTENT_TASK_OPTIONS` **or** add to `NO_RETRY_TASKS` in `core/task_policy.py` with a reason (a unit test enforces one or the other).
3. If scheduled: add a `beat_schedule` entry in `core/celery_app.py`; make the task idempotent; for multi-tenant fan-out use `dispatch_per_company`.
4. Import the module's `tasks` in `entrypoints/worker.py` (needed once per module).
5. Add metrics/logging via existing decorators; add to alerts if critical.

## 7. Add a frontend page (web)
1. Types + validators + hook in `apps/web/src/lib/asset/{types.ts,validate-asset.ts,use-assets.ts}` (copy the leave-type trio).
2. Form component in `src/components/asset/asset-form.tsx` using `ui/*` primitives.
3. Route `src/app/app/assets/page.tsx` (`"use client"`), `usePermissions()` for gating, `apiClient.getList("/assets", {page, per_page})` for lists, `apiClient.post("/assets", payload)`; on `ApiError` map `details[].field` to field errors; toast success.
4. Add navigation entry in `components/layout` (sidebar config ❓ locate in app-shell).
5. Tests: `validate-asset.test.ts`; component test if logic-heavy.
6. Remember **CSP**: no inline scripts, no external script/font CDNs; API origin must equal `NEXT_PUBLIC_API_URL`.

## 8. Add a mobile screen
Create `features/asset/{data,domain,presentation,state}`; repository using `ApiClient` (`get/post/patch`, `parse:` callbacks to models); Riverpod provider/controller; register route in `core/router/app_router.dart`; add nav entry via `core/nav/nav_entries.dart`; for plain CRUD consider a `ResourceConfig` instead of a bespoke screen. Update contract fixtures if API schemas changed.

## 9. Add an AI/face-related change
Faces: new provider ⇒ implement `FaceVerificationProvider` Protocol, extend the factory `get_face_verification_provider`, add settings fields (+ non-dev guard), add shadow-compare evidence, doc in `docs/operations`. **New LLM feature:** there is no existing pattern; ADR-0009 says AI must be non-blocking — design as an async background job with a fallback, never in the synchronous request path.

## 10. Debug an existing feature (method)
1. Reproduce with curl/browser; copy `X-Request-Id`.
2. Find the route in doc 08 (search by path) → handler → service.
3. Read the logs by request id (doc 13 §8).
4. Reproduce in a test using the `client` fixture; use `-x --pdb`.
5. Inspect the DB as the right role (`hrms_app` + `set_config('app.company_id', …)`).
6. For calculation anomalies read `attendance_day.computation_snapshot` / pay-run line `trace`.

## 11. Deploy a change safely (checklist)
Changes merged to `main` → user tests on staging/local → on VPS: backup runs fresh, `git pull`, build images with new `IMAGE_TAG`, **`run --rm migrate`**, `up -d`, check `/health/ready`, alerts, a smoke login, a punch, a pay-run view. Rollback = previous tag (+ forward-fix/restore for schema). See docs 15/16.

## 12. Things that commonly go wrong (from the repo's own comments)
* New token-in-URL route without updating log redaction (Python + nginx).
* New tenant table without RLS policy or without `company_id` in repository queries.
* New Celery task not imported in `entrypoints/worker.py`, or unclassified for retry (test fails).
* Calculation change without `ENGINE_VERSION` bump.
* Router mounted after one with a conflicting `/{id}` path.
* Adding a permission to code but not to the backfill migration (existing companies get 403).
* Mobile and web number mismatch after a metric change (update parity fixtures).
