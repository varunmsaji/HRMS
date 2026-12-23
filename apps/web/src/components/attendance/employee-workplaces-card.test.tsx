import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/api/client", () => ({
  apiClient: { get: vi.fn(), getList: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}));
const toast = vi.hoisted(() => vi.fn());
vi.mock("@/components/common/toast", () => ({ useToast: () => ({ toast }) }));

import { EmployeeWorkplacesCard } from "@/components/attendance/employee-workplaces-card";
import { apiClient } from "@/lib/api/client";

const site = (over: object) => ({
  city: null,
  address_line1: null,
  is_assigned_branch: false,
  authorization_id: null,
  effective_from: null,
  effective_to: null,
  status: "ACTIVE",
  usable: true,
  ...over,
});
const place = (id: string, name: string) => ({
  branch_id: id,
  name,
  is_active: true,
  configured: true,
});

function route(mode = "REQUIRED") {
  vi.mocked(apiClient.get).mockResolvedValue({
    mode,
    workplaces: [
      site({ branch_id: "hq", name: "HQ", is_assigned_branch: true }),
      site({ branch_id: "b", name: "Site B", authorization_id: "w-b", effective_to: "2026-12-31" }),
      site({ branch_id: "c", name: "Site C", authorization_id: "w-c", status: "EXPIRED" }),
    ],
  });
  vi.mocked(apiClient.getList).mockResolvedValue({
    data: [place("hq", "HQ"), place("b", "Site B"), place("c", "Site C"), place("d", "Site D")],
  } as never);
}

afterEach(() => vi.clearAllMocks());

describe("EmployeeWorkplacesCard", () => {
  it("lists the own branch, which cannot be removed here, and the extra workplaces", async () => {
    route();
    render(<EmployeeWorkplacesCard employeeId="e-1" employeeLabel="Asha" />);
    expect(await screen.findByText("Own branch")).toBeInTheDocument();
    expect(screen.getByText("Until 31/12/2026")).toBeInTheDocument();
    expect(screen.getByText("Ended")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Remove HQ" })).not.toBeInTheDocument();
    expect(screen.getByText(/can only punch in or out at the workplaces below/)).toBeInTheDocument();
  });

  it("says when location is not checked at all", async () => {
    route("DISABLED");
    render(<EmployeeWorkplacesCard employeeId="e-1" employeeLabel="Asha" />);
    expect(await screen.findByText(/can punch from anywhere/)).toBeInTheDocument();
  });

  it("adds several workplaces at once, offering only those not already held", async () => {
    route();
    vi.mocked(apiClient.post).mockResolvedValue({ created: 1, renewed: 1, unchanged: 0 });
    const user = userEvent.setup();
    render(<EmployeeWorkplacesCard employeeId="e-1" employeeLabel="Asha" />);
    await user.click(await screen.findByRole("button", { name: "Add workplaces" }));
    expect(screen.queryByRole("checkbox", { name: "Site B" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: "Site C" }));
    await user.click(screen.getByRole("checkbox", { name: "Site D" }));
    await user.click(screen.getByRole("button", { name: "Assign workplaces" }));
    await waitFor(() =>
      expect(apiClient.post).toHaveBeenCalledWith("/attendance/workplace-authorizations/bulk", {
        employee_ids: ["e-1"],
        branch_ids: ["c", "d"],
        effective_from: null,
        effective_to: null,
      }),
    );
    await waitFor(() =>
      expect(toast).toHaveBeenCalledWith(
        expect.objectContaining({ title: "Workplaces: 1 added, 1 renewed." }),
      ),
    );
  });

  it("asks before removing a workplace", async () => {
    route();
    vi.mocked(apiClient.delete).mockResolvedValue(undefined as never);
    const user = userEvent.setup();
    render(<EmployeeWorkplacesCard employeeId="e-1" employeeLabel="Asha" />);
    await user.click(await screen.findByRole("button", { name: "Remove Site B" }));
    expect(apiClient.delete).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Remove workplace" }));
    await waitFor(() =>
      expect(apiClient.delete).toHaveBeenCalledWith("/attendance/workplace-authorizations/w-b"),
    );
  });
});
