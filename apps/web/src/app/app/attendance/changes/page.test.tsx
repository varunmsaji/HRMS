import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const auth = vi.hoisted(() => ({ permissions: [] as string[] }));
vi.mock("@/lib/auth/auth-context", () => ({
  useAuth: () => ({
    session: { companyId: "company-1", accessToken: "token" },
    user: { permissions: auth.permissions, company_timezone: "UTC" },
  }),
}));
vi.mock("@/lib/employee/use-employee-directory", () => ({
  employeeOptionName: (e: { first_name: string }) => e.first_name,
  useEmployeeDirectory: () => ({
    employees: [],
    total: 0,
    hasMore: false,
    loading: false,
    loadingMore: false,
    error: null,
    loadMore: vi.fn(),
  }),
}));
vi.mock("@/lib/api/client", () => ({ apiClient: { getList: vi.fn() } }));

import AttendanceChangeLogPage from "@/app/app/attendance/changes/page";
import { apiClient } from "@/lib/api/client";

const mockedGetList = vi.mocked(apiClient.getList);

beforeEach(() => {
  mockedGetList.mockReset();
  mockedGetList.mockResolvedValue({ data: [], pagination: null, meta: {} } as never);
});
afterEach(cleanup);

describe("AttendanceChangeLogPage", () => {
  it("asks for the whole scope's changes, with the punch-date range, and no employee picker for a plain employee", async () => {
    auth.permissions = ["ATTENDANCE.VIEW"];
    render(<AttendanceChangeLogPage />);

    expect(await screen.findByText("No manual changes.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Attendance change log" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Employee")).not.toBeInTheDocument();
    const query = mockedGetList.mock.calls[0][1];
    expect(query).toMatchObject({ page: 1 });
    expect(query?.employee_id).toBeUndefined();
    expect(query?.date_from).toMatch(/^\d{4}-\d{2}-01$/);
  });

  it("lets HR narrow to one employee", async () => {
    auth.permissions = ["ATTENDANCE.VIEW", "ATTENDANCE.VIEW_ALL"];
    render(<AttendanceChangeLogPage />);
    expect(await screen.findByLabelText("Employee")).toBeInTheDocument();
  });
});
