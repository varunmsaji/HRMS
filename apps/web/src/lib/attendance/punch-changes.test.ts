import { describe, expect, it } from "vitest";

import { changeKindLabel, describePunchChange, describeRegularizationHandoff } from "@/lib/attendance/punch-changes";
import type { PunchChange } from "@/lib/attendance/types";

function change(overrides: Partial<PunchChange> = {}): PunchChange {
  return {
    id: "c-1",
    kind: "ADDED",
    employee_id: "emp-1",
    employee_name: "Ravi Kumar",
    punch_id: "p-1",
    direction: "OUT",
    punch_time: "2026-08-10T18:00:00Z",
    source: "ADMIN",
    reason: "Forgot to punch out",
    replaced_punch_time: null,
    replaced_direction: null,
    regularization_request_id: null,
    requested_by_name: null,
    changed_by_user_id: "u-1",
    changed_by_name: "Asha Rao",
    changed_at: "2026-08-11T05:00:00Z",
    ...overrides,
  };
}

describe("describePunchChange", () => {
  it("names who added which punch, at the punch's own time in the company zone", () => {
    expect(describePunchChange(change(), "UTC")).toMatch(/^Asha Rao added a punch-out at .*Aug.*2026.*6:00 pm UTC$/);
  });

  it("names a check-in taken without a face check", () => {
    const unverified = change({ kind: "UNVERIFIED", source: "WEB", direction: "IN" });
    expect(changeKindLabel("UNVERIFIED")).toBe("Punch without face check");
    expect(describePunchChange(unverified, "UTC")).toMatch(/^Asha Rao punched in without a face check at /);
  });

  it("shows the wrong time a correction replaced", () => {
    const text = describePunchChange(
      change({ kind: "REPLACED", direction: "IN", punch_time: "2026-08-10T09:00:00Z", replaced_punch_time: "2026-08-10T10:30:00Z" }),
      "UTC",
    );
    expect(text).toContain("corrected a punch-in from");
    expect(text).toContain("10:30 am");
    expect(text).toMatch(/ to .*Aug.*9:00 am UTC$/);
  });

  it("describes a dismissal", () => {
    expect(describePunchChange(change({ kind: "DISMISSED" }), "UTC")).toContain("dismissed the punch-out at");
  });

  it("never leaves a change unattributed", () => {
    expect(describePunchChange(change({ changed_by_name: null }), "UTC")).toMatch(/^Unknown user added/);
  });
});

describe("describeRegularizationHandoff", () => {
  it("says who asked and who approved", () => {
    expect(
      describeRegularizationHandoff(change({ source: "REGULARIZATION", requested_by_name: "Ravi Kumar", changed_by_name: "Meera" })),
    ).toBe("Requested by Ravi Kumar, approved by Meera");
  });

  it("is absent for a direct HR entry", () => {
    expect(describeRegularizationHandoff(change())).toBeNull();
  });
});

describe("changeKindLabel", () => {
  it("labels each kind", () => {
    expect(changeKindLabel("ADDED")).toBe("Punch added");
    expect(changeKindLabel("REPLACED")).toBe("Punch corrected");
    expect(changeKindLabel("DISMISSED")).toBe("Punch dismissed");
  });
});
