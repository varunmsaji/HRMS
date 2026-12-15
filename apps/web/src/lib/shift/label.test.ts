import { describe, expect, it } from "vitest";

import { shiftHoursLabel, shiftOptionLabel } from "@/lib/shift/label";

describe("shiftOptionLabel", () => {
  it("adds the hours of a fixed shift, including one that crosses midnight", () => {
    expect(
      shiftOptionLabel({
        name: "Evening",
        current_shift_type: "FIXED",
        current_start_time: "14:00",
        current_end_time: "22:00",
      }),
    ).toBe("Evening · 2:00 PM–10:00 PM");
    expect(
      shiftOptionLabel({
        name: "Night",
        code: "SHF-004",
        current_shift_type: "FIXED",
        current_start_time: "22:00:00",
        current_end_time: "06:00:00",
      }),
    ).toBe("Night (SHF-004) · 10:00 PM–6:00 AM");
  });

  it("describes a flexible shift by its start window", () => {
    expect(
      shiftHoursLabel({
        name: "Flex",
        current_shift_type: "FLEXIBLE",
        current_window_start: "08:00",
        current_window_end: "11:00",
      }),
    ).toBe("starts 8:00 AM–11:00 AM");
  });

  it("says plainly when a shift has no published schedule and so cannot be assigned", () => {
    expect(shiftOptionLabel({ name: "New", current_version_id: null })).toBe(
      "New · no published schedule",
    );
  });

  it("falls back to the name when the API gave no schedule information", () => {
    expect(shiftOptionLabel({ name: "General" })).toBe("General");
  });
});
