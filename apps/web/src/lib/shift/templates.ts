import {
  EMPTY_BREAK_FORM_VALUE,
  EMPTY_SHIFT_VERSION_FORM_VALUES as BASE,
  type ShiftBreakFormValue,
  type ShiftVersionFormValues,
} from "@/lib/shift/validate-shift-version";
import { DEFAULT_TIMEZONE } from "@/lib/timezones";

export interface ShiftTemplate {
  key: string;
  label: string;
  description: string;
  defaultName: string;
  /** Everything except the start date, which is chosen in the form. */
  values: Omit<ShiftVersionFormValues, "effectiveFrom">;
}

const FIXED = {
  ...BASE,
  shiftType: "FIXED" as const,
  timezone: DEFAULT_TIMEZONE,
};

const brk = (
  name: string,
  startTime: string,
  endTime: string,
  isPaid: boolean,
): ShiftBreakFormValue => ({
  ...EMPTY_BREAK_FORM_VALUE,
  name,
  startTime,
  endTime,
  isPaid,
});

/** Common starting points; change the times to match the workplace. */
export const SHIFT_TEMPLATES: ShiftTemplate[] = [
  {
    key: "general",
    label: "General (9 to 6)",
    description: "9:00 AM to 6:00 PM with a 1-hour lunch.",
    defaultName: "General shift",
    values: {
      ...FIXED,
      startTime: "09:00",
      endTime: "18:00",
      breaks: [brk("Lunch", "13:00", "14:00", false)],
    },
  },
  {
    key: "blank",
    label: "Start from scratch",
    description: "Set the schedule yourself.",
    defaultName: "",
    values: { ...FIXED },
  },
];
