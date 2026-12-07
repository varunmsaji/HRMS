# 14 — Performance and Scalability

Evidence-based: derived from code structure and configuration. **No load tests, profiles or production metrics were available**, so no number below is a measured latency; "cost" means count of operations. Existing planning docs: `docs/deployment/HRMS_CAPACITY_AND_SCALING_PLAN.md`, `docs/ui-performance/` ❓ unread.

## 1. Where a request spends its time (static analysis) ✅

Fixed overhead **before** your handler runs, per authenticated request:

| Step | Queries | Source |
|---|---|---|
| `get_current_user` | user by id, session by id, membership, company by id (4 reads) + `set_config` | `core/auth/dependencies.py:19-79` |
| `get_tenant_context` | membership again (1 read) + `set_config` | `core/tenancy/dependencies.py:26` |
| `require_permission` | 1 join query (4-table) | `core/rbac/service.py` |
| `RbacService`/data scope for employee-scoped codes | +1 `get_grants_for_permission` (+1 `holds_role`, +1 branch list in the branch-restricted case) | `resolve_data_scope` |

⇒ roughly **7–9 small indexed queries per request** plus the handler's own. All use one pooled connection and one transaction, so cost is mostly round-trips on a local network. **Improvement options:** cache `(user, session, membership, company)` per request in a single joined query; fold the membership re-check in `get_tenant_context` into the one in `get_current_user` (it re-reads the same row); short-TTL cache of permission sets keyed by `(user_id, company_id)` — but beware: the design deliberately trades speed for **instant revocation** (company suspend, session revoke take effect on the next request); any cache must preserve that for security-critical state.

