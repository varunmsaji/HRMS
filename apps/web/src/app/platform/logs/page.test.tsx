import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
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

  it("ignores the answer to an earlier filter that arrives late", async () => {
    type Reply = Awaited<ReturnType<typeof platformApi.logEntries>>;
    const reply = (event: string, next_before: string): Reply => ({
      channel: "x",
      entries: [{ timestamp: "2026-12-30T10:00:00Z", level: "error", event }],
      next_before,
      truncated: false,
    });
    let answerOld: (r: Reply) => void = () => {};
    vi.mocked(platformApi.logEntries).mockImplementation((q) =>
      q.level === "error"
        ? Promise.resolve(reply("new-filter-row", "new-cursor"))
        : new Promise<Reply>((resolve) => (answerOld = resolve)),
    );
    render(<PlatformLogsPage />);
    await waitFor(() => expect(platformApi.logEntries).toHaveBeenCalled());
    fireEvent.change(screen.getByLabelText("Level"), { target: { value: "error" } });
    expect(await screen.findByText(/new-filter-row/)).toBeInTheDocument();
    await act(async () => answerOld(reply("old-filter-row", "old-cursor")));
    expect(screen.getByText(/new-filter-row/)).toBeInTheDocument();
    expect(screen.queryByText(/old-filter-row/)).not.toBeInTheDocument();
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
