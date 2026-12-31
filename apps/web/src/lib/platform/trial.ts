import type { CompanyListItem } from "./api";

/** A company still on trial after its end date. Nothing is restricted when that happens, so the
 * console has to point it out. */
export function trialEnded(
  company: Pick<CompanyListItem, "status" | "trial_ends_at">,
  now: number = Date.now(),
): boolean {
  return (
    company.status === "TRIAL" &&
    company.trial_ends_at !== null &&
    new Date(company.trial_ends_at).getTime() <= now
  );
}
