import { formatTime12 } from "@/lib/shift/time12";

/** What a shift looks like in a pick-list: its name and, when a schedule is published, its hours.
 * "Evening · 2:00 PM–10:00 PM", "Flexible · starts 8:00 AM–11:00 AM", or "Draft only · no published schedule"
 * for a shift that cannot be assigned yet. A shift's name alone does not say who works when. */
export interface ShiftLabelFields {
  name: string;
  code?: string | null;
  current_version_id?: string | null;
  current_shift_type?: string | null;
  current_start_time?: string | null;
  current_end_time?: string | null;
  current_window_start?: string | null;
  current_window_end?: string | null;
}

const hhmm = (value: string): string => formatTime12(value);

export function shiftHoursLabel(shift: ShiftLabelFields): string | null {
  if (
    shift.current_shift_type === "FIXED" &&
    shift.current_start_time &&
    shift.current_end_time
  ) {
    return `${hhmm(shift.current_start_time)}–${hhmm(shift.current_end_time)}`;
  }
  if (
    shift.current_shift_type === "FLEXIBLE" &&
    shift.current_window_start &&
    shift.current_window_end
  ) {
    return `starts ${hhmm(shift.current_window_start)}–${hhmm(shift.current_window_end)}`;
  }
  return null;
}

export function shiftOptionLabel(shift: ShiftLabelFields): string {
  const name = shift.code ? `${shift.name} (${shift.code})` : shift.name;
  const hours = shiftHoursLabel(shift);
  if (hours) return `${name} · ${hours}`;
  // Only claim "no published schedule" when the API told us about versions at all.
  if (shift.current_version_id === null)
    return `${name} · no published schedule`;
  return name;
}
