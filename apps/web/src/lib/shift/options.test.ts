import { describe, expect, it } from "vitest";

import { isShiftSchedulable, pickableShifts } from "@/lib/shift/options";

const day = { id: "day", is_active: true, current_version_id: "v1" };
const old = { id: "old", is_active: false, current_version_id: "v2" };
const draft = { id: "draft", is_active: true, current_version_id: null };

describe("pickableShifts", () => {
  it("leaves out inactive shifts and keeps the order", () => {
    expect(pickableShifts([day, old, draft]).map((s) => s.id)).toEqual(["day", "draft"]);
  });

  it("keeps an inactive shift the form already holds", () => {
    expect(pickableShifts([day, old, draft], "old").map((s) => s.id)).toEqual(["day", "old", "draft"]);
  });

  it("does not keep anything for an empty selection", () => {
    expect(pickableShifts([old], "")).toEqual([]);
    expect(pickableShifts([old], null)).toEqual([]);
  });

  it("treats a shift without is_active as active", () => {
    expect(pickableShifts([{ id: "x" }])).toHaveLength(1);
  });
});

describe("isShiftSchedulable", () => {
  it("is false only for a shift that has never been published", () => {
    expect(isShiftSchedulable(day)).toBe(true);
    expect(isShiftSchedulable(draft)).toBe(false);
    expect(isShiftSchedulable({ id: "unknown" })).toBe(true);
  });
});
