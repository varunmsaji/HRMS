# 09 — Programming Concepts, Taught Through This Codebase

Each concept: **simple explanation → why needed → standalone example → where it is used here → how it is implemented → common mistakes → exercise.** Only concepts actually present are taught. Not present (so not taught as features of this app): circuit breakers (searched: none), vector search, LLM orchestration, event sourcing, GraphQL.

---

## A. Python

### A1. `async`/`await` and the event loop
* **Idea:** one thread runs many tasks by *switching while one waits for I/O*. `await` marks "I'm waiting; run something else".
* **Why:** a request mostly waits on Postgres/Redis/HTTP; async lets one worker serve many concurrently.
* **Standalone:**
```python
import asyncio
async def fetch(n): await asyncio.sleep(1); return n
async def main(): print(await asyncio.gather(fetch(1), fetch(2)))   # ~1s, not 2s
asyncio.run(main())
```
* **Here:** every DB call (`await session.execute(...)`), `app.py:lifespan`, `asyncio.to_thread(liveness_engine.warm_up)` (push *blocking* CPU work to a thread so the loop isn't frozen), `core/db/session.py::run_task` (bridge: Celery tasks are sync, so `asyncio.run` creates a loop per task and **disposes the engine in `finally`** so a pooled asyncpg connection never outlives its loop).
* **Mistakes:** calling a blocking function (`time.sleep`, heavy numpy, `requests`) inside `async def` stalls *all* requests of that worker; forgetting `await` returns a coroutine object silently.
* **Exercise:** find two places that use `asyncio.to_thread`; explain which work they protect.

### A2. Context managers (`with` / `async with`, `@contextmanager`)
* **Idea:** guaranteed setup + cleanup around a block.
* **Example:** `with open(f) as fh: ...` closes the file even on error.
* **Here:** `session_scope()` (`@asynccontextmanager`: open session → set RLS GUC → yield → commit or rollback), `tenant_scope(ctx)` (`@contextmanager`, set/reset a ContextVar via token), `async with self._session.begin_nested():` (SAVEPOINT). The FastAPI dependency `get_session` is the same shape using `yield`.
* **Mistake:** committing *outside* the try so failures after commit trigger rollback logic — `session_scope` places `run_post_commit` **after** the try block on purpose.

### A3. Generators and `yield` dependencies
`get_session` is an *async generator*: code before `yield` = setup, after = teardown; FastAPI runs the teardown after the response is produced. Teaches the same mechanic as a context manager.

### A4. Decorators
* **Idea:** a function that wraps a function.
* **Example:** 
```python
def timed(f):
    @functools.wraps(f)
    async def w(*a, **k): t=time.perf_counter(); r=await f(*a, **k); print(time.perf_counter()-t); return r
    return w
```
* **Here:** `@router.post(...)` (registers route), `@logged_operation("attendance.punch.record")` (`core/observability/operations.py:148` — wraps async service methods, binds arguments with `inspect.signature().bind_partial` to extract *safe identifier fields*, logs success/failure with duration, **never lets logging failures break the call**), `@asynccontextmanager`, `@event.listens_for(Session, "after_commit")` (SQLAlchemy events in `post_commit.py`), `@app.exception_handler(AppError)`.
* **Mistake:** forgetting `functools.wraps` loses the function name/signature (FastAPI introspects signatures!).

### A5. Dataclasses, `frozen`, `slots`, immutability
`@dataclass(frozen=True, slots=True)` makes value objects that cannot be mutated and use less memory: `TenantContext`, `DataScope`, every calculation input/output (`AttendanceCalculationInput`, `PunchData`, `EmployeeInput`). **Why:** pure engines must not modify their inputs; immutable data is safe to share and easy to test and snapshot. `dataclasses.replace(inputs, punches=…)` creates a modified copy (used in `evaluate_day`).

### A6. Type hints, generics, Protocol
* Python 3.12 syntax: `def run_task[T](coro: Coroutine[Any, Any, T]) -> T`; unions `X | None`; `Mapped[...]` in ORM; `Annotated[Type, Depends(...)]` for DI; `Literal[...]` for closed sets; **`Protocol`** (structural typing) for ports: `FaceVerificationProvider`, `LivenessEngine`, `FacePhotoStorage`, `EmbeddingStore`, `EmailSender` — any class with the right methods qualifies, which is how Face++/CompreFace/open-source engines are swappable and how tests inject `InMemoryEmbeddingStore`.
* `mypy --strict` runs in CI for `hrms`. **Mistake:** `# type: ignore` hides real bugs — each one in the code carries a code like `[attr-defined]`.

### A7. Exceptions as control flow for business errors
Domain errors subclass `AppError` with `status_code`/`code`; the handler layer converts. Why: services stay HTTP-agnostic; routers have no `try/except`. `raise X from exc` preserves the cause (used widely). **Mistake:** catching bare `Exception` — Ruff rule `BLE` flags it; the code uses `# noqa: BLE001 — <reason>` when intentional (e.g. logging must never break business logic).

### A8. `ContextVar` (async-safe implicit state)
See doc 06 §5. Standalone:
```python
from contextvars import ContextVar
req = ContextVar("req", default=None)
async def a(): req.set("A"); await asyncio.sleep(0); print(req.get())
async def b(): req.set("B"); await asyncio.sleep(0); print(req.get())
# gather(a(), b()) prints A then B — each task has its own value
```
**Gotcha in this repo:** child-task *copies* — hence the shared mutable `_request_holder_var` dict.

### A9. Dependency injection (FastAPI `Depends`)
Declare what you need as parameters; the framework builds it. Graph per request (cached within a request): `get_session` → `get_current_user` → `get_tenant_context` → `require_permission(...)` → `get_x_service`. Tests override with `app.dependency_overrides`. **Mistake:** side effects hidden in dependencies (e.g. order of `set_rls_company_id` vs first query — documented in comments).

### A10. Pydantic validation/serialisation
Request models validate & coerce; response models define the contract; `model_copy(update=…)` for immutable-style changes; custom `@model_serializer` (`ErrorBody` omits `reference` when None). `pydantic-settings` loads config from env with validators (`ensure_asyncpg_driver`, `NoDecode` for comma lists).

### A11. Pure functions vs imperative shell
Engines (attendance `evaluate_day`, payroll `compute_employee`, `compute_statutory`) take data → return data, no I/O. Services gather inputs, call the engine, persist. **Why:** testability, determinism (`computation_snapshot`), safe recomputation.

### A12. Decimal arithmetic and rounding
`Decimal` + `ROUND_HALF_UP`/`ROUND_CEILING`, integer paise. Example:
```python
from decimal import Decimal, ROUND_HALF_UP
Decimal("0.1")+Decimal("0.2") == Decimal("0.3")        # True; float gives 0.30000000000000004
(Decimal("2.675")*100).quantize(Decimal("1"), ROUND_HALF_UP)   # 268
```
**Mistake:** constructing `Decimal(0.1)` from a float (inexact) — always from `str`/int.

### A13. Time and timezones
Store UTC; convert with `zoneinfo.ZoneInfo(name)`; derive the *business date* in the right zone; never `date.today()`. See `shared/timezone.py`, `calculation.local_time_to_utc`. DST is not a factor for India but the code is written for general zones (tests use Los Angeles).

---

## B. Backend/system concepts

### B1. REST, HTTP methods, status codes
`GET` read, `POST` create/command (201 Created / 200 for commands), `PATCH` partial update (with `If-Match`), `PUT` replace (e.g. settings lines), `DELETE` soft delete (204/200). Codes used: 200/201/202 (accepted, async e-mails)/204, 401 (auth), 403 (permission), 404 (also for cross-tenant ids), 409 (conflict/idempotency mismatch), 422 (validation), 423 (locked period), 429 (rate limit), 503 (dependency down). The catalogue of routes: doc 08.

### B2. Layered architecture (router → service → repository)
Responsibilities in doc 03 §2. **Common mistake:** putting business rules in routers (untestable without HTTP) or SQL in services (duplicated, un-reviewable tenant filters).

### B3. Transactions, SAVEPOINT, ACID
Request = transaction (A2). `begin_nested()` = SAVEPOINT: roll back a *part* without losing the rest — used for "insert; on unique violation fall back to replay". **Isolation:** default READ COMMITTED (not changed in code ❓); concurrency protected with unique indexes + advisory locks, not SERIALIZABLE.

### B4. Idempotency
Same request twice ⇒ same effect once. Two implementations: DB `idempotency_key` table (fingerprint + stored response; doc 06 §9) and a unique partial index on `punch.idempotency_key` + SAVEPOINT. **Mistake:** idempotency keys scoped globally instead of per company/operation; reusing a key with a different payload (must be 409).

### B5. Locking
Optimistic (`If-Match`) vs pessimistic (`pg_advisory_xact_lock`). Advisory locks are cooperative: *every* writer must take the same lock. Order locks consistently to avoid deadlock (documented in `core/db/locks.py`).

### B6. Multi-tenancy and Row-Level Security
doc 07 §3. Standalone SQL:
```sql
CREATE TABLE note(id int, company_id uuid, body text);
ALTER TABLE note ENABLE ROW LEVEL SECURITY; ALTER TABLE note FORCE ROW LEVEL SECURITY;
CREATE POLICY t ON note USING (company_id = current_setting('app.company_id', true)::uuid);
SELECT set_config('app.company_id', '…uuid…', true);   -- true = transaction-local
```
**Mistake:** testing as a superuser (bypasses RLS) — see doc 17.

### B7. RBAC + data scope
Role → permission codes → *scope* (how much data). Code in `core/rbac`. Teaches least privilege and "authorization = who + what + which rows".

### B8. Authentication tokens
JWT = signed JSON (header.payload.signature). Short-lived access + rotating refresh with reuse detection. Concept pitfalls: JWTs can't be revoked on their own — this system re-checks server state every request.

### B9. Rate limiting
Counter + TTL in Redis (`INCR`, `EXPIRE`) — fixed window. Key design (`ratelimit:<bucket>:<subject>`) matters more than the algorithm. **Fail-closed** vs fail-open is a business decision here: closed.

### B10. Background jobs, retries, idempotent sweeps
Producer → broker → worker. Rule: **a task must be safe to run twice** (late ack + redelivery). Retry only transient errors (`OperationalError`, `InterfaceError`) with exponential backoff + jitter (`IDEMPOTENT_TASK_OPTIONS`). Tasks that send e-mail do not blind-retry (`NO_RETRY_TASKS`). **Outbox pattern** (email): write the message row in the same transaction as the business change, deliver after; sweep as safety net.

### B11. Observability triad
Logs (structured, redacted), metrics (Prometheus counters/histograms), traces (request id; `traceparent` ⚠️). Correlation id ties UI error → log → audit row.

### B12. Encryption concepts
AES-GCM = encryption + authentication; **nonce** must be unique per encryption (random 12 bytes); **AAD** binds ciphertext to context; **envelope encryption** = data key wrapped by a master key; key versioning for rotation. Implementation in `core/crypto/`.

### B13. Effective dating / versioning / ledgers / snapshots
Domain-modelling concepts that recur: never mutate history; store which *version* of a rule produced a result; derive balances from append-only rows; compute from a frozen snapshot.

### B14. Defensive coding vocabulary used in comments
*Fail closed*, *oracle* (an observable difference that leaks information, e.g. different errors for unknown vs inactive user), *TOCTOU* (check then use race), *enumeration*, *replay*.

---

## C. Database concepts (see doc 07)
Primary/foreign keys, composite and partial indexes, unique constraints, CHECK constraints as enums, exclusion constraints (`EXCLUDE USING gist`) for non-overlapping date ranges, JSONB + GIN, triggers (company login code), migrations (Alembic), ORM mapping (`Mapped`/`mapped_column`), `select().join().where()`, `scalars()`. Vector DB / embeddings: only as application-side cosine over stored 128-d vectors (doc 11).

## D. Frontend concepts (web) ✅
* **Components/props/state/effects:** `useState`, `useEffect` with cleanup (`let current = true` guards against setting state after unmount/stale response), `useMemo`/`useCallback` to keep context values stable (`auth-context.tsx`).
* **Context:** `createContext` + provider + `useAuth()` hook that throws outside provider.
* **Custom hooks:** `usePermissions`, `use-*` data hooks per domain.
* **Routing:** App Router file-system routes; `useRouter().replace`; layouts as guards.
* **Forms:** controlled inputs, pure validators, payload builders.
* **TypeScript:** interfaces for API payloads, union types for status, generics in `apiClient.get<T>`, `type` imports.
* **Error boundaries:** `error.tsx`, `global-error.tsx`.
* **Rendering strategy:** per-request SSR + client fetching (doc 05 §1.3).
* **Web platform APIs:** `fetch` + `AbortController` timeouts, **Web Locks API** (`navigator.locks`) for cross-tab coordination, `localStorage`, `crypto.randomUUID`, CSP nonces.

## E. Mobile concepts (Flutter) ✅
Widgets (stateless/stateful), **Riverpod** providers (dependency injection + reactive state; `ProviderScope(overrides: [...])`), `go_router` declarative navigation with redirect guards, `dio` interceptors (auth header, refresh), `Completer` for single-flight, platform plugins (camera, ML Kit, geolocator, secure storage), `--dart-define` compile-time config.

---

## F. Exercises (practical)
1. **A4/B4:** write a decorator `@idempotent` that stores results in a dict by key; compare with `core/idempotency.py` — list what yours misses (concurrency, fingerprint, failure rollback).
2. **A8:** reproduce the BaseHTTPMiddleware context-copy problem in a 20-line Starlette app.
3. **B6:** create the `note` table above in a scratch DB, connect as a non-superuser, verify zero rows without `set_config`.
4. **B10:** read `NO_RETRY_TASKS`; pick two entries and explain what would break if retried.
5. **D:** add a `useDebounced` hook and use it in a list filter; write a Vitest test with fake timers.
