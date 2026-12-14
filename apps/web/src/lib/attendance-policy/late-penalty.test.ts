import { describe, expect, it } from "vitest";

import {
  describeLatePenalty,
  latePenaltyModeExample,
  ordinal,
} from "@/lib/attendance-policy/late-penalty";

describe("late-day penalty wording", () => {
  it("writes ordinals", () => {
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22, 23].map(ordinal)).toEqual([
      "1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "23rd",
    ]);
  });

  it("explains which late days each mode penalises", () => {
    expect(latePenaltyModeExample("EVERY_NTH", 3)).toContain("the 3rd, 6th and 9th late days");
    expect(latePenaltyModeExample("AFTER_N", 3)).toContain(
      "the 4th late day and every one after it",
    );
  });

  it("summarises the rule", () => {
    const off = { lates_to_half_day_count: null };
    expect(describeLatePenalty(off)).toBe("Off");
    expect(describeLatePenalty({ lates_to_half_day_count: 3 })).toBe(
      "Every 3rd late day in a month: half-day",
    );
    expect(
      describeLatePenalty({
        lates_to_half_day_count: 3,
        late_penalty_mode: "AFTER_N",
        late_penalty_type: "FIXED_AMOUNT",
        late_penalty_amount_minor: 20000,
      }),
    ).toBe("After 3 late days a month, every late day: ₹200 deducted from salary");
    expect(
      describeLatePenalty({
        lates_to_half_day_count: 1,
        late_penalty_mode: "AFTER_N",
        late_penalty_type: "ABSENT",
      }),
    ).toBe("After 1 late day a month, every late day: full day absent");
  });
});
