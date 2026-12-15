import { rupeesLabel } from "@/lib/display/format";
import type { AttendancePolicyVersion } from "@/lib/attendance-policy/types";

/** 1 → "1st", 2 → "2nd", 11 → "11th", 23 → "23rd". */
export function ordinal(value: number): string {
  const tens = value % 100;
  if (tens >= 11 && tens <= 13) return `${value}th`;
  const suffix = ({ 1: "st", 2: "nd", 3: "rd" } as Record<number, string>)[value % 10] ?? "th";
  return `${value}${suffix}`;
}

/** Which late days a count of `n` penalises, in words, for the form's hint. */
export function latePenaltyModeExample(mode: string, n: number): string {
  return mode === "AFTER_N"
    ? `With ${n}, the first ${n} late days in a month are allowed and the ${ordinal(n + 1)} late day and every one after it are penalised.`
    : `With ${n}, the ${ordinal(n)}, ${ordinal(2 * n)} and ${ordinal(3 * n)} late days in a month are penalised.`;
}

/** The version's late-day penalty in one line, e.g. "After 3 late days a month, every late day:
 * ₹200 deducted". */
export function describeLatePenalty(
  version: Pick<
    AttendancePolicyVersion,
    "lates_to_half_day_count" | "late_penalty_mode" | "late_penalty_type" | "late_penalty_amount_minor"
  >,
): string {
  const n = version.lates_to_half_day_count;
  if (n == null) return "Off";
  const which =
    version.late_penalty_mode === "AFTER_N"
      ? `After ${n} late ${n === 1 ? "day" : "days"} a month, every late day`
      : n === 1
        ? "Every late day"
        : `Every ${ordinal(n)} late day in a month`;
  const type = version.late_penalty_type ?? "HALF_DAY";
  const penalty =
    type === "ABSENT"
      ? "full day absent"
      : type === "FIXED_AMOUNT"
        ? `${rupeesLabel(version.late_penalty_amount_minor) ?? "an amount"} deducted from salary`
        : "half-day";
  return `${which}: ${penalty}`;
}
