import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const toast = vi.hoisted(() => vi.fn());
vi.mock("@/components/common/toast", () => ({ useToast: () => ({ toast }) }));
vi.mock("@/lib/api/client", () => ({ apiClient: { getList: vi.fn(), post: vi.fn() } }));

import { FaceEnrollmentRoster } from "@/components/attendance/face-enrollment-roster";
import { apiClient } from "@/lib/api/client";
import type { FaceRosterEntry } from "@/lib/attendance/types";

const getList = vi.mocked(apiClient.getList);
const post = vi.mocked(apiClient.post);

function entry(id: string, over: Partial<FaceRosterEntry> = {}): FaceRosterEntry {
  return {
    employee_id: id,
    employee_code: `E-${id}`,
    employee_name: `Person ${id}`,
    enrollment_state: "NOT_ENROLLED",
    has_login: true,
    window_expires_at: null,
    tries_used_up: false,
    ...over,
  };
}

function serve(items: FaceRosterEntry[], total = items.length) {
  getList.mockResolvedValue({ data: items, pagination: { total }, meta: {} } as never);
}

beforeEach(() => vi.clearAllMocks());
afterEach(cleanup);

describe("FaceEnrollmentRoster", () => {
  it("says why each person is waiting", async () => {
    serve([
      entry("1"),
      entry("2", { window_expires_at: "2026-12-20T06:30:00Z" }),
      entry("3", { window_expires_at: "2026-12-30T06:30:00Z", tries_used_up: true }),
      entry("4", { enrollment_state: "REJECTED" }),
      entry("5", { has_login: false }),
    ]);
    render(<FaceEnrollmentRoster view="NEEDS_OPENING" timezone="Asia/Kolkata" />);
    const rows = await screen.findAllByRole("listitem");
    ["Not opened", "Expired", "No tries left", "Rejected", "No login yet"].forEach((label, i) =>
      expect(within(rows[i]).getByText(label)).toBeInTheDocument(),
    );
    expect(getList).toHaveBeenCalledWith("/attendance/face-enrollment/roster", {
      view: "NEEDS_OPENING",
      page: 1,
      per_page: 50,
    });
  });

  it("opens for everyone ticked, never someone without a login, and names who was refused", async () => {
    serve([entry("1"), entry("2"), entry("3", { has_login: false })]);
    post.mockResolvedValue({
      opened: 1,
      results: [
        { employee_id: "1", opened: true, code: null, message: null, notification_status: "FAILED" },
        { employee_id: "2", opened: false, code: "X", message: "Already enrolled.", notification_status: null },
      ],
    });
    render(<FaceEnrollmentRoster view="NEEDS_OPENING" timezone="Asia/Kolkata" />);
    const button = await screen.findByRole("button", { name: "Open enrollment" });
    expect(button).toBeDisabled();
    expect(screen.getByLabelText("Select Person 3")).toBeDisabled();

    await userEvent.click(screen.getByLabelText("Select everyone on this page"));
    await userEvent.click(screen.getByRole("button", { name: "Open enrollment for 2" }));

    expect(post).toHaveBeenCalledWith("/attendance/face-enrollment/windows", { employee_ids: ["1", "2"] });
    expect(await screen.findByText("Person 2: Already enrolled.")).toBeInTheDocument();
    expect(toast).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "Face enrollment opened for 1 person",
        description: "1 of them could not be emailed. Please tell them yourself.",
        variant: "warning",
      }),
    );
    expect(getList).toHaveBeenCalledTimes(2);
  });

  it("keeps the selection when the request fails", async () => {
    serve([entry("1")]);
    post.mockRejectedValue(new Error("down"));
    render(<FaceEnrollmentRoster view="NEEDS_OPENING" timezone="Asia/Kolkata" />);
    await userEvent.click(await screen.findByLabelText("Select Person 1"));
    await userEvent.click(screen.getByRole("button", { name: "Open enrollment for 1" }));
    await waitFor(() => expect(toast).toHaveBeenCalledWith(expect.objectContaining({ variant: "danger" })));
    expect(screen.getByLabelText("Select Person 1")).toBeChecked();
  });

  it("links each person waiting for approval to their photos", async () => {
    serve([entry("1", { enrollment_state: "PENDING_APPROVAL", submitted_at: "2026-12-27T06:30:00Z" })]);
    render(<FaceEnrollmentRoster view="PENDING_APPROVAL" timezone="Asia/Kolkata" />);
    expect(await screen.findByText("Waiting for approval")).toBeInTheDocument();
    // The day and month follow the viewer's locale.
    expect(screen.getByText(/^Photos sent (27 Dec|Dec 27,) 2026, 12:00 pm IST$/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Review photos of Person 1" })).toHaveAttribute(
      "href",
      "/app/employees/1?tab=attendance",
    );
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  });

  it("only lists people whose enrollment is already open", async () => {
    serve([entry("1", { enrollment_state: "ENROLLMENT_AVAILABLE", window_expires_at: "2026-12-30T06:30:00Z" })]);
    render(<FaceEnrollmentRoster view="OPEN" timezone="Asia/Kolkata" />);
    expect(await screen.findByText(/^Closes /)).toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("steps back when the last page has emptied", async () => {
    getList.mockImplementation((_path, params) =>
      Promise.resolve({
        data: (params as { page: number }).page === 1 ? [entry("1")] : [],
        pagination: { total: (params as { page: number }).page === 1 && getList.mock.calls.length === 1 ? 51 : 1 },
        meta: {},
      } as never),
    );
    render(<FaceEnrollmentRoster view="NEEDS_OPENING" timezone="Asia/Kolkata" />);
    await userEvent.click(await screen.findByRole("button", { name: "Next" }));
    expect(await screen.findByText("Person 1")).toBeInTheDocument();
    expect(getList.mock.calls.map((c) => (c[1] as { page: number }).page)).toEqual([1, 2, 1]);
  });
});
