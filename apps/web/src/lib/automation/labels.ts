import type { LastRun, RunStatus } from "@/lib/automation/types";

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
  too_many_subjects: "Matched too many people, so nothing was sent.",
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
