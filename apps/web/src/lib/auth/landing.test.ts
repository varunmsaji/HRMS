import { describe, expect, it } from "vitest";

import { landingPathFor } from "@/lib/auth/landing";
import type { UserProfile } from "@/lib/auth/types";

const user = (permissions: string[], employee_id: string | null): UserProfile => ({
  id: "u1",
  email: "a@example.com",
  company_id: "c1",
  employee_id,
  permissions,
  company_timezone: "Asia/Kolkata",
});

describe("landingPathFor", () => {
  it("sends the Company Admin and HR to the company dashboard, with or without an employee record", () => {
    for (const code of ["DASHBOARD.COMPANY.VIEW", "EMPLOYEE.CREATE"]) {
      expect(landingPathFor(user([code], null))).toBe("/app/dashboard");
      expect(landingPathFor(user([code], "e1"))).toBe("/app/dashboard");
    }
  });

  it("sends an employee or a branch manager to their own profile", () => {
    expect(landingPathFor(user(["EMPLOYEE.VIEW_ALL"], "e1"))).toBe("/app/me");
    expect(landingPathFor(user([], "e1"))).toBe("/app/me");
  });
});
