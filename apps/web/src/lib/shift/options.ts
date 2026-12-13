/** Which shifts a pick-list offers, and which of those can be chosen. Every form that picks a shift
 * (employee assignment, roster entry, regularization) uses these, so they agree with each other, with
 * the mobile app, and with what the server accepts. */
export interface ShiftChoiceFields {
  id: string;
  is_active?: boolean;
  current_version_id?: string | null;
}

/** Active shifts, in their original order. `keepId` (the value the form already holds) stays in the
 * list even if that shift has since been deactivated, so editing an old row still shows what it
 * holds instead of silently switching the select to its first option. */
export function pickableShifts<T extends ShiftChoiceFields>(shifts: T[], keepId?: string | null): T[] {
  return shifts.filter((shift) => shift.is_active !== false || (keepId != null && shift.id === keepId));
}

/** A shift that has never had a schedule published cannot be scheduled on any date, so the server
 * refuses it. It is listed (so HR can see why it is missing) but cannot be picked. A response
 * without the field is treated as schedulable, leaving the decision to the server. */
export function isShiftSchedulable(shift: ShiftChoiceFields): boolean {
  return shift.current_version_id !== null;
}
