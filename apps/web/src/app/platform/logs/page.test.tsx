import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { platformApi } from "@/lib/platform/api";

import PlatformLogsPage from "./page";

let search = "";
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(search) }));

describe("platform system logs page", () => {
  beforeEach(() => {
    search = "";
    vi.spyOn(platformApi, "logFiles").mockResolvedValue({ enabled: true, files: [] });
    vi.spyOn(platformApi, "logEntries").mockResolvedValue({
      channel: "errors",
      entries: [],
      next_before: null,
      truncated: false,
    });
  });
  afterEach(() => vi.restoreAllMocks());

  it("opens on the error file", async () => {
    render(<PlatformLogsPage />);
    await waitFor(() =>
      expect(platformApi.logEntries).toHaveBeenLastCalledWith(
        expect.objectContaining({ channel: "errors", q: undefined }),
      ),
    );
  });

  it("looks in every file for a reference, because an outage is not in the error file", async () => {
    render(<PlatformLogsPage />);
    fireEvent.change(screen.getByLabelText("Search text"), { target: { value: "ERR-1A2B3C4D" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() =>
      expect(platformApi.logEntries).toHaveBeenLastCalledWith(
        expect.objectContaining({ channel: "all", q: "ERR-1A2B3C4D" }),
      ),
    );
  });

  it("runs the search it was linked to", async () => {
    search = "request_id=r-1";
    render(<PlatformLogsPage />);
    await waitFor(() =>
      expect(platformApi.logEntries).toHaveBeenLastCalledWith(
        expect.objectContaining({ channel: "all", request_id: "r-1" }),
      ),
    );
  });
});
