import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/api/client", () => ({ apiClient: { getList: vi.fn() } }));

import { PunchChangeLog } from "@/components/attendance/punch-change-log";
import { apiClient } from "@/lib/api/client";
import type { PunchChange } from "@/lib/attendance/types";

const mockedGetList = vi.mocked(apiClient.getList);

function change(id: string, overrides: Partial<PunchChange> = {}): PunchChange {
  return {
    id,
    kind: "ADDED",
    employee_id: "emp-1",
    employee_name: "Ravi Kumar",
    punch_id: `p-${id}`,
    direction: "OUT",
    punch_time: "2026-08-10T18:00:00Z",
    source: "ADMIN",
    reason: "Forgot to punch out",
    replaced_punch_time: null,
    replaced_direction: null,
    regularization_request_id: null,
    requested_by_name: null,
    changed_by_user_id: "u-1",
    changed_by_name: "Asha Rao",
    changed_at: "2026-08-11T05:00:00Z",
    ...overrides,
  };
}

function envelope(data: PunchChange[], total = data.length) {
  return { data, pagination: { page: 1, per_page: 25, total, total_pages: 1 }, meta: {} } as never;
}

beforeEach(() => mockedGetList.mockReset());
afterEach(cleanup);

describe("PunchChangeLog", () => {
  it("shows who changed which punch, when, and the reason", async () => {
    mockedGetList.mockResolvedValue(envelope([change("1")]));
    render(<PunchChangeLog timezone="UTC" employeeId="emp-1" dateFrom="2026-08-01" dateTo="2026-08-31" />);

    expect(await screen.findByText(/Asha Rao added a punch-out at/)).toBeInTheDocument();
    expect(screen.getByText("Punch added")).toBeInTheDocument();
    expect(screen.getByText(/Reason: Forgot to punch out/)).toBeInTheDocument();
    expect(mockedGetList).toHaveBeenCalledWith(
      "/attendance/punch-changes",
      expect.objectContaining({ employee_id: "emp-1", date_from: "2026-08-01", date_to: "2026-08-31", page: 1 }),
    );
  });

  it("names the employee on each line in the company-wide view", async () => {
    mockedGetList.mockResolvedValue(envelope([change("1")]));
    render(<PunchChangeLog timezone="UTC" showEmployee />);
    expect(await screen.findByRole("link", { name: "Ravi Kumar" })).toHaveAttribute("href", "/app/attendance/employee/emp-1");
  });

  it("shows who raised and who approved a regularization", async () => {
    mockedGetList.mockResolvedValue(
      envelope([change("1", { kind: "REPLACED", source: "REGULARIZATION", requested_by_name: "Ravi Kumar", replaced_punch_time: "2026-08-10T10:30:00Z" })]),
    );
    render(<PunchChangeLog timezone="UTC" />);
    expect(await screen.findByText("Requested by Ravi Kumar, approved by Asha Rao")).toBeInTheDocument();
    expect(screen.getByText("Punch corrected")).toBeInTheDocument();
  });

  it("says plainly when nothing was changed by hand", async () => {
    mockedGetList.mockResolvedValue(envelope([]));
    render(<PunchChangeLog timezone="UTC" />);
    expect(await screen.findByText("No manual changes.")).toBeInTheDocument();
  });

  it("keeps only the given day's punches when asked", async () => {
    mockedGetList.mockResolvedValue(envelope([change("1"), change("2", { punch_id: "other-day" })]));
    render(<PunchChangeLog timezone="UTC" onlyPunchIds={new Set(["p-1"])} />);
    await screen.findByText(/Asha Rao added/);
    expect(screen.getAllByText(/Asha Rao added/)).toHaveLength(1);
    expect(screen.getByText("1 change")).toBeInTheDocument();
  });

  it("loads the next page on request", async () => {
    mockedGetList
      .mockResolvedValueOnce(envelope(Array.from({ length: 25 }, (_, i) => change(`a${i}`)), 26))
      .mockResolvedValueOnce(envelope([change("last", { reason: "Late entry" })], 26));
    render(<PunchChangeLog timezone="UTC" />);
    await screen.findByText("Showing 25 of 26");
    await userEvent.click(screen.getByRole("button", { name: "Load more" }));
    await waitFor(() => expect(screen.getByText("Showing 26 of 26")).toBeInTheDocument());
    expect(mockedGetList).toHaveBeenLastCalledWith("/attendance/punch-changes", expect.objectContaining({ page: 2 }));
    expect(screen.getByText(/Late entry/)).toBeInTheDocument();
  });

  it("never repeats a change, and still reaches the new one, after a new one shifted the pages", async () => {
    const changes = Array.from({ length: 52 }, (_, i) => change(`a${i}`, { reason: `Reason ${i}.` }));
    // One new change is made after page 1, so page 2 starts with the last change of page 1.
    const shifted = [change("new", { reason: "Just added." }), ...changes];
    mockedGetList
      .mockResolvedValueOnce(envelope(changes.slice(0, 25), 52))
      .mockResolvedValueOnce(envelope(shifted.slice(25, 50), 53))
      .mockResolvedValueOnce(envelope(shifted.slice(50), 53))
      .mockResolvedValueOnce(envelope(shifted.slice(0, 25), 53));
    render(<PunchChangeLog timezone="UTC" />);
    await userEvent.click(await screen.findByRole("button", { name: "Load more" }));
    await screen.findByText("Showing 49 of 53");
    expect(screen.getAllByText("Reason: Reason 24.")).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: "Load more" }));
    await screen.findByText("Showing 52 of 53");
    expect(mockedGetList.mock.calls.map((call) => call[1]?.page)).toEqual([1, 2, 3]);
    expect(screen.queryByRole("button", { name: "Load more" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show newer changes" }));
    expect(await screen.findByText("Reason: Just added.")).toBeInTheDocument();
    expect(screen.getByText("Showing 25 of 53")).toBeInTheDocument();
  });

  it("offers a retry when the history cannot be loaded", async () => {
    mockedGetList.mockRejectedValueOnce(new Error("boom")).mockResolvedValueOnce(envelope([change("1")]));
    render(<PunchChangeLog timezone="UTC" />);
    await userEvent.click(await screen.findByRole("button", { name: /try again/i }));
    expect(await screen.findByText(/Asha Rao added/)).toBeInTheDocument();
  });
});
