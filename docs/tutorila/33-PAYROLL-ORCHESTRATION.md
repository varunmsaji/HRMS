# 33 — Payroll service orchestration

The pure engine in doc 10 answers "what is this employee's net?" `PayRunService` answers "when is that number allowed to become a payslip?" Amounts are integer minor units. Every transition is compare-and-set on status and version. A lost race is 409 with the current run, not a silent overwrite.

## 1. The states

`DRAFT` → `INPUTS_LOCKED` → `COMPUTED` → `APPROVED` → `FINALISED` → `PAID`.

`lock_inputs` only from `DRAFT`. It asks attendance for the closed period covering the run's month and legal entity. No closed period means the inputs are unavailable and the lock is refused. It stores the attendance period id and version, builds one snapshot row per employee, and counts how many snapshots already have an error.

`compute` runs from `INPUTS_LOCKED` or again from `COMPUTED`. For each employee it calls `compute_employee` on the snapshot (the engine in doc 10). Net is compared with the previous finalised run for the same legal entity. A move larger than the company's variance threshold is flagged. Zero previous net is flagged if the new net is not zero. An old acknowledgement is kept only when the net it explained is unchanged. The actor is stored as `computed_by_user_id`.

`approve` is only from `COMPUTED`, and only by someone else. The computer cannot approve their own run (`PayRunMakerCheckerError`). Open errors or unacknowledged variances block it. Then two checks run: the attendance period is still `CLOSED` at the version that was locked, and a fresh snapshot built the same way still matches the stored one (employment, CTC, statutory profile, structure, bank, rates, attendance summary, the set of employees). Arrears and year-to-date tax are left out of that fingerprint on purpose. A mismatch does not patch the run. It must be rolled back and locked again.

`finalise` is only from `APPROVED`, and it is the point of no return (ADR-0005). It takes the payroll-finalise lock for the legal entity, then a shared attendance-period-close lock, then re-reads the run. The order matters: two finalisations of one entity take turns, so the second sees what the first already paid as arrears, and the attendance period cannot be reopened until this transaction commits. Each arrears item is compared with what that prior run actually paid. Adjustments are marked applied, and a unique-constraint failure means this correction was already paid. Payslip header facts are frozen on each employee row, then status becomes `FINALISED`. Later corrections are a later run's arrears, not an edit of this one.

`mark_paid` is a status and an audit row. There is no payment gateway. `PAID` is the company saying the money went out.

## 2. Rollback

You can roll `INPUTS_LOCKED`, `COMPUTED`, or `APPROVED` back to `DRAFT`, or `COMPUTED` and `APPROVED` back to `INPUTS_LOCKED`. Going to draft deletes the employee snapshot rows and forgets the attendance period version. Going to locked clears computed numbers, lines, and variance acknowledgements, and keeps the snapshots. `FINALISED` and `PAID` are not in the map. A reason is stored on the run.

## 3. Structures and statutory rates

A salary structure version is a draft until publish. Publish closes the previous published version the day before `effective_from` and refuses a date that is not after that previous start. Employees on the structure pick up the new version from that date. A pay run that already snapshotted the old version keeps it.

Statutory rates are effective-dated per company. Verification is maker-checker against the audit log, not against a column on the rate. It fails closed unless the audit trail reconciles with `version`, every editor is a known user, and the verifier did not author a create or update since the last verification. A seeded default that was never edited can be verified. Any later edit clears the sign-off.

## 4. What a snapshot contains

Who is in the run, what attendance it freezes, and how arrears reprice an old month are in [35 §6](35-DECISION-SCREENS-AND-REPAIR.md). The segment-by-segment salary split and the payslip PDF layout were not read line by line. The state machine, the attendance coupling, the variance rule, the two locks, and the statutory verifier are in the sections above.

## 5. What to say if asked

* Payroll does not recompute attendance. It refuses to lock until a period is closed, and it refuses to approve or finalise if that closed snapshot moved.
* The person who computed cannot approve. The person who edited a statutory rate cannot verify it.
* Finalised means immutable. Paid means recorded as paid. Neither sends money.
* Two finalisations of one legal entity are serialised so arrears are not paid twice.
