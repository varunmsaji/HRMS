# Database audit (2026-11-28)

| File | Purpose |
|---|---|
| [01-AUDIT-REPORT.md](01-AUDIT-REPORT.md) | What exists, evidence, findings by severity, capacity analysis, option comparison |
| [02-IMPLEMENTATION-PLAN.md](02-IMPLEMENTATION-PLAN.md) | Proposed target, backup/DR/migration design, phased tasks, decisions needing approval |
| [03-vps-readonly-check.sh](03-vps-readonly-check.sh) | Read-only script to run on the VPS to complete the unverified parts |

Audit only. No application, VPS, database, container, Git or backup changes were made.

Later additions: `06-phase1-vps-readonly.sh` (read-only VPS inspection), `07-TIER-S-IMPLEMENTATION-PLAN.md` (schema-only recovery plan), plus the Phase 0/1 reports (`PHASE_0_*`, `PRODUCTION_BACKUP_COVERAGE`, `ENCRYPTION_KEY_*`, `ARCHITECTURE_RECONCILIATION`, `DATABASE_RECOVERY_GAPS`, `LAPTOP_BACKUP_RESTORE_REPORT`, `PHASE_1_RECOMMENDATIONS`).
