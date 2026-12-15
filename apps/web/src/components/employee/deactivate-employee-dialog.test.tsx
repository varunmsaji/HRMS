import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/auth/auth-context", () => ({
  useAuth: () => ({ user: { company_timezone: "Asia/Kolkata" } }),
}));
vi.mock("@/lib/attendance/format", () => ({
  businessToday: () => "2026-12-15",
}));

import { DeactivateEmployeeDialog } from "@/components/employee/deactivate-employee-dialog";

// Radix Popper measures its content with ResizeObserver, which jsdom lacks.
const RealResizeObserver = globalThis.ResizeObserver;
beforeAll(() => {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});
afterAll(() => {
  globalThis.ResizeObserver = RealResizeObserver;
});

function setup(props: { scheduledDate?: string | null; busy?: boolean } = {}) {
  const onConfirm = vi.fn();
  const onOpenChange = vi.fn();
  render(
    <DeactivateEmployeeDialog
      open
      onOpenChange={onOpenChange}
      onConfirm={onConfirm}
      {...props}
    />,
  );
  return { onConfirm, onOpenChange };
}

describe("DeactivateEmployeeDialog", () => {
  it("defaults to today and deactivates now", async () => {
    const { onConfirm } = setup();
    expect(screen.getByText(/deactivated now and loses access/i)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Deactivate now" }));
    expect(onConfirm).toHaveBeenCalledWith(null);
  });

  it("schedules when a later date is chosen", async () => {
    const { onConfirm } = setup();
    const input = screen.getByRole("textbox");
    await userEvent.clear(input);
    await userEvent.type(input, "2026-12-31");
    expect(screen.getByText(/nothing changes until then/i)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Schedule deactivation" }));
    expect(onConfirm).toHaveBeenCalledWith("2026-12-31");
  });

  it("starts from an existing scheduled date", async () => {
    const { onConfirm } = setup({ scheduledDate: "2026-12-28" });
    await userEvent.click(screen.getByRole("button", { name: "Schedule deactivation" }));
    expect(onConfirm).toHaveBeenCalledWith("2026-12-28");
  });

  it("disables both actions while saving", () => {
    setup({ busy: true });
    expect(screen.getByRole("button", { name: "Saving…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cancel" })).toBeDisabled();
  });
});
