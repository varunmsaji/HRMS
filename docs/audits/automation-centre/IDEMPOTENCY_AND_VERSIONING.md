# Idempotency and template versioning (F-03) and invalid-rule visibility (F-04)

Phase 1.1, local implementation. Everything below was read from the code after the change and exercised by the tests named; nothing was run against staging or production.

## 1. The problem (verified before changing anything)

`engine._key` built every idempotency key as `rule_id : template.version : kind : ident : period`, for the day's sweep and for each subject, and the notification's dedupe key was `AUTO:<key>`. A template version bump therefore changed every key for the same rule, company and business date. The finished sweep and finished subjects were no longer found, a new sweep could be claimed and every subject re-delivered, and `notify`'s own dedupe key (which embeds the same key) would not stop it. The stored `automation_rule.template_version` was written but never compared. Unknown templates and invalid stored parameters were counted and logged only; a stored configuration that was not a JSON object (for example `[]`) raised inside `run_company` and would have stopped every rule of that company for the tick.

## 2. Options compared

| Criterion | Option 1: stable identity (version out of the key, kept as metadata) | Option 2: disable and audit on version mismatch | Chosen: both, in this order |
|---|---|---|---|
| Duplicate notification risk | A version bump cannot re-key work: none from the key. An incompatible bump would still run new semantics unreviewed | None while disabled. After re-enable on the same day the key still contains the old version if left in, so a same-day re-enable would resend | None: keys never change with the version, and an incompatible version does not run until reviewed |
| Historical execution records | Interpretable if the version is stored on the row | Old rows keep their keys and meaning | Version recorded in `trace.template_version` when the row is created, never rewritten |
| Existing rules | Keep running across bumps, even when parameters changed meaning | Stop on any bump until an administrator acts | Stop on a bump until an administrator acts; settings are re-validated on re-enable |
| Retry behaviour | Unchanged and safe: same keys | Retry refused while the rule is off | Retry and the next tick find the same executions; a failed subject is retried once the rule is on again |
| Compatibility | Needs no migration if nothing is stored yet | Needs an audited, system-actor write path | Needs the system audit write and no schema change |
| Rollback | Rolling the code back to the previous version makes the rule outdated the other way and it is switched off again, not silently run | Same | Same: a rollback is also a version change and is gated the same way |
| Future upgrades | A bump is cheap but unsafe to leave ungated | A bump needs an administrator action for every rule | A bump is deliberate: bump only when stored parameters or subject meaning change; message wording changes do not need one |

Option 1 alone is unsafe (an incompatible template would run unreviewed). Option 2 alone is unsafe (a same-day re-enable resends because the keys change). The combination removes both risks, so it was implemented.

## 3. Implementation

- `engine._key(rule_id, kind, ident, period)`: no version. `sweep_key(rule_id, business_date)` and `subject_key(rule_id, subject)` lost their `template` argument.
- Version metadata: `trace.template_version` is written when an execution row is first created (`ON CONFLICT DO NOTHING`, so the first version wins) and on the sweep's final trace.
- `engine._check_rule`: in order, template exists (`unknown_template`); the rule's stored `template_version` equals the template's (`unsupported_template_version`); the stored configuration is a JSON object (`invalid_configuration`); it validates (`invalid_params`). `RuleSnapshot.params` is `None` for a non-object, so a malformed value no longer crashes the company's tick.
- `engine._switch_off_outdated_rule`: for `unsupported_template_version` only, one UPDATE (`enabled = false`, guarded by `AND enabled AND template_version = :stored`) and, only for the tick that flipped it, an audit row `AUTOMATION_RULE_DISABLED_TEMPLATE_VERSION` with no actor (the system), `before {enabled, template_version}` and `after {enabled false, template_version, supported_template_version}`.
- Turning the rule on is the administrator action: `set_enabled` already validated the stored parameters against the current template and re-stamped `template_version`; its audit row now records the version before and after.
- `RuleRead.outdated` tells the screen a rule was saved under another version, whether or not it is currently on.

## 4. Invalid-rule visibility (F-04)

