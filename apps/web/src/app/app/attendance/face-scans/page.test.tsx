import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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

import FaceScansPage from "@/app/app/attendance/face-scans/page";
import { apiClient } from "@/lib/api/client";

const mockedGetList = vi.mocked(apiClient.getList);

beforeEach(() => {
  mockedGetList.mockReset();
  mockedGetList.mockResolvedValue({ data: [], pagination: null, meta: {} } as never);
});
afterEach(cleanup);

describe("FaceScansPage", () => {
  it("asks for nothing without the face enrollment permission", () => {
    auth.permissions = ["ATTENDANCE.VIEW", "ATTENDANCE.VIEW_ALL"];
    render(<FaceScansPage />);
    expect(screen.getByText("You do not have permission to see face scans.")).toBeInTheDocument();
    expect(mockedGetList).not.toHaveBeenCalled();
  });

  it("lists failed scans of the last 7 days, and all scans when asked", async () => {
    auth.permissions = ["ATTENDANCE.FACE_ENROLLMENT_MANAGE"];
    render(<FaceScansPage />);
    expect(await screen.findByText("No failed face scans.")).toBeInTheDocument();
    expect(mockedGetList.mock.calls[0][1]).toMatchObject({ outcome: "FAILED", employee_id: undefined });
    expect(mockedGetList.mock.calls[0][1]?.date_from).toMatch(/^\d{4}-\d{2}-\d{2}$/);

    await userEvent.selectOptions(screen.getByLabelText("Show"), "ALL");
    await waitFor(() => expect(mockedGetList.mock.calls.at(-1)?.[1]).toMatchObject({ outcome: "ALL" }));
  });
});
