import { formatDateTime } from "@/lib/attendance/format";
import type { PunchChange } from "@/lib/attendance/types";

export const PUNCH_CHANGES_PATH = "/attendance/punch-changes";

/** Who the log names when the server could not resolve a person (their account was removed). */
const UNKNOWN_PERSON = "Unknown user";

const KIND_LABELS: Record<PunchChange["kind"], string> = {
  ADDED: "Punch added",
  REPLACED: "Punch corrected",
  DISMISSED: "Punch dismissed",
  UNVERIFIED: "Punch without face check",
};

export function changeKindLabel(kind: PunchChange["kind"]): string {
  return KIND_LABELS[kind];
}

function directionWord(direction: string): string {
  return direction === "IN" ? "in" : "out";
}

/** The one-line account of a change, e.g.
 * "Asha added a punch-out at Aug 10, 2026, 6:00 pm IST" or
 * "Meera corrected a punch-in from 10:30 am to 9:00 am". Times are in the company's zone. */
export function describePunchChange(change: PunchChange, timezone: string): string {
  const who = change.changed_by_name ?? UNKNOWN_PERSON;
  const dir = directionWord(change.direction);
  const at = formatDateTime(change.punch_time, timezone);
  switch (change.kind) {
    case "REPLACED": {
      const from = change.replaced_punch_time ? formatDateTime(change.replaced_punch_time, timezone) : "an earlier time";
      return `${who} corrected a punch-${dir} from ${from} to ${at}`;
    }
    case "DISMISSED":
      return `${who} dismissed the punch-${dir} at ${at}`;
    case "UNVERIFIED":
      return `${who} punched ${dir} without a face check at ${at}`;
    default:
      return `${who} added a punch-${dir} at ${at}`;
  }
}

/** "Raised by X, approved by Y" for a regularization-sourced change; null for a direct entry. */
export function describeRegularizationHandoff(change: PunchChange): string | null {
  if (change.source !== "REGULARIZATION") return null;
  const approver = change.changed_by_name ?? UNKNOWN_PERSON;
  return change.requested_by_name ? `Requested by ${change.requested_by_name}, approved by ${approver}` : `Approved by ${approver}`;
}
