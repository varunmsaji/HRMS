# 13 — Performance and Scalability Audit

**Commit:** `325f11a` · **Date:** 2026-12-13
**No benchmark was run.** Every statement below is a **source-based risk assessment, unverified**. No latency or throughput figure is claimed.

## 1. Capacity envelope (from configuration)

| Resource | Setting | Source |
|---|---|---|
| API workers | gunicorn 2 workers (UvicornWorker, async), timeout 60 s | `apps/api/Dockerfile` CMD |
| Proxy timeout | 120 s (prod nginx template) | `infra/nginx/conf.d/hrms.conf.template` |
| DB pool | SQLAlchemy default 5 + 10 overflow per process | `core/db/session.py` |
| Celery | concurrency 2 | `docker-compose.vps.yml` |
| Host | single VPS, no container limits | F-17 |
| Pagination | server-capped `MAX_PAGE_SIZE` and a bounded variant | `shared/pagination.py:50,105` |

## 2. Scenario assessment

| Operation | 100 | 500 | 1,000 | 5,000 | 10,000 | Why |
|---|---|---|---|---|---|---|
| Employee list / search | OK | OK | OK | OK | OK | Paginated, indexed (company_id/status index exists) |
| Per-request auth overhead | OK | OK | OK | Watch | Watch | 4 queries per request plus RBAC (F-27) |
| Daily attendance calculation | OK | OK | OK | Probably OK | Unknown | Per-company task, 25-min soft limit |
| Monthly attendance report / exports | OK | OK | Watch | **Risk** | **Risk** | Built in-request; muster cap 1M cells (10,000 × 31 = 310k fits, but XLSX/PDF building is CPU-heavy on 2 workers) (F-32) |
| Period finalise | OK | Watch | **Risk** | **Risk** | **Risk** | Recalculates open days synchronously inside the request (F-13) |
| Pay-run compute | OK | Watch | **Risk** | **Risk** | **Risk** | Loops every employee in-request against a 60 s worker timeout (`payroll/service.py:3004-3017`) (F-13) |
| Leave balances | OK | OK | OK | Watch | Watch | Ledger aggregation `balances_as_of` |
| Approval inbox | OK | OK | OK | OK | OK | Paginated |
| Roster publishing | OK | OK | Watch | Unknown | Unknown | Not analysed |
| Employee import | OK | OK | OK | OK | Watch | Async task, 1 h limit |
| Login burst (one office IP) | **Fails beyond ~10/min refresh** | | | | | F-03 (functional limit, not capacity) |

"Risk" means likely to exceed the 60 s worker timeout or block one of the two workers long enough to queue other users. A timeout rolls the transaction back (safe), but the action cannot complete.

## 3. Positive design points
- Pagination is capped server-side.
- Exports are capped by days and cells.
- Imports are asynchronous.
- Per-company task fan-out.
- Bounded lock waits.
- Prometheus histograms for latency and DB pool saturation (`HrmsDbPoolSaturated`, `HrmsLatencyP99High`), so measurements can be collected once load exists.

## 4. Required measurements (acceptance for F-13 / F-32)
1. A synthetic company with 1,000 and 5,000 employees, a month of punches and leave.
2. Time: period validate/finalise, pay-run compute, muster XLSX/PDF, attendance summary, leave balances page.
3. Record p95 latency, DB pool usage and worker memory.
4. Anything above ~20 s moves to Celery with progress polling.

Existing evidence for automation scale only: `docs/audits/automation-centre/QUERY_PLAN_EVIDENCE.md`, `SCALE_AND_BATCHING_DESIGN.md` (carried forward).
