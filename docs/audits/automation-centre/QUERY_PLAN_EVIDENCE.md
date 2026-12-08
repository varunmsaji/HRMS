# Query plan evidence for the paged templates (Gate 1 remediation)

Measured on a **disposable** database (`hrms_p12_plans`, a copy of the migrated schema on the local development Postgres container, never `hrms_dev`) with synthetic data: two companies, 1,000,000 rows each in `leave_application`, `overtime_record` and `attendance_regularization_request` (0.5% pending, spread over two years), and 5,000 employees per company with 365 days of `attendance_day` (3.65 million rows; 5% incomplete in the last 14 days). Single connection, shared development container, partly cold cache: **plan shapes and orders of magnitude, not production latency.** `EXPLAIN (ANALYZE, BUFFERS)`, one run each.

## Pending-approval page (500 requests, oldest first)

| Table | Plan today | Time | Buffers |
|---|---|---|---|
| `leave_application`, first page | parallel sequential scan of the whole table, top-N sort | **495 ms** | about 50,000 read |
| `leave_application`, later page | bitmap scan on `company_id` only (1,000,000 rows), filter, sort | **210 ms** | about 50,000 read |
| `overtime_record` | bitmap scan on `(company_id, status)`, sort 5,000 | 111 ms | about 5,000 read |
| `attendance_regularization_request` | bitmap scan on `(company_id, status)`, sort 5,000 | 16 ms | about 5,000 read |

`leave_application` has indexes only on `company_id` and `(company_id, employee_id)`: no status or time index, unlike the other two. Every page of every tick therefore reads most of the company's leave history, and the cost grows with the **table**, not with the pending requests. The `(submitted_at AT TIME ZONE ...)::date` predicate cannot use an index, so only an index that supplies the order and a partial predicate helps.

**Candidate (tested only in the disposable database, then dropped):**
`CREATE INDEX ... ON leave_application (company_id, submitted_at, id) WHERE status = 'SUBMITTED' AND approval_stage IS NOT NULL`
First page **1.8 ms**, later page **1.7 ms**, about 80 buffers (versus 495 ms / 210 ms / 50,000). Roughly 275 times faster and independent of table size.

**Recommendation:** a partial index like this on `leave_application` is justified and low risk (partial, small, additive), but it is a migration in the leave module and **has not been created**; it needs a separate approval. `overtime_record` and `attendance_regularization_request` are acceptable at this volume (each page re-reads the pending rows, so cost grows with pending requests times pages); equivalent partial indexes are a later option if pending counts grow into the tens of thousands.

## Missing punch (employee page and manager page, lookback 14 days)

Both use `attendance_day_company_date_status_idx (company_id, attendance_date, attendance_status)`. Employee page 888 ms on a cold cache (about 2,500 heap reads for 3,485 rows), manager page 198 ms warm. Each page re-aggregates the whole window and filters by cursor afterwards, so cost grows with *pages x window rows*: fine for thousands of incomplete people a day, quadratic in principle beyond that. No index change is recommended yet; the real fix at very large scale would be an index starting `(company_id, employee_id, ...)` or a different page order, to be decided after a benchmark on production-shaped data.

## Not measured

`PROBATION_ENDING` (the window is small and bounded by hires), the absence manager query (small), a multi-company concurrent load, contention with application traffic, a warm production cache, and any table above two million rows.


## Repeat inside the scratch database (100k, then 1M rows; one company; warm cache)

Re-run as required in `hrms_p12_scratch` itself (synthetic company id, rows deleted and the tables vacuumed afterwards; the earlier two-company run was in a separate disposable database that has been dropped). Same 0.5% pending, 500-row pages.

| Table | 100,000 rows | 1,000,000 rows |
|---|---|---|
| `leave_application` (no status index) | sequential scan, 6.8 ms | **parallel sequential scan, 24,873 buffers read, 34.8 ms** |
| `overtime_record` | index scan on `(company_id, status)`, 0.5 ms | 17.4 ms |
| `attendance_regularization_request` | index scan on `(company_id, status)`, 0.4 ms | 16.8 ms |

With the candidate partial index on `leave_application` at 1,000,000 rows: first page **1.56 ms**, a late page **1.44 ms**, index size **304 kB** against a 195 MB table (probe index dropped afterwards). The 495 ms in the earlier cold two-company run was dominated by disk reads; with a warm cache at 1M rows the same query is 35 ms. **Assessment:** at 100k rows nothing needs an index; at 1M the leave query already reads about 200 MB per page and the cost keeps growing with the table, while the index makes it independent of table size. The recommendation (a partial index in the leave module, separate approval) stands, with the honest caveat that at one company and a warm cache the saving is tens of milliseconds, not seconds. 10M rows was not attempted.
