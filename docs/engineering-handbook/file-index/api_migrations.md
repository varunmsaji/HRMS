# 21c — File Index: Database migrations (Alembic)

`apps/api/alembic/` — 150 migration revisions, applied in order.

_Generated from source by AST/regex extraction. 'Purpose' is the first sentence of the file's own module docstring (Python), leading/first-export doc comment (TS), or doc comment on the first class (Dart) — not an interpretation; `—` means none was found. 'Defines' lists top-level names._


## `alembic/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `env.py` | 79 | — | `run_sql_file()`, `run_migrations_offline()`, `run_migrations_online()` |

## `alembic/versions/`

| File | LOC | Purpose (first doc comment in the file) | Defines |
|---|---|---|---|
| `20260803124757_init_schema.py` | 28 | Initial schema — ported from v1.0 SQL migration to Alembic (Document 08 §14). | `_run()`, `upgrade()`, `downgrade()` |
| `20260803200000_b1_auth_audit.py` | 69 | B1 auth foundation — audit_log, refresh token family, login lockout. | `upgrade()`, `downgrade()` |
| `20260807140000_company_profile_fields.py` | 105 | Company profile/settings gap-fill — Task C-03 (docs/modules/company/03_Database_Design.md). | `upgrade()`, `downgrade()` |
| `20260807150000_company_setup_progress.py` | 50 | Company setup progress table — Task C-04 (docs/modules/company/03_Database_Design.md §3). | `upgrade()`, `downgrade()` |
| `20260807160000_plan_and_plan_feature.py` | 58 | Plan and plan_feature tables — Task C-05 (docs/modules/company/03_Database_Design.md §4-5). | `upgrade()`, `downgrade()` |
| `20260807170000_subscription.py` | 61 | Subscription table — Task C-06 (docs/modules/company/03_Database_Design.md §6). | `upgrade()`, `downgrade()` |
| `20260807180000_company_feature_flag.py` | 55 | Company feature flag table — Task C-07 (docs/modules/company/03_Database_Design.md §7). | `upgrade()`, `downgrade()` |
| `20260808100000_user_registration_fields.py` | 41 | User name fields — Task C-08 (docs/modules/company/04_API_Design.md §2). | `upgrade()`, `downgrade()` |
| `20260813120000_legal_entity_fields.py` | 73 | Legal Entity field expansion + RLS — Sprint 3A (docs/sprints/SPRINT_3_COMPANY_FOUNDATION.md Feature 2.6, docs/product/08_Database_Architecture.md §4). | `upgrade()`, `downgrade()` |
| `20260813130000_branch_fields.py` | 85 | Branch field expansion + RLS — Sprint 3 (docs/sprints/SPRINT_3_COMPANY_FOUNDATION.md Task 3.1.1, docs/product/08_Database_Architecture.md §4). | `upgrade()`, `downgrade()` |
| `20260813140000_department_fields.py` | 87 | Department field expansion + RLS — Sprint 3 (docs/sprints/SPRINT_3_COMPANY_FOUNDATION.md Feature 3.2, docs/product/08_Database_Architecture.md §4). | `upgrade()`, `downgrade()` |
| `20260813150000_designation_fields.py` | 83 | Designation field expansion + RLS — Sprint 3 (docs/sprints/SPRINT_3_COMPANY_FOUNDATION.md Feature 3.3, docs/product/08_Database_Architecture.md §4). | `upgrade()`, `downgrade()` |
| `20260813160000_grade_fields.py` | 102 | Grade field expansion + RLS + Designation↔Grade link — Sprint 3 (docs/sprints/SPRINT_3_COMPANY_FOUNDATION.md Feature 3.3 Task 3.3.1, docs/product/08_Database_Architecture.md §4). | `upgrade()`, `downgrade()` |
| `20260813170000_shift_rules.py` | 75 | Shift Rules — shift master table (Sprint 3 Feature 4.2 Task 4.2.1, Decision D5; | `upgrade()`, `downgrade()` |
| `20260813180000_employee_foundation.py` | 127 | Employee foundation (E-01) — identity field expansion + number_series allocator. | `upgrade()`, `downgrade()` |
| `20260814090000_employment_lifecycle.py` | 113 | Employment lifecycle (E-03) — status enum lock, rehire linkage, optimistic concurrency. | `upgrade()`, `downgrade()` |
| `20260814100000_employee_assignment.py` | 97 | Employee assignment (E-04) — new columns, FK constraints, indexes. | `upgrade()`, `downgrade()` |
| `20260814110000_employee_shift_assignment.py` | 52 | Employee shift assignment (E-05) — `employee_assignment.shift_id`. | `upgrade()`, `downgrade()` |
| `20260814120000_employee_compensation.py` | 58 | Employee compensation (E-06) — `revision_type`/`revision_reason`. | `upgrade()`, `downgrade()` |
| `20260815120000_role_permission_data_scope.py` | 69 | RBAC data-scope — `role_permission.data_scope` (Employee `SELF`/`REPORTEES`/`REPORTEE_TREE` slice, `docs/modules/employee/25_EMPLOYEE_RBAC_DATA_SCOPE_IMPLEMENTATION_PLAN.md` §20). | `upgrade()`, `downgrade()` |
| `20260815130000_employee_statutory.py` | 103 | Employee statutory (E-07) — new table. | `upgrade()`, `downgrade()` |
| `20260815140000_employee_bank.py` | 101 | Employee banking (E-08) — new table. | `upgrade()`, `downgrade()` |
| `20260818090000_holiday_calendar_expand.py` | 72 | Workforce Calendar W1 (1/5) — expand `holiday_calendar` stub in place. | `upgrade()`, `downgrade()` |
| `20260818100000_holiday_expand.py` | 127 | Workforce Calendar W1 (2/5) — expand `holiday` stub in place; | `upgrade()`, `downgrade()` |
| `20260818110000_weekly_off_pattern.py` | 116 | Workforce Calendar W1 (3/5) — new `weekly_off_pattern` + `weekly_off_rule` tables. | `upgrade()`, `downgrade()` |
| `20260818120000_work_calendar.py` | 162 | Workforce Calendar W1 (4/5) — new `work_calendar`, `work_calendar_holiday_calendar`, `calendar_exception` tables. | `upgrade()`, `downgrade()` |
| `20260818130000_policy_assignment.py` | 115 | Workforce Calendar W1 (5/5) — new `policy_assignment` table. | `upgrade()`, `downgrade()` |
| `20260818140000_shift_version_breaks.py` | 307 | W2 — Shift + Break System: | `upgrade()`, `downgrade()` |
| `20260819090000_widen_policy_assignment_kinds.py` | 55 | W3 (1/4) — widen `policy_assignment.policy_kind` CHECK to admit the three new policy kinds. | `upgrade()`, `downgrade()` |
| `20260819100000_attendance_policy.py` | 261 | W3 (2/4) — new `attendance_policy`, `attendance_policy_version`, `attendance_policy_hour_band`, `attendance_policy_late_band`, `attendance_policy_early_departure_band` tables. | `upgrade()`, `downgrade()` |
| `20260819110000_overtime_policy.py` | 172 | W3 (3/4) — new `overtime_policy`, `overtime_policy_version`, `overtime_policy_rate_row` tables. | `upgrade()`, `downgrade()` |
| `20260819120000_regularization_policy.py` | 168 | W3 (4/4) — new `regularization_policy`, `regularization_policy_version`, `regularization_policy_allowed_type` tables. | `upgrade()`, `downgrade()` |
| `20260820090000_punch.py` | 72 | W4 (1/2) — new `punch` table. | `upgrade()`, `downgrade()` |
| `20260820100000_attendance_day.py` | 178 | W4 (2/2) — new `attendance_day` and `attendance_break` tables. | `upgrade()`, `downgrade()` |
| `20260821090000_shift_roster.py` | 84 | W5 — `shift_roster` table. | `upgrade()`, `downgrade()` |
| `20260822090000_regularization_request.py` | 212 | W6 — `attendance_regularization_request` + `_requested_punch` + `_action`. | `upgrade()`, `downgrade()` |
| `20260823090000_overtime_record.py` | 155 | W7 — `overtime_record` + `overtime_action`. | `upgrade()`, `downgrade()` |
| `20260824090000_attendance_period.py` | 195 | W8 — `attendance_period` + `attendance_period_action` + `attendance_period_summary`. | `upgrade()`, `downgrade()` |
| `20260825090000_leave_day_projection.py` | 95 | W9 — `leave_day_projection` + `attendance_day.work_on_leave_flagged`. | `upgrade()`, `downgrade()` |
| `20260826090000_wd32_attendance_rules.py` | 68 | WD-32 — core-hours breach flag, ON_DUTY overlay columns, cumulative excess-break counter. | `upgrade()`, `downgrade()` |
| `20260828090000_login_lookup_function.py` | 59 | Login/token-refresh tenant lookup: | `upgrade()`, `downgrade()` |
| `20260830090000_leave_l1.py` | 199 | L1 — new `leave_type`, `leave_policy`, `leave_policy_version` tables. | `upgrade()`, `downgrade()` |
| `20260901090000_leave_l2_ledger.py` | 74 | L2 — new `leave_ledger` table (append-only, ADR-0004/DEC-004). | `upgrade()`, `downgrade()` |
| `20260902090000_leave_policy_leave_type_link.py` | 52 | LD-10 — bind `leave_policy` to exactly one `leave_type`. | `upgrade()`, `downgrade()` |
| `20260903090000_policy_assignment_leave_type.py` | 84 | LD-11 — add `leave_type_id` dimension to `policy_assignment` for `LEAVE_POLICY`. | `upgrade()`, `downgrade()` |
| `20260904090000_leave_l4_application.py` | 181 | L4 — `leave_application`/`leave_application_day`/`leave_application_action` (LD-02, LD-05). | `upgrade()`, `downgrade()` |
| `20260905090000_onboarding_o1.py` | 202 | Onboarding O1 — data model. | `upgrade()`, `downgrade()` |
| `20260906090000_onboarding_o2.py` | 48 | Onboarding O2 — disable RLS on onboarding_token. | `upgrade()`, `downgrade()` |
| `20260907090000_employee_bulk_import.py` | 86 | Employee bulk import — batch tracking + per-row error reporting. | `upgrade()`, `downgrade()` |
| `20260908090000_overtime_comp_off_day_length.py` | 43 | Overtime — `comp_off_day_length_minutes` on `overtime_policy_version`. | `upgrade()`, `downgrade()` |
| `20260909090000_leave_l5_comp_off_type.py` | 48 | L5 (1/1 schema) — `is_comp_off` flag on `leave_type`. | `upgrade()`, `downgrade()` |
| `20260910090000_leave_reserve_balance.py` | 44 | Leave — `reserve_balance_on_submission` on `leave_policy_version`. | `upgrade()`, `downgrade()` |
| `20260911090000_leave_combination_rule.py` | 75 | Leave combination rules — new `leave_combination_rule` table. | `upgrade()`, `downgrade()` |
| `20260912090000_leave_maternity_fields.py` | 45 | Maternity leave — informational fields (client spec §F, LEAVE_DECISION_LOG.md LD-17). | `upgrade()`, `downgrade()` |
| `20260913090000_leave_probation_fields.py` | 41 | Probation-based leave rules — new fields on `leave_policy_version` (client spec §9, LEAVE_DECISION_LOG.md LD-18). | `upgrade()`, `downgrade()` |
| `20260914090000_leave_encashment_fields.py` | 46 | Encashment detail — config fields on `leave_policy_version` (client spec §12, LEAVE_DECISION_LOG.md LD-19). | `upgrade()`, `downgrade()` |
| `20260915090000_leave_year_setting.py` | 67 | Leave year configuration — new `leave_year_setting` table (client spec §10, LEAVE_DECISION_LOG.md LD-20). | `upgrade()`, `downgrade()` |
| `20260916090000_leave_statutory_minimum.py` | 82 | Legal compliance floor — `leave_type.statutory_category` + new `statutory_leave_minimum` table (client spec §16, LEAVE_DECISION_LOG.md LD-22). | `upgrade()`, `downgrade()` |
| `20260917090000_leave_hod_approval_stage.py` | 84 | Leave's third approval level — `MANAGER_THEN_HOD_THEN_HR` (LEAVE_DECISION_LOG.md LD-23). | `upgrade()`, `downgrade()` |
| `20260918090000_leave_widen_approval_chain.py` | 36 | Widen `approval_chain` columns to fit `MANAGER_THEN_HOD_THEN_HR` (24 chars) — both `leave_policy_version.approval_chain` and `leave_application.approval_chain` were left at `VARCHAR(20)` (inherited from the original L1/L4 migrations, sized  | `upgrade()`, `downgrade()` |
| `20260919090000_employee_probation_confirmation.py` | 54 | Employee confirmation — minimal unblock for Leave's probation flags (LD-18). | `upgrade()`, `downgrade()` |
| `20260920090000_default_roles_backfill.py` | 164 | Default roles backfill — `HR_ADMIN`/`REPORTING_MANAGER`/`EMPLOYEE` for existing companies, plus `SETTINGS.USER.MANAGE`/`SETTINGS.ROLE.MANAGE` granted to existing `COMPANY_ADMIN` roles. | `upgrade()`, `downgrade()` |
| `20260921090000_account_invite.py` | 89 | Account Invite — `docs/modules/employee/41_EMPLOYEE_ACCOUNT_PROVISIONING_LOGIN_AUDIT_AND_PLAN.md` Phase 2, §6. | `upgrade()`, `downgrade()` |
| `20260922090000_password_reset_token.py` | 45 | Password Reset Token — `docs/modules/employee/ 41_EMPLOYEE_ACCOUNT_PROVISIONING_LOGIN_AUDIT_AND_PLAN.md` Phase 3. | `upgrade()`, `downgrade()` |
| `20260923090000_branch_manager_role.py` | 79 | `BRANCH` data-scope level + `BRANCH_MANAGER` default role. | `upgrade()`, `downgrade()` |
| `20260924090000_branch_manager_attendance_view.py` | 56 | `BRANCH_MANAGER` gains `ATTENDANCE.VIEW` at `BRANCH` scope. | `upgrade()`, `downgrade()` |
| `20260925090000_branch_manager_employee_view_all.py` | 50 | `BRANCH_MANAGER` gains `EMPLOYEE.VIEW_ALL` at `BRANCH` scope. | `upgrade()`, `downgrade()` |
| `20260926090000_approval_authority_backfill.py` | 92 | Approval-authority backfill — grants the three `.APPROVE` codes to `HR_ADMIN` (`COMPANY` scope), `REPORTING_MANAGER` (`REPORTEE_TREE` scope), and `BRANCH_MANAGER` (`BRANCH` scope) for every existing company, mirroring `organisation/service. | `upgrade()`, `downgrade()` |
| `20260927090000_encryption_key_registry.py` | 63 | DATA-01 — the encryption-key registry (`docs/audits/DATA_01_PII_ENCRYPTION_IMPLEMENTATION_PLAN.md` §2.2). | `upgrade()`, `downgrade()` |
| `20260928090000_employee_father_name.py` | 38 | Employee identity — `father_or_husband_name`. | `upgrade()`, `downgrade()` |
| `20260928091000_employee_view_sensitive_backfill.py` | 67 | `EMPLOYEE.VIEW_SENSITIVE` backfill for existing companies. | `upgrade()`, `downgrade()` |
| `20260929090000_employee_address_emergency_contact.py` | 71 | Employee address (present + permanent) and emergency contact — market-parity onboarding-data pass, part 2. | `upgrade()`, `downgrade()` |
| `20260930090000_onboarding_compensation_info.py` | 41 | `onboarding_case.compensation_info` — market-parity onboarding-data pass, part 3. | `upgrade()`, `downgrade()` |
| `20261001090000_employee_experience.py` | 76 | Employee experience (previous employment / PF continuity) — market-parity onboarding-data pass, part 4. | `upgrade()`, `downgrade()` |
| `20261001091000_employee_view_experience_backfill.py` | 62 | `EMPLOYEE.VIEW_EXPERIENCE` backfill for existing companies. | `upgrade()`, `downgrade()` |
| `20261001092000_onboarding_previous_employment_info.py` | 35 | `onboarding_case.previous_employment_info` — market-parity onboarding-data pass, part 4. | `upgrade()`, `downgrade()` |
| `20261002090000_employee_education.py` | 64 | Employee education history — market-parity onboarding-data pass, part 5. | `upgrade()`, `downgrade()` |
| `20261002091000_onboarding_education_info.py` | 33 | `onboarding_case.education_info` — market-parity onboarding-data pass, part 5. | `upgrade()`, `downgrade()` |
| `20261003090000_employee_dependent.py` | 84 | Employee dependents — market-parity onboarding-data pass, part 6 (the hardest remaining gap in the table: | `upgrade()`, `downgrade()` |
| `20261003091000_employee_view_nominee_backfill.py` | 62 | `EMPLOYEE.VIEW_NOMINEE` backfill for existing companies. | `upgrade()`, `downgrade()` |
| `20261003092000_onboarding_nominee_info.py` | 33 | `onboarding_case.nominee_info` — market-parity onboarding-data pass, part 6. | `upgrade()`, `downgrade()` |
| `20261004090000_attendance_payroll_summary_fields.py` | 78 | Payroll input correctness, step 1a — `attendance_day.leave_fraction` and the new `attendance_period_summary` columns (PAY-002/PAY-003), plus the PAY-004/PAY-005 fraction fix for already-computed unlocked rows. | `upgrade()`, `downgrade()` |
| `20261004091000_attendance_day_weekly_off_fraction.py` | 38 | Payroll input correctness, step 1b — `attendance_day.weekly_off_fraction` (PAY-012, `docs/audits/PAYROLL_BUSINESS_DECISIONS.md` decision 3). | `upgrade()`, `downgrade()` |
| `20261004092000_attendance_work_on_leave_resolution.py` | 68 | Payroll input correctness, step 1b — work-on-leave resolution (BUS-012, `docs/audits/PAYROLL_BUSINESS_DECISIONS.md` decision 5). | `upgrade()`, `downgrade()` |
| `20261004093000_employment_pay_basis.py` | 60 | Payroll input correctness, step 1b — `employment.pay_basis` (BUS-001, `docs/audits/PAYROLL_BUSINESS_DECISIONS.md` decision 1) and `attendance_day.unpaid_off_fraction`. | `upgrade()`, `downgrade()` |
| `20261004094000_attendance_day_ot_day_class.py` | 48 | Payroll input correctness — `attendance_day.ot_day_class`. | `upgrade()`, `downgrade()` |
| `20261004095000_attendance_day_engine_version.py` | 27 | Payroll input correctness — `attendance_day.engine_version` (PAY-008). | `upgrade()`, `downgrade()` |
| `20261004100000_leave_negative_floor_and_lop_split.py` | 60 | Leave balance safety, step 2a — PAY-010 / PAY-011 (`docs/audits/PAYROLL_BUSINESS_DECISIONS.md` decisions 8 and 9). | `upgrade()`, `downgrade()` |
| `20261004101000_leave_ledger_idempotency_indexes.py` | 47 | Leave balance safety, step 2 — DAT-001: | `upgrade()`, `downgrade()` |
| `20261004102000_leave_cancel_after_start.py` | 56 | Leave balance safety, step 2 — who may cancel an approved leave (`docs/audits/PAYROLL_BUSINESS_DECISIONS.md` decision 10). | `upgrade()`, `downgrade()` |
| `20261004103000_leave_year_end_action.py` | 58 | Leave balance safety, step 2 — year-end rule per leave type (`docs/audits/PAYROLL_BUSINESS_DECISIONS.md` decision 11). | `upgrade()`, `downgrade()` |
| `20261004104000_attendance_period_legal_entity.py` | 112 | Period grain, step 3 — attendance periods per legal entity (`docs/audits/PAYROLL_BUSINESS_DECISIONS.md` decision 14: | `upgrade()`, `downgrade()` |
| `20261004105000_payroll_salary_structure.py` | 190 | Payroll Phase 5.1 — salary components, salary structures and employee salary assignment (`docs/modules/payroll/00_PAYROLL_IMPLEMENTATION_PLAN.md`, decisions D1–D6). | `_rls()`, `upgrade()`, `downgrade()` |
| `20261004106000_payroll_pay_run.py` | 191 | Payroll Phase 5.2 — the pay run (`docs/modules/payroll/00_PAYROLL_IMPLEMENTATION_PLAN.md`). | `_rls()`, `upgrade()`, `downgrade()` |
| `20261004107000_payroll_statutory_rate.py` | 92 | Payroll Phase 5.3 — the statutory rate master (`docs/modules/payroll/ 00_PAYROLL_IMPLEMENTATION_PLAN.md`, FR-PAY-005). | `upgrade()`, `downgrade()` |
| `20261004108000_payroll_payslip.py` | 68 | Payroll Phase 5.4 — payslips and bank advice (`docs/modules/payroll/ 00_PAYROLL_IMPLEMENTATION_PLAN.md`, FR-PAY-017/018). | `upgrade()`, `downgrade()` |
| `20261004109000_payroll_arrears.py` | 80 | Payroll Phase 5.5 — arrears (`docs/modules/payroll/00_PAYROLL_IMPLEMENTATION_PLAN.md`, FR-PAY-010, AC-PAY-023.1, decision 15 / D7). | `upgrade()`, `downgrade()` |
| `20261004110000_payroll_income_tax.py` | 54 | Payroll Phase 5.6 — income tax (TDS), new regime only (`docs/modules/payroll/ 00_PAYROLL_IMPLEMENTATION_PLAN.md`, FR-PAY-011). | `upgrade()`, `downgrade()` |
| `20261004111000_encryption_key_local_wrapping.py` | 27 | RELEASE_HARDENING_PHASE_3A — rename `encryption_keys.kms_key_arn` to `wrapping_key_id` (`docs/audits/RELEASE_HARDENING_PHASE_3A_SECURITY_REMEDIATION.md` §9). | `upgrade()`, `downgrade()` |
| `20261004112000_email_verification.py` | 62 | SEC-09 (RELEASE_HARDENING_PHASE_3A_SECURITY_REMEDIATION.md) — email verification. | `upgrade()`, `downgrade()` |
| `20261005090000_face_attendance.py` | 160 | Face attendance (1/n) — face enrollment profile + verification attempt log. | `upgrade()`, `downgrade()` |
| `20261006090000_face_enrollment_window.py` | 113 | Face attendance (2/n) — HR-opened, one-time self-enrollment windows + HR approval. | `upgrade()`, `downgrade()` |
| `20261007090000_face_attendance_facepp_provider.py` | 48 | Face attendance (2/n) — allow 'FACEPP' as a face-provider value. | `upgrade()`, `downgrade()` |
| `20261008090000_compensation_ctc_positive.py` | 47 | Employee compensation — CTC must be strictly positive (DB backstop). | `upgrade()`, `downgrade()` |
| `20261009090000_history_tables_append_only.py` | 54 | PRA-16 - leave history and the audit log are append-only for the runtime role. | `upgrade()`, `downgrade()` |
| `20261009091000_leave_application_day_half_width.py` | 26 | `leave_application_day.half` could not store `SECOND_HALF`. | `upgrade()`, `downgrade()` |
| `20261010090000_leave_default_role_grants.py` | 84 | Leave decisions 12 and 13 - default role grants and the approval-reassign permission. | `_codes()`, `upgrade()`, `downgrade()` |
| `20261010091000_leave_hardening_schema.py` | 86 | Leave hardening - year-end processing marker and the maximum-consecutive-days policy field. | `upgrade()`, `downgrade()` |
| `20261011090000_idempotency_key.py` | 67 | Idempotency keys (LM-03) - retry-safe leave adjustments, encashments and applications. | `upgrade()`, `downgrade()` |
| `20261012090000_pay_run_arrear_applied_sequence.py` | 85 | PAY-A03 — a database guard against paying the same arrear twice. | `upgrade()`, `downgrade()` |
| `20261013090000_payroll_finalised_immutable.py` | 209 | PAY-B05 - a FINALISED / PAID pay run is immutable in the database, not only in the application. | `upgrade()`, `downgrade()` |
| `20261014090000_employee_document.py` | 76 | Employee Document — post-onboarding document management. | `upgrade()`, `downgrade()` |
| `20261014091000_employee_view_documents_backfill.py` | 86 | `EMPLOYEE.VIEW_DOCUMENTS` backfill for existing companies. | `upgrade()`, `downgrade()` |
| `20261015090000_face_liveness_session.py` | 119 | Face attendance (4/n) — server-issued liveness challenges for face punching. | `upgrade()`, `downgrade()` |
| `20261017090000_face_integrity_hardening.py` | 121 | Face attendance (5/n) — enrollment attempt log, per-frame identity decisions, provider-body minimisation. | `upgrade()`, `downgrade()` |
| `20261018090000_face_base_release_hardening.py` | 95 | Face attendance (6/n) — base-release hardening: | `upgrade()`, `downgrade()` |
| `20261019090000_platform_console.py` | 130 | Platform super-admin console (1/1) — company approval lifecycle + platform identity. | `upgrade()`, `downgrade()` |
| `20261020090000_employee_role_self_attendance.py` | 46 | Grant the system EMPLOYEE role SELF-scoped attendance permissions (API audit C-1). | `upgrade()`, `downgrade()` |
| `20261021090000_email_log.py` | 62 | Platform email log — one append-only row per outgoing email (sent, failed or dev-logged), readable only through the platform console. | `upgrade()`, `downgrade()` |
| `20261022090000_face_opensource_engine.py` | 94 | Face attendance (6/n) - open-source engine: | `upgrade()`, `downgrade()` |
| `20261026090000_hr_admin_attendance_onboarding_grants.py` | 54 | Grant the system HR_ADMIN role company-wide attendance read and onboarding permissions. | `upgrade()`, `downgrade()` |
| `20261027090000_email_outbox.py` | 74 | Transactional e-mail outbox: | `upgrade()`, `downgrade()` |
| `20261027091000_onboarding_case_email_unique.py` | 79 | One live onboarding case per candidate e-mail within a company (database-level backstop). | `upgrade()`, `downgrade()` |
| `20261027092000_attendance_day_tenant_fk.py` | 87 | attendance_day must reference an employee of the SAME company (database-level invariant). | `upgrade()`, `downgrade()` |
| `20261028090000_onboarding_message.py` | 70 | Tenant-scoped history of onboarding invitations HR approved and sent. | `upgrade()`, `downgrade()` |
| `20261029090000_hr_admin_calendar_grants.py` | 55 | Grant the system HR_ADMIN role work-calendar and holiday management. | `upgrade()`, `downgrade()` |
| `20261030090000_attendance_geofencing.py` | 139 | Attendance geofencing: | `upgrade()`, `downgrade()` |
| `20261031090000_shift_tenant_fk.py` | 110 | shift_roster and attendance_regularization_request must reference a shift of the SAME company. | `upgrade()`, `downgrade()` |
| `20261101090000_face_provider_comparison.py` | 115 | Face attendance (7/n) - shadow provider comparison: | `upgrade()`, `downgrade()` |
| `20261102090000_early_in_allowance.py` | 40 | Attendance policy: how early a self-service punch-in may be, before the shift starts. | `upgrade()`, `downgrade()` |
| `20261103090000_break_management.py` | 402 | Attendance break management V1: | `upgrade()`, `downgrade()` |
| `20261104090000_face_enrollment_policy.py` | 52 | Company face-enrollment policy: | `upgrade()`, `downgrade()` |
| `20261105090000_in_app_notification.py` | 77 | Generic in-app notification feed: | `upgrade()`, `downgrade()` |
| `20261106090000_shift_coverage_and_swaps.py` | 85 | Shift coverage target (`shift.min_staff`) and shift swap requests (`shift_swap_request`). | `upgrade()`, `downgrade()` |
| `20261107090000_face_azure_provider.py` | 48 | Face attendance - Azure AI Face provider value. | `_set()`, `upgrade()`, `downgrade()` |
| `20261108090000_backfill_auto_codes.py` | 46 | Auto-generated master-data codes - backfill missing codes. | `upgrade()`, `downgrade()` |
| `20261109090000_punch_supersedes.py` | 38 | Punch: let an approved wrong-punch correction replace the punch it corrects. | `upgrade()`, `downgrade()` |
| `20261110090000_face_compreface_provider.py` | 60 | Face attendance - CompreFace provider value. | `_set()`, `_shadow_set()`, `upgrade()`, `downgrade()` |
| `20261111090000_salary_structure_employee_owned.py` | 48 | Payroll - a salary structure owned by one employee. | `upgrade()`, `downgrade()` |
| `20261114090000_company_login_code.py` | 132 | Company login code + employee-ID login lookup. | `upgrade()`, `downgrade()` |
| `20261115090000_shift_remediation.py` | 127 | Shift remediation: punch-ownership limits, recalculation queue, punch dismissal, swap expiry. | `upgrade()`, `downgrade()` |
| `20261116090000_overtime_supersede_action.py` | 71 | Overtime remediation (AC-01): | `upgrade()`, `downgrade()` |
| `20261116100000_leave_balance_shortfall.py` | 100 | Leave reconciliation (AC-03, P-E): | `upgrade()`, `downgrade()` |
| `20261116110000_leave_application_half_day.py` | 93 | R-1 (pre-commit review): | `upgrade()`, `downgrade()` |
| `20261116120000_attendance_policy_mark_credit_ceiling.py` | 67 | R-2 (owner decision D-01b): | `upgrade()`, `downgrade()` |
| `20261117090000_shift_name_unique.py` | 106 | One live shift name per company, and no blank shift name (database-level backstop). | `upgrade()`, `downgrade()` |
| `20261122090000_user_branch_access.py` | 188 | Admin-assigned branch access for HR and branch managers: | `upgrade()`, `downgrade()` |
| `20261124090000_notification_device_token.py` | 66 | Push notification device tokens: | `upgrade()`, `downgrade()` |
| `20261125090000_attendance_digest_setting.py` | 60 | Per-company opt-out for the attendance digest emails: | `upgrade()`, `downgrade()` |

**Totals for this document:** 150 files, 13,252 lines.