import type { AuditEntry } from "./api";

const ROLES: Record<string, string> = { ADMIN: "Admin", SUPER_ADMIN: "Super admin" };

function change(label: string, before: string, after: string): string[] {
  return before === after ? [] : [`${label}: ${before} → ${after}`];
}

function day(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

/** "onboarding_invite" → "Onboarding invite" */
function words(code: string): string {
  const text = code.replaceAll("_", " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** What an audit entry changed, one plain sentence each. Empty when there is nothing to show. */
export function auditChanges(entry: AuditEntry): string[] {
  const lines: string[] = [];
  if (entry.before_status && entry.after_status) {
    lines.push(`${entry.before_status} → ${entry.after_status}`);
  }
  const d = entry.details;
  if (!d) return lines;

  if (d.plan) lines.push(...change("Plan", d.plan.before ?? "none", d.plan.after ?? "none"));
  if (d.seat_limit) {
    const seats = (n: number | null) => (n === null ? "plan default" : String(n));
    lines.push(...change("Seat limit", seats(d.seat_limit.before), seats(d.seat_limit.after)));
  }
  if (d.trial_ends_at) {
    const { before, after } = d.trial_ends_at;
    lines.push(before ? `Trial end: ${day(before)} → ${day(after)}` : `Trial now ends ${day(after)}`);
  }
  if (d.admin_username) {
    lines.push(
      d.admin_role
        ? `Added ${d.admin_username} as ${ROLES[d.admin_role] ?? words(d.admin_role)}`
        : `Admin: ${d.admin_username}`,
    );
  }
  if (d.email_kind) lines.push(`Email: ${words(d.email_kind)}`);
  return lines;
}