## 2. Database ✅/⚠️
* **Indexing:** tenant tables lead composite indexes with `company_id`; partial indexes on live rows (`WHERE deleted_at IS NULL`); GIN on JSONB where queried; unique indexes double as lookup indexes. ≈241 `CREATE INDEX` statements across migrations. Verify any slow query with `EXPLAIN (ANALYZE, BUFFERS)`.
* **RLS cost:** each policy adds `company_id = current_setting(...)::uuid` to every scan; with `company_id` leading the indexes this is cheap. `current_setting` is evaluated per statement/row in the planner as an initplan in most cases ❓ (confirm with EXPLAIN on a big table).
* **Pooling:** `create_async_engine(pool_pre_ping=True)` with SQLAlchemy **defaults** (pool_size 5, max_overflow 10 per process — `core/db/session.py:29-37` sets neither). With `GUNICORN_WORKERS=2` that is up to 30 API connections + worker/beat processes. `pool_pre_ping` adds one lightweight round trip when a connection is checked out after idleness. Pool health is exported (`db_metrics.py` capacity/in-use ⚠️). `PoolTimeoutError` has its own handler (`errors/handlers.py:179`).
* **Long-running work off the request path:** the face punch releases its DB connection before ML/HTTP work (`_release_request_connection`) — a key scalability pattern (don't hold a pooled connection across slow I/O).
* **Locks:** advisory locks are scoped (employee / company / legal entity); waits are bounded (`bounded_lock_wait`). Period close takes an exclusive company-level lock — expect leave approvals to queue behind it briefly.
* **N+1 risk:** `IdentityService.login` loops memberships calling `get_company_by_id` per membership (`service.py:142-148`) — fine for a handful of companies per user. Look for similar loops in services (not audited).
* **Hot tables to watch as data grows:** `punch`, `attendance_day`, `audit_log`, `leave_ledger`, `face_verification_attempt`, `email_log`, `notification`. Candidate mitigations: time partitioning for `audit_log`/`punch`, retention jobs (only face cleanup exists), covering indexes for the dashboards' filters.

## 3. Application
* **Async everywhere** (FastAPI + asyncpg) — good for I/O concurrency; CPU-bound work (liveness inference, PDF/Excel generation) blocks the event loop unless offloaded. Liveness/face inference calls use `asyncio.to_thread`/executor patterns (lifespan warm-up; `assess_liveness` ⚠️ not verified to offload per call). Excel/PDF generation (`attendance/documents.py`, `openpyxl`, `reportlab`) is synchronous Python — large exports may stall other requests in the same worker ❓ → candidate for Celery/background export.
* **Giant modules:** `attendance/service.py` 9,256 lines, `calculation.py` 3,716, `leave/service.py` 4,502, `payroll/service.py` ≥4,100. Import time and cognitive load, not runtime cost, but they also make hot-path profiling harder.
* **Pagination:** list endpoints use `page/per_page` + `ListEnvelope` (shared/pagination.py); unpaginated list endpoints (e.g. `GET /leave-types`) assume small cardinality.
* **Idempotency table** adds one insert per protected mutation; cheap, and bounded by uniqueness.

## 4. Background processing
* **Fan-out per company**: daily calculation enqueues one task per company (`dispatch_per_company`); concurrency = `CELERY_CONCURRENCY` (default 2). 09:30 daily job recomputes **3 trailing days** for every employee of every company — grows linearly with employees × 3. Per-company time limits 1,500/1,800 s: a very large tenant could hit the soft limit → design assumption to revisit (chunk by employee batches).
* **Recalc requests** sweep every 5 minutes; e-mail outbox sweep every minute with leases, so multiple workers don't double-send.
* **Single beat, singleton scheduler** — fine; make sure only one is deployed.

## 5. Caching ✅
Intentionally minimal: no HTTP caching of API responses; DEK cache (in-process TTL) for crypto keys; `get_settings()` `lru_cache`; ADR-0004 forbids caching leave balances; Redis is used for counters/broker only. Browser: web fetches per page without a client cache.

## 6. Frontend
* Per-request server rendering of every page (CSP nonce) — **no static/CDN HTML caching**; Node server CPU scales with page views, not data size.
* Client-side data fetching on mount ⇒ request waterfalls (page → hooks) and no deduplication across components; consider a small cache or query library.
* Bundles: App Router route-level splitting; Radix + lucide are tree-shakeable; Tailwind purges CSS. `Inter` is self-hosted via `next/font`. No image optimisation concerns (no `<img>` in `src`, per `middleware.ts` comment).
* Mobile: Riverpod providers, per-feature repositories; heavy images only on face capture; long lists are paginated by the API.

## 7. Scaling the system (what changes at 10× / 100×)
| Pressure | First lever | Then |
|---|---|---|
| More API traffic | more `api` replicas / gunicorn workers (stateless; sessions in DB) | read replica for report endpoints; Postgres tuning, pgbouncer (note: **transaction-local `set_config` is pgbouncer-transaction-mode safe**, session-level SET would not be) |
| Heavier daily calc | raise `CELERY_CONCURRENCY`, add worker containers (change worker healthcheck to per-host) | split per-company task into per-employee-batch tasks |
| Storage growth | retention policies, object-storage lifecycle | partition large tables |
| Multi-region/enterprise isolation | ADR-0002 mentions dedicated schema/DB per enterprise tenant on the same code — **connection-resolution code for that is not present** 📋 | |
| Redis | single instance with AOF in prod | managed/replicated Redis if broker becomes critical |
| Face inference | scale api CPUs or move to CompreFace/GPU service | queue-based verification |

## 8. Known bottlenecks and limitations (summary)
1. 7–9 auth/RBAC round-trips per request (doc §1).
2. Fixed-window rate limiter keyed per IP (shared NAT false positives).
3. Synchronous exports in the request path.
4. Fan-out calculation sized per company, soft limit 25 min.
5. Single-node deployment (single VPS, single worker/beat, one Postgres/Redis/MinIO): availability = that host; backups hourly (RPO ≈ 1 h).
6. Default SQLAlchemy pool; no explicit pool tuning.

## 9. Practice
1. Enable `LOG_LEVEL=DEBUG` in dev and count the SQL statements for `GET /v1/employees`; reconcile with §1.
2. Prototype merging the two membership reads and measure the difference with `hrms_db_query_duration_seconds`.
3. Compute worst-case connections for 3 api replicas × 2 workers × (5+10).
