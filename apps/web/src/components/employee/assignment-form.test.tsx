import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

// The manager pickers are not under test here.
vi.mock("@/components/employee/employee-select", () => ({ EmployeeSelect: () => null }));

import { AssignmentForm } from "@/components/employee/assignment-form";
import { emptyAssignmentFormValues } from "@/lib/employee/validate-assignment";
import type { Shift } from "@/lib/shift/types";

function shift(extra: Partial<Shift>): Shift {
  return { id: "s", name: "Shift", code: null, current_version_id: "v", ...extra } as Shift;
}

describe("AssignmentForm shift list (RW-06)", () => {
  it("shows each shift with its hours, and says when one has no published schedule", () => {
    render(
      <AssignmentForm
        values={emptyAssignmentFormValues()}
        errors={{}}
        onChange={vi.fn()}
        branches={[]}
        departments={[]}
        designations={[]}
        grades={[]}
        shifts={[
          shift({ id: "1", name: "Morning", current_shift_type: "FIXED", current_start_time: "06:00", current_end_time: "14:00" }),
          shift({ id: "2", name: "Night", current_shift_type: "FIXED", current_start_time: "22:00", current_end_time: "06:00" }),
          shift({ id: "3", name: "Not ready", current_version_id: null }),
        ]}
        directory={{ employees: [] } as never}
        currentEmployeeId="e1"
        allowedChangeTypes={["SHIFT_CHANGE"]}
      />,
    );
    expect(screen.getByRole("option", { name: "Morning · 6:00 AM–2:00 PM" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Night · 10:00 PM–6:00 AM" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Not ready · no published schedule" })).toBeInTheDocument();
  });
});
