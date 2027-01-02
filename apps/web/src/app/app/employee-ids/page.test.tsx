import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn() }));
const auth = vi.hoisted(() => ({ canManage: true }));
vi.mock("@/lib/api/client", () => ({ apiClient: api }));
vi.mock("@/components/common/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));
vi.mock("@/lib/auth/use-permissions", () => ({ usePermissions: () => ({ can: () => auth.canManage }) }));

import EmployeeIdsPage from "@/app/app/employee-ids/page";

const current = { prefix: "EMP-", next_number: "0046", next_codes: ["EMP-0046", "EMP-0047", "EMP-0048"] };
const next = { prefix: "SS-", next_number: "0101", next_codes: ["SS-0101", "SS-0102", "SS-0103"] };

describe("Employee IDs page", () => {
  beforeEach(() => {
    auth.canManage = true;
    api.put.mockReset().mockResolvedValue(next);
    api.get.mockReset().mockImplementation((path: string) => Promise.resolve(path.includes("/preview") ? next : current));
  });

  it("previews a new format, warns, then saves it", async () => {
    const user = userEvent.setup();
    render(<EmployeeIdsPage />);
    expect(await screen.findByText("EMP-0046, EMP-0047, EMP-0048")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();

    await user.clear(screen.getByLabelText("Prefix"));
    await user.type(screen.getByLabelText("Prefix"), "SS-");
    await user.clear(screen.getByLabelText(/Next number/));
    await user.type(screen.getByLabelText(/Next number/), "0101");
    expect(await screen.findByText("SS-0101, SS-0102, SS-0103")).toBeInTheDocument();
    expect(api.get).toHaveBeenLastCalledWith("/employees/id-sequence/preview?prefix=SS-&next_number=0101");

    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.getByRole("dialog")).toHaveTextContent("will get SS-0101 instead of EMP-0046");
    expect(api.put).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Change format" }));
    expect(api.put).toHaveBeenCalledWith("/employees/id-sequence", { prefix: "SS-", next_number: "0101" });
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("refuses a number that isn't digits", async () => {
    const user = userEvent.setup();
    render(<EmployeeIdsPage />);
    await user.type(await screen.findByLabelText(/Next number/), "x");
    expect(screen.getByText("Use digits only.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
  });

  it("is read-only without permission to manage the company", async () => {
    auth.canManage = false;
    render(<EmployeeIdsPage />);
    expect(await screen.findByLabelText("Prefix")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Save" })).not.toBeInTheDocument();
  });
});
