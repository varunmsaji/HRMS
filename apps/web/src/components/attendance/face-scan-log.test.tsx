import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/api/client", () => ({ apiClient: { getList: vi.fn() } }));

import { FaceScanLog } from "@/components/attendance/face-scan-log";
import { apiClient } from "@/lib/api/client";
import { describeScanPhoto, faceScanResult, percent } from "@/lib/attendance/face-scans";
import type { FaceScan, FaceScanPhoto } from "@/lib/attendance/types";

const mockedGetList = vi.mocked(apiClient.getList);

function photo(number: number, overrides: Partial<FaceScanPhoto> = {}): FaceScanPhoto {
  return {
    number,
    live_result: "LIVE",
    live_problem: null,
    live_score: "0.9500",
    match_result: "MATCHED",
    similarity: "0.9400",
    ...overrides,
  };
}

function scan(id: string, overrides: Partial<FaceScan> = {}): FaceScan {
  return {
    id,
    employee_id: "emp-1",
    employee_name: "Ravi Kumar",
    scanned_at: "2026-12-26T03:30:00Z",
    direction: "IN",
    result: "IDENTITY_INCONSISTENT",
    service_problem: false,
    provider_down: false,
    similarity: "0.8600",
    live_score: "0.9500",
    punch_id: null,
    photos: [photo(1), photo(2, { match_result: "NO_MATCH", similarity: "0.8600" }), photo(3, { match_result: null, similarity: null })],
    ...overrides,
  };
}

function envelope(data: FaceScan[], total = data.length) {
  return { data, pagination: { page: 1, per_page: 25, total, total_pages: 1 }, meta: {} } as never;
}

beforeEach(() => {
  mockedGetList.mockReset();
});
afterEach(cleanup);

describe("FaceScanLog", () => {
  it("shows why a scan failed and which photo was the problem", async () => {
    mockedGetList.mockResolvedValue(envelope([scan("1")]));
    render(<FaceScanLog timezone="UTC" employeeId="emp-1" dateFrom="2026-12-01" dateTo="2026-12-31" />);

    expect(await screen.findByText("One photo did not match")).toBeInTheDocument();
    expect(screen.getByText("Punch in")).toBeInTheDocument();
    expect(screen.getByText("Photo 1: real person 95.0%, matched 94.0%")).toBeInTheDocument();
    expect(screen.getByText("Photo 2: real person 95.0%, did not match (86.0%)")).toHaveClass("font-medium");
    expect(screen.getByText("Photo 3: real person 95.0%, match not checked")).not.toHaveClass("font-medium");
    expect(screen.queryByText("Ravi Kumar")).not.toBeInTheDocument();
    expect(mockedGetList).toHaveBeenCalledWith("/attendance/face-scans", {
      page: 1,
      per_page: 25,
      employee_id: "emp-1",
      date_from: "2026-12-01",
      date_to: "2026-12-31",
      outcome: "FAILED",
    });
  });

  it("names the employee company-wide and can include passed scans", async () => {
    mockedGetList.mockResolvedValue(envelope([scan("1", { result: "MATCHED", photos: [] })]));
    render(<FaceScanLog timezone="UTC" showEmployee includePassed />);
    expect(await screen.findByRole("link", { name: "Ravi Kumar" })).toHaveAttribute("href", "/app/employees/emp-1?tab=attendance");
    expect(screen.getByText("Passed")).toBeInTheDocument();
    expect(mockedGetList.mock.calls[0][1]).toMatchObject({ outcome: "ALL" });
  });

  it("keeps the list and never repeats a scan while loading more, even after an error", async () => {
    const first = Array.from({ length: 25 }, (_, i) => scan(`a${i}`));
    mockedGetList
      .mockResolvedValueOnce(envelope(first, 26))
      .mockRejectedValueOnce(new Error("boom"))
      .mockResolvedValueOnce(envelope([first[24], scan("last", { result: "NO_FACE" })], 26));
    render(<FaceScanLog timezone="UTC" />);
    const more = await screen.findByRole("button", { name: "Load more" });
    await userEvent.click(more);
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByText("Showing 25 of 26")).toBeInTheDocument();
    await userEvent.click(more);
    await waitFor(() => expect(screen.getByText("Showing 26 of 26")).toBeInTheDocument());
    expect(screen.getByText("No face found")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("moves on to the next page after a new scan shifted the pages", async () => {
    const scans = Array.from({ length: 52 }, (_, i) => scan(`a${i}`));
    // One new scan arrives after page 1, so page 2 starts with the last scan of page 1.
    const shifted = [scan("new"), ...scans];
    mockedGetList
      .mockResolvedValueOnce(envelope(scans.slice(0, 25), 52))
      .mockResolvedValueOnce(envelope(shifted.slice(25, 50), 53))
      .mockResolvedValueOnce(envelope(shifted.slice(50), 53));
    render(<FaceScanLog timezone="UTC" />);
    await userEvent.click(await screen.findByRole("button", { name: "Load more" }));
    await screen.findByText("Showing 49 of 53");
    await userEvent.click(screen.getByRole("button", { name: "Load more" }));
    await screen.findByText("Showing 52 of 53");
    expect(mockedGetList.mock.calls.map((call) => call[1]?.page)).toEqual([1, 2, 3]);
    expect(screen.queryByRole("button", { name: "Load more" })).not.toBeInTheDocument();
  });

  it("says so when there is nothing, and offers a retry on failure", async () => {
    mockedGetList.mockRejectedValueOnce(new Error("boom")).mockResolvedValueOnce(envelope([]));
    render(<FaceScanLog timezone="UTC" />);
    await userEvent.click(await screen.findByRole("button", { name: /try again/i }));
    expect(await screen.findByText("No failed face scans.")).toBeInTheDocument();
  });
});

describe("face scan wording", () => {
  it("does not blame the employee for a service problem", () => {
    expect(faceScanResult({ result: "PROVIDER_ERROR", provider_down: true }).label).toBe("Face service was down");
    expect(faceScanResult({ result: "PROVIDER_ERROR", provider_down: false }).help).toMatch(/Not the employee's fault/);
    expect(faceScanResult({ result: "SOMETHING_NEW", provider_down: false }).label).toBe("Refused");
  });

  it("never rounds a score up to the mark it missed", () => {
    expect(percent("0.8999")).toBe("89.9%");
    expect(percent("0.5800")).toBe("58.0%");
    expect(percent("1.0000")).toBe("100.0%");
    expect(percent(null)).toBeNull();
  });

  it("explains photos that failed before matching", () => {
    const unmatched = { match_result: null, similarity: null };
    expect(describeScanPhoto(photo(1, { ...unmatched, live_result: "SPOOF_SUSPECTED", live_score: "0.1000" }))).toBe(
      "Photo 1: looked like a photo or screen (real person 10.0%)",
    );
    expect(
      describeScanPhoto(photo(2, { ...unmatched, live_result: "INCONCLUSIVE", live_problem: "FACE_TOO_SMALL", live_score: null })),
    ).toBe("Photo 2: face too far away");
  });
});
