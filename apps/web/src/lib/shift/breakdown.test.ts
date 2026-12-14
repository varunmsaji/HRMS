import { describe, expect, it } from "vitest";

import { computeShiftBreakdown } from "@/lib/shift/breakdown";
import {
  EMPTY_BREAK_FORM_VALUE,
  EMPTY_SHIFT_VERSION_FORM_VALUES,
} from "@/lib/shift/validate-shift-version";

const base = {
  ...EMPTY_SHIFT_VERSION_FORM_VALUES,
  shiftType: "FIXED" as const,
};

describe("computeShiftBreakdown", () => {
  it("splits a 12-hour shift that crosses midnight", () => {
    const result = computeShiftBreakdown({
      ...base,
      startTime: "20:00",
      endTime: "08:00",
      breaks: [
        {
          ...EMPTY_BREAK_FORM_VALUE,
          name: "Dinner",
          startTime: "23:30",
          endTime: "00:30",
          isPaid: false,
        },
        {
          ...EMPTY_BREAK_FORM_VALUE,
          name: "Tea",
          startTime: "03:00",
          endTime: "03:15",
          isPaid: true,
        },
      ],
    });
    expect(result?.totalMinutes).toBe(720);
    expect(result?.unpaidBreakMinutes).toBe(60);
    expect(result?.paidBreakMinutes).toBe(15);
    expect(result?.workMinutes).toBe(645);
  });

  it("returns null for non-fixed or incomplete times", () => {
    expect(
      computeShiftBreakdown({ ...base, startTime: "09:00", endTime: "" }),
    ).toBeNull();
    expect(
      computeShiftBreakdown({ ...base, shiftType: "FLEXIBLE" }),
    ).toBeNull();
  });
});

describe("computeShiftBreakdown warnings", () => {
  it("flags breaks outside the shift and overlapping breaks", () => {
    const result = computeShiftBreakdown({
      ...base,
      startTime: "09:00",
      endTime: "18:00",
      breaks: [
        { ...EMPTY_BREAK_FORM_VALUE, name: "Late", startTime: "21:00", endTime: "21:30" },
        { ...EMPTY_BREAK_FORM_VALUE, name: "A", startTime: "13:00", endTime: "14:00" },
        { ...EMPTY_BREAK_FORM_VALUE, name: "B", startTime: "13:30", endTime: "14:30" },
      ],
    });
    expect(result?.warnings.some((w) => w.includes("Late"))).toBe(true);
    expect(result?.warnings.some((w) => w.includes("overlap"))).toBe(true);
  });

  it("has no warnings for a clean shift", () => {
    const result = computeShiftBreakdown({
      ...base,
      startTime: "09:00",
      endTime: "18:00",
      breaks: [{ ...EMPTY_BREAK_FORM_VALUE, name: "Lunch", startTime: "13:00", endTime: "14:00" }],
    });
    expect(result?.warnings).toEqual([]);
  });
});
