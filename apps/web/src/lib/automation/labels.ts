import type { AutomationExecution, DryRunResult, LastRun, RunStatus } from "@/lib/automation/types";

export const STATUS_LABEL: Record<RunStatus, string> = {
  PENDING: "Waiting",
  RUNNING: "Running",
  SUCCEEDED: "Done",
  PARTIAL: "Partly done",
  FAILED: "Failed",
  SKIPPED: "Skipped",
  DEAD: "Gave up",
};

export type StatusTone = "success" | "warning" | "danger" | "secondary" | "info";

export const STATUS_TONE: Record<RunStatus, StatusTone> = {
  PENDING: "secondary",
  RUNNING: "info",
  SUCCEEDED: "success",
  PARTIAL: "warning",
  FAILED: "danger",
  SKIPPED: "secondary",
  DEAD: "danger",
};

/** A daily check that has not finished yet: it works through a large company over several
 * scheduler runs and carries on by itself. It is waiting for its next turn, not a problem. */
export function isContinuing(
  status: RunStatus,
  trace: Record<string, number | boolean | string> | undefined,
): boolean {
  return status === "PENDING" && trace?.phase === "continuing";
}

/** A run that needs a person's attention. */
export function needsAttention(status: RunStatus, skipReason?: string | null): boolean {
  return (
    status === "FAILED" ||
    status === "PARTIAL" ||
    status === "DEAD" ||
    (status === "SKIPPED" && skipReason != null && MARKER_REASONS.includes(skipReason))
  );
}

/** The company's time zone is missing or not valid, so the check could not decide today's date. */
export const NO_TIMEZONE = "no_valid_company_timezone";

/** Every reason a rule could not run that the scheduler records as a visible marker. */
export const MARKER_REASONS: readonly string[] = [
  NO_TIMEZONE,
  "unknown_template",
  "unsupported_template_version",
  "invalid_params",
  "invalid_configuration",
];

const REASONS: Record<string, string> = {
  delivery_incomplete: "The notification could not be created.",
  delivery_error: "Something went wrong while preparing the notification.",
  attempts_exhausted: "Gave up after three tries.",
  discovery_limit:
    "This automation matched more people than it can check in one pass, so it stopped. Nothing was lost; contact support.",
  rule_disabled:
    "The automation was switched off before everyone had been told. Those already told are not told again if it is switched back on today.",
  expired_unfinished:
    "The day ended before everyone had been told. Those already told are not told again; the next day's check starts afresh.",
  discovery_or_delivery_error: "Something went wrong while checking who to tell.",
  no_recipient: "There was nobody to notify.",
  no_longer_applicable: "No longer applies.",
  unknown_template: "This automation no longer exists in this version of the product, so it could not run.",
  unsupported_template_version:
    "This automation was updated. It has been switched off: review its settings and turn it on again.",
  invalid_params: "Its saved settings are no longer valid, so it could not run. Open the settings, correct them and save.",
  invalid_configuration: "Its saved settings are damaged, so it could not run. Open the settings and save them again.",
  [NO_TIMEZONE]: "The company's time zone is missing or not valid, so this check could not run. Set it in company settings.",
};

export function reasonLabel(code: string | null | undefined): string | null {
  if (!code) return null;
  return REASONS[code] ?? "See the support reference for details.";
}

const SUBJECT: Record<string, string> = {
  RULE: "Daily check",
  EMPLOYEE: "Employee",
  MANAGER: "Manager",
  LEAVE: "Leave request",
  OVERTIME: "Overtime request",
  REGULARIZATION: "Attendance correction",
};

export function subjectLabel(type: string): string {
  return SUBJECT[type] ?? type;
}

