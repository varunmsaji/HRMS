import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

const permissions = vi.hoisted(() => ({ codes: [] as string[] }));

vi.mock("@/lib/auth/use-permissions", () => ({
  usePermissions: () => ({ can: (code: string) => permissions.codes.includes(code) }),
}));

vi.mock("@/lib/api/client", () => ({
  apiClient: { getList: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}));

import AttendanceGeofencesPage from "@/app/app/attendance-geofences/page";
import { apiClient } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";

const mockedGetList = vi.mocked(apiClient.getList);
const mockedPost = vi.mocked(apiClient.post);
const mockedPatch = vi.mocked(apiClient.patch);

const hq = {
  branch_id: "b-1",
  name: "Kochi Office",
  code: null,
  is_active: true,
  latitude: 9.9312,
  longitude: 76.2673,
  radius_m: 100,
  configured: true,
  assigned_employee_count: 12,
  authorized_employee_count: 1,
};
const bare = { ...hq, branch_id: "b-2", name: "Unconfigured", assigned_employee_count: 0, authorized_employee_count: 0, latitude: null, longitude: null, radius_m: null, configured: false };

function envelope<T>(data: T[]) {
  return { data, pagination: null, meta: { request_id: "r" } } as never;
}

const ended = {
  id: "w-1",
  employee_id: "e-1",
  branch_id: "b-1",
  effective_from: "2026-01-05",
  effective_to: "2026-01-09",
  status: "EXPIRED",
  created_by_user_id: null,
  created_at: "2026-01-01T00:00:00Z",
};
const stranded = { employee_id: "e-9", employee_code: "E009", name: "Bala K", reason: "NO_WORKPLACE", mode: "REQUIRED" };

function route(attempts: unknown[] = [], { auths = [], missing = [] }: { auths?: unknown[]; missing?: unknown[] } = {}) {
  mockedGetList.mockImplementation(async (path: string) => {
    if (path === "/attendance/geofences") return envelope([hq, bare]);
    if (path === "/attendance/workplace-authorizations") return envelope(auths);
    if (path === "/attendance/employees-without-workplace") return envelope(missing);
    if (path === "/employees")
      return envelope([{ id: "e-1", first_name: "Asha", last_name: "N", employee_code: "E001" }]);
    if (path === "/attendance/geofence-attempts") return envelope(attempts);
    throw new Error(`unexpected ${path}`);
  });
}

afterEach(() => {
  vi.clearAllMocks();
  permissions.codes = [];
});

describe("AttendanceGeofencesPage", () => {
  it("lists workplaces with usage counts and flags an unconfigured branch", async () => {
    permissions.codes = ["ATTENDANCE.WORKPLACE_ASSIGN"];
    route();
    render(<AttendanceGeofencesPage />);

    expect(await screen.findByRole("cell", { name: "Kochi Office" })).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("Active")).toBeInTheDocument();
    expect(screen.getByText("Not configured")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: /9\.93120, 76\.26730/ });
    expect(link).toHaveAttribute("href", expect.stringContaining("openstreetmap.org"));
    expect(link).toHaveAttribute("rel", expect.stringContaining("noopener"));
    // Reviewing attempts needs a different permission.
    expect(screen.queryByText("Location attempts")).not.toBeInTheDocument();
  });

  it("offers the branch editor only to those who may edit branches", async () => {
    permissions.codes = ["ATTENDANCE.WORKPLACE_ASSIGN"];
    route();
    const { unmount } = render(<AttendanceGeofencesPage />);
    await screen.findByRole("button", { name: "Assign workplaces" });
    expect(screen.queryByRole("link", { name: /Edit coordinates/ })).not.toBeInTheDocument();
    unmount();

    permissions.codes = ["ATTENDANCE.WORKPLACE_ASSIGN", "ORG.BRANCH.MANAGE"];
    render(<AttendanceGeofencesPage />);
    expect((await screen.findAllByRole("link", { name: /Edit coordinates/ })).length).toBeGreaterThan(0);
  });

  it("links to branches from the empty state only for those who may edit branches", async () => {
    mockedGetList.mockResolvedValue(envelope([]));
    permissions.codes = ["ATTENDANCE.WORKPLACE_ASSIGN"];
    const { unmount } = render(<AttendanceGeofencesPage />);
    await screen.findByText("No branches yet");
    expect(screen.queryByRole("link", { name: "Go to branches" })).not.toBeInTheDocument();
    unmount();

    permissions.codes = ["ATTENDANCE.WORKPLACE_ASSIGN", "ORG.BRANCH.MANAGE"];
    render(<AttendanceGeofencesPage />);
    expect(await screen.findByRole("link", { name: "Go to branches" })).toBeInTheDocument();
  });

  it("does not open workplace assignment to attendance policy managers", async () => {
    permissions.codes = ["ATTENDANCE.POLICY_MANAGE"];
    route();
    render(<AttendanceGeofencesPage />);
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "Assign workplaces" })).not.toBeInTheDocument(),
    );
    expect(mockedGetList).not.toHaveBeenCalled();
  });

  it("only offers usable workplaces for authorisation and validates the form", async () => {
    permissions.codes = ["ATTENDANCE.WORKPLACE_ASSIGN"];
    route();
    const user = userEvent.setup();
    render(<AttendanceGeofencesPage />);
    await screen.findByRole("cell", { name: "Kochi Office" });

    expect(screen.getByRole("checkbox", { name: "Kochi Office" })).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: "Unconfigured" })).not.toBeInTheDocument();
    // Nobody is missing a workplace, so there is no warning.
    expect(screen.queryByText(/Employees with no workplace/)).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Assign workplaces" }));
    expect(await screen.findByText("Choose at least one employee.")).toBeInTheDocument();
    await user.click(await screen.findByRole("checkbox", { name: "Asha N (E001)" }));
    await user.click(screen.getByRole("button", { name: "Assign workplaces" }));
    expect(await screen.findByText("Choose at least one workplace.")).toBeInTheDocument();
    expect(mockedPost).not.toHaveBeenCalled();
  });

  it("assigns people picked from the no-workplace list and shows server refusals", async () => {
    permissions.codes = ["ATTENDANCE.WORKPLACE_ASSIGN"];
    route([], { missing: [stranded] });
    mockedPost
      .mockRejectedValueOnce(
        new ApiError({ status: 404, code: "NOT_FOUND", message: "Workplace not found", details: [] } as never),
      )
      .mockResolvedValueOnce({ created: 1, renewed: 0, unchanged: 1 });
    const user = userEvent.setup();
    render(<AttendanceGeofencesPage />);
    expect(await screen.findByText("Employees with no workplace (1)")).toBeInTheDocument();
    expect(screen.getByText("Required: cannot punch")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Select these 1 below" }));
    await user.click(await screen.findByRole("checkbox", { name: "Asha N (E001)" }));
    await user.click(screen.getByRole("checkbox", { name: "Kochi Office" }));
    await user.click(screen.getByRole("button", { name: "Assign workplaces" }));
    expect(await screen.findByText(/Workplace not found/)).toBeInTheDocument();

    // The choices survive a refusal, so it can simply be tried again.
    await user.click(screen.getByRole("button", { name: "Assign workplaces" }));
    expect(
      await screen.findByText("Workplaces: 1 added, 1 already in place (dates not changed)."),
    ).toBeInTheDocument();
    expect(mockedPost).toHaveBeenLastCalledWith("/attendance/workplace-authorizations/bulk", {
      employee_ids: ["e-9", "e-1"],
      branch_ids: ["b-1"],
      effective_from: null,
      effective_to: null,
    });
  });

  it("shows an ended workplace and lets its dates be cleared", async () => {
    permissions.codes = ["ATTENDANCE.WORKPLACE_ASSIGN"];
    route([], { auths: [ended] });
    mockedPatch.mockResolvedValueOnce({});
    const user = userEvent.setup();
    render(<AttendanceGeofencesPage />);
    expect(await screen.findByText("Ended")).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "05/01/2026 to 09/01/2026" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Change dates" }));
    const lastDay = within(await screen.findByRole("dialog")).getByLabelText("Last day (optional)");
    await user.clear(lastDay);
    await user.tab();
    await user.click(screen.getByRole("button", { name: "Save dates" }));
    await waitFor(() =>
      expect(mockedPatch).toHaveBeenCalledWith("/attendance/workplace-authorizations/w-1", {
        effective_from: "2026-01-05",
        effective_to: null,
      }),
    );
    expect(await screen.findByText("Dates saved.")).toBeInTheDocument();
  });

  it("shows rejected attempts in plain language without implying they became attendance", async () => {
    permissions.codes = ["ATTENDANCE.VIEW_ALL"];
    route([
      {
        id: "a-1",
        employee_id: "e-1",
        punch_id: null,
        direction: "IN",
        source: "WEB",
        mode: "REQUIRED",
        outcome: "OUTSIDE_GEOFENCE",
        accepted: false,
        branch_id: "b-1",
        workplace_name: "Kochi Office",
        distance_m: "850.25",
        radius_m: "100.00",
        accuracy_m: "12.00",
        latitude: "9.9390",
        longitude: "76.2673",
        captured_at: null,
        client_error: null,
        created_at: "2026-10-28T09:00:00Z",
      },
    ]);
    render(<AttendanceGeofencesPage />);

    expect(await screen.findByText("Outside the workplace")).toBeInTheDocument();
    expect(screen.getByText("Rejected")).toBeInTheDocument();
    expect(screen.getByText("850 m / 100 m")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Nearest workplace" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Kochi Office" })).toBeInTheDocument();
    expect(screen.getByText(/never becomes attendance by itself/)).toBeInTheDocument();
    expect(mockedGetList).toHaveBeenCalledWith(
      "/attendance/geofence-attempts",
      expect.objectContaining({ accepted: "false" }),
    );
    // No configuration section without the policy-manage permission.
    expect(screen.queryByText("Extra workplaces for individual employees")).not.toBeInTheDocument();
  });

  it("tells a user with neither permission that there is no access", async () => {
    render(<AttendanceGeofencesPage />);
    expect(await screen.findByText("No access")).toBeInTheDocument();
    expect(mockedGetList).not.toHaveBeenCalled();
  });
});
