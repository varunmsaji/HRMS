import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const patch = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api/client", () => ({ apiClient: { patch } }));

import { ChangeEmployeeIdDialog } from "@/components/employee/change-employee-id-dialog";
import { ApiError } from "@/lib/api/errors";
import type { Employee } from "@/lib/employee/types";

const employee = { id: "e1", employee_code: "EMP-0001", first_name: "Asha", version: 3 } as Employee;

function setup() {
  const onSaved = vi.fn();
  render(<ChangeEmployeeIdDialog employee={employee} open onOpenChange={vi.fn()} onSaved={onSaved} />);
  return { onSaved, input: screen.getByRole("textbox"), save: screen.getByRole("button", { name: "Change ID" }) };
}

async function enter(input: HTMLElement, value: string) {
  await userEvent.clear(input);
  await userEvent.type(input, value);
}

describe("ChangeEmployeeIdDialog", () => {
  beforeEach(() => {
    patch.mockReset();
  });

  it("sends the trimmed ID with the record's version", async () => {
    const updated = { ...employee, employee_code: "SS-104", version: 4 };
    patch.mockResolvedValue(updated);
    const { onSaved, input, save } = setup();
    expect(save).toBeDisabled(); // nothing changed yet
    await enter(input, " SS-104 ");
    await userEvent.click(save);
    expect(patch).toHaveBeenCalledWith("/employees/e1", { employee_code: "SS-104" }, { ifMatch: "3" });
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith(updated));
  });

  it("rejects an ID the sign-in page would read as an email", async () => {
    const { input, save } = setup();
    await enter(input, "asha@1");
    await userEvent.click(save);
    expect(screen.getByText(/start with a letter or number/i)).toBeInTheDocument();
    expect(patch).not.toHaveBeenCalled();
  });

  it("says when the ID is already taken", async () => {
    patch.mockRejectedValue(new ApiError({ status: 409, code: "DUPLICATE_EMPLOYEE_CODE", message: "in use" }));
    const { onSaved, input, save } = setup();
    await enter(input, "EMP-0002");
    await userEvent.click(save);
    expect(await screen.findByText(/EMP-0002 is already used/)).toBeInTheDocument();
    expect(onSaved).not.toHaveBeenCalled();
  });
});