`_record_marker` writes one `SKIPPED` execution on the rule's history (`subject_type RULE`, `skip_reason` = the reason) per rule, reason and day, with key kind `SKIP-<reason>`, so it can never be, or block, a real sweep. The reasons are the four above plus `no_valid_company_timezone`. Each new marker increments `hrms_automation_rule_skips_total{reason}` and writes one warning log line; repeated ticks on the same day write nothing. Nothing is sent.

Dates: for the four rule-specific reasons the company's time zone is valid, so the marker carries the company-local business date. Only the time-zone marker is dated with the UTC day it was noticed, and only that one is flagged `date_is_utc_detection`; the UTC date is never used as a business date.

Needs attention (`GET /stats`): a rule is listed when its latest check failed, partly finished or died; when its latest check is a marker newer than the rule's last change (a correction clears it at once); or when it is outdated, enabled or not. Branch-limited HR (`visibility none`) still receive an empty list and no run status; company-wide HR (`status`) receive the list; company administrators receive everything. The query is scoped by `company_id` and runs under row-level security, so another company's rules never appear.

Correcting a rule needs no special step: once the stored configuration validates, the next due tick runs it normally for the same business date (the marker's key can never collide with the sweep's key).

## 5. Tests (all executed locally on a disposable database as the runtime role `hrms_app`)

`tests/integration/modules/automation/test_versioning_and_invalid_rules.py` (17 cases):

| Requirement | Test |
|---|---|
| A version change must not resend a completed notification for the same business date | `test_a_version_change_does_not_resend_what_was_already_sent` (keys before are a subset of keys after; one extra row, the marker) |
| An incompatible version must not execute silently; it is audited, once, and visible | `test_a_rule_under_another_version_is_switched_off_audited_and_visible` (three ticks, one marker, one audit row with no actor) |
| A historical execution stays interpretable | `test_a_historical_execution_stays_interpretable_after_the_template_updates` (version 1 on the first day's rows, version 2 on the next day's, earlier rows untouched) |
| A failed execution keeps safe retry across a version change | `test_a_failed_subject_keeps_its_safe_retry_across_a_version_change` (only the failed person is attempted again, once) |
| Retrying a finished action does not deliver again | `test_retrying_a_finished_action_after_a_version_change_sends_nothing` |
| Concurrent execution still delivers exactly once | `test_concurrent_ticks_after_a_version_change_still_send_exactly_once` (six simultaneous ticks, one sweep) |
| `outdated`, Needs attention and the enable path through the API, audit before and after | `test_the_outdated_flag_and_the_enable_path_through_the_api` |
| Unknown template, invalid parameters (two shapes), malformed configuration (four JSON shapes) each recorded once per day, nothing sent, counted, dated with the company business date | `test_a_rule_that_cannot_run_is_visible_once_a_day_and_sends_nothing` (7 parametrised cases) |
| Correcting the configuration restores normal execution and the marker stops being the latest check | `test_a_corrected_rule_runs_normally_and_the_marker_stops_being_the_latest` |
| An invalid rule never stops a valid one in the same company | `test_one_invalid_rule_never_stops_a_valid_one_in_the_same_company` |
| Tenant isolation and role tiers of Needs attention | `test_needs_attention_is_visible_to_the_right_people_and_only_in_the_right_company` |
| Invalid timezone (unchanged behaviour, counters renamed) | existing five timezone engine tests |

Web (vitest): the four marker reasons are explained in words, a stale marker does not raise "Needs attention", an outdated rule shows "Needs review".

Limits of this evidence: the concurrency test runs several coroutines in one process against real Postgres (database-level), not several processes. No negative control (deliberately restoring the version-in-key behaviour) was run for these tests; the key-stability assertion would fail for any design that changes keys with the version, but that is argued, not demonstrated.

## 6. Compatibility and rollout note

Key format changed. No environment holds Automation rows (the feature is unmerged and no rule is enabled anywhere), so no migration was written. If rows existed in some environment, their old keys would no longer match: the day's work would be treated as new once. Check that before applying this build to any environment where a rule has already run.