/** One line for a template card: what the last daily check did. Counts only. */
export function lastRunSummary(run: LastRun): string {
  const n = (key: string) => (typeof run.summary[key] === "number" ? (run.summary[key] as number) : 0);
  const parts: string[] = [];
  if (run.status === "SKIPPED" && run.skip_reason) return reasonLabel(run.skip_reason) ?? "Skipped.";
  if (isContinuing(run.status, run.summary) && typeof run.summary.finished === "number")
    return `In progress: ${run.summary.finished} done so far. It carries on automatically.`;
  // No counts at all (a caller who may see the status only): say nothing rather than "nobody".
  if (!("subjects" in run.summary)) return "";
  if (n("subjects") === 0) return "Nobody needed a note.";
  if (n("succeeded")) parts.push(`${n("succeeded")} notified`);
  if (n("skipped")) parts.push(`${n("skipped")} skipped`);
  if (n("failed")) parts.push(`${n("failed")} failed`);
  if (n("dead")) parts.push(`${n("dead")} gave up`);
  if (n("done")) parts.push(`${n("done")} already done`);
  return parts.length ? `${parts.join(", ")}.` : `${n("subjects")} checked.`;
}

/** One line for a daily check's History row. Figures are the whole day's, from the per-person rows
 * (`totals`), and say plainly what they are: "this run" is only the latest pass. Nothing here
 * claims a count the data cannot support: how many people remain is unknown until a pass has read
 * the last page. */
export function sweepDetail(row: AutomationExecution): string {
  const n = (key: string) => (typeof row.trace[key] === "number" ? (row.trace[key] as number) : 0);
  const t = row.totals;
  const reason = reasonLabel(row.failure_code ?? row.skip_reason);
  const told = t ? `${t.finished} done so far` : "";
  if (isContinuing(row.status, row.trace)) {
    const run = n("succeeded") + n("skipped") + n("failed") + n("dead");
    return `In progress: ${told || `${n("finished")} done so far`} (this run: ${run}). It carries on at the next check; how many remain is not known until it has read everyone.`;
  }
  if (reason) {
    const lead = reason;
    return t && t.finished > 0 && row.failure_code !== "discovery_limit"
      ? `${lead} ${t.finished} were done before it stopped.`
      : lead;
  }
  if (!t) {
    // A row from before whole-day totals existed (or an older API): its own figures are all there is.
    const subjects = n("subjects");
    return subjects === 0 ? "Nobody needed a note." : `${subjects} checked, ${n("succeeded")} notified.`;
  }
  const found = row.trace.complete === true ? n("discovered") : null;
  const parts: string[] = [];
  if (t.succeeded) parts.push(`${t.succeeded} notified`);
  if (t.skipped) parts.push(`${t.skipped} skipped`);
  if (t.failed) parts.push(`${t.failed} failed`);
  if (t.dead) parts.push(`${t.dead} gave up`);
  if (t.pending) parts.push(`${t.pending} waiting`);
  if (found !== null) {
    // Reminders that repeat weekly are told once for the week: people told on an earlier day are
    // found again today but have no row of today's. Only a finished scan can say how many; it is
    // the difference between everyone found and everyone accounted for today.
    const earlier = found - (t.finished + t.failed + t.pending);
    if (earlier > 0) parts.push(`${earlier} already done earlier`);
  }
  if (found === 0 && parts.length === 0) return "Nobody needed a note.";
  const lead = found !== null ? `${found} found: ` : "";
  return parts.length ? `${lead}${parts.join(", ")}.` : `${lead}${n("subjects")} checked.`;
}

/** The preview's headline. A preview that stopped early shows a lower bound and says so: it is
 * never worded as a final total. */
export function previewHeadline(preview: DryRunResult): string {
  const exact = preview.total_exact !== false;
  if (preview.total === 0) {
    return exact ? "Nobody would be told today." : "Nobody was found before the preview stopped.";
  }
  const noun = preview.total === 1 ? "note" : "notes";
  return exact
    ? `${preview.total} ${noun} would be sent today.`
    : `At least ${preview.total} ${noun} would be sent today.`;
}

/** The line under a preview that stopped early; empty for a complete one. */
export function previewPartialNote(preview: DryRunResult): string {
  if (preview.total_exact !== false) return "";
  return "The preview stopped early to stay quick, so this is only part of the list. The real daily check is not limited this way.";
}
