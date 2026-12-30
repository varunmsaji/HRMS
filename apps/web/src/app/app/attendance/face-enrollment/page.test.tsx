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
vi.mock("@/components/common/toast", () => ({ useToast: () => ({ toast: vi.fn() }) }));
vi.mock("@/lib/api/client", () => ({ apiClient: { getList: vi.fn(), post: vi.fn() } }));

import FaceEnrollmentPage from "@/app/app/attendance/face-enrollment/page";
import { apiClient } from "@/lib/api/client";

const getList = vi.mocked(apiClient.getList);

beforeEach(() => {
  getList.mockReset();
  getList.mockResolvedValue({ data: [], pagination: null, meta: {} } as never);
});
afterEach(cleanup);

describe("FaceEnrollmentPage", () => {
  it("asks for nothing without the face enrollment permission", () => {
    auth.permissions = ["ATTENDANCE.VIEW_ALL"];
    render(<FaceEnrollmentPage />);
    expect(screen.getByText("You do not have permission to manage face enrollment.")).toBeInTheDocument();
    expect(getList).not.toHaveBeenCalled();
  });

  it("starts with whose photos wait for approval, and can show the other lists", async () => {
    auth.permissions = ["ATTENDANCE.FACE_ENROLLMENT_MANAGE"];
    render(<FaceEnrollmentPage />);
    expect(await screen.findByText("No photos are waiting for approval.")).toBeInTheDocument();
    expect(getList.mock.calls[0]?.[1]).toMatchObject({ view: "PENDING_APPROVAL" });
    await userEvent.selectOptions(screen.getByLabelText("Show"), "NEEDS_OPENING");
    expect(await screen.findByText("Nobody is waiting for HR.")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Show"), "OPEN");
    await waitFor(() => expect(getList.mock.calls.at(-1)?.[1]).toMatchObject({ view: "OPEN" }));
    expect(await screen.findByText("Nobody has an open enrollment.")).toBeInTheDocument();
  });
});
