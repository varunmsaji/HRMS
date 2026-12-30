import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api/errors";
import { platformApi, type Issue, type Issues, type PlatformHealth } from "@/lib/platform/api";

import IssuesPage from "./page";

const issue: Issue = {
  id: "i1",
  kind: "server",
  severity: "warning",
  service: "api",
  event: "app_error",
  error: "FACE_PROVIDER_OUTAGE",
  where: "POST /v1/attendance/face-punches",
  count: 7,
  first_seen: "2026-12-29T04:00:00Z",
  last_seen: "2026-12-30T04:00:00Z",
  reference: "ERR-1A2B3C4D",
  request_id: "r1",
  companies: [
    { id: "c1", name: "Acme", count: 5 },
    { id: "c2", name: null, count: 1 },
  ],
  count_without_company: 1,
  users: 3,
};
const job: Issue = {
  ...issue,
  id: "i2",
  kind: "job",
  severity: "error",
  service: "worker",
  event: "some_new_job_failed",
  error: null,
  where: null,
  count: 1,
  last_seen: "2026-12-28T04:00:00Z",
  reference: null,
  request_id: null,
  companies: [],
  count_without_company: 1,
  users: 0,
};
const list: Issues = {
  enabled: true,
  since: "2026-12-23T04:00:00Z",
  issues: [issue, job],
  truncated: false,
};
const health: PlatformHealth = {
  checked_at: "2026-12-30T05:00:00Z",
  checks: [
    { key: "database", status: "ok", value: null, limit: null, at: null },
    { key: "scheduler_heartbeat", status: "problem", value: 900, limit: 300, at: null },
  ],
};

describe("platform issues and health page", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.spyOn(platformApi, "issues").mockResolvedValue(list);
    vi.spyOn(platformApi, "health").mockResolvedValue(health);
  });
  afterEach(() => vi.restoreAllMocks());

  it("shows issues in plain words, with who was affected and a link to the logs", async () => {
    render(<IssuesPage />);
    const toggle = await screen.findByRole("button", { name: /Face service is down/ });
    expect(screen.getByText("Acme and 1 more")).toBeInTheDocument();
    expect(screen.getByText("Some new job failed")).toBeInTheDocument();
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("link", { name: "Show the latest one in the logs" })).toHaveAttribute(
      "href",
      "/platform/logs?q=ERR-1A2B3C4D",
    );
    expect(screen.getByText("Company not recorded: 1")).toBeInTheDocument();
  });

  it("puts health problems in view and keeps passed checks folded", async () => {
    render(<IssuesPage />);
    expect(await screen.findByText("Job scheduler")).toBeInTheDocument();
    expect(screen.getByText("Last ran 15 minutes ago")).toBeInTheDocument();
    expect(screen.getByText("Show 1 passed check")).toBeInTheDocument();
  });

  it("filters by type here and by period and company on the server", async () => {
    render(<IssuesPage />);
    await screen.findByText("Some new job failed");
    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "job" } });
    expect(screen.queryByText("Face service is down")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Company"), { target: { value: "c1" } });
    fireEvent.change(screen.getByLabelText("Period"), { target: { value: "30" } });
    await waitFor(() =>
      expect(platformApi.issues).toHaveBeenLastCalledWith({ days: 30, company_id: "c1" }),
    );
    expect(within(screen.getByLabelText("Company")).getByText("Acme")).toBeInTheDocument();
  });

  it("marks as new only what happened since the last visit", async () => {
    localStorage.setItem(
      "hrms.platform.issues.last-visit",
      String(new Date("2026-12-29T12:00:00Z").getTime()),
    );
    render(<IssuesPage />);
    await screen.findByText("Some new job failed");
    expect(screen.getAllByText("New")).toHaveLength(1);
  });

  it("never shows a failed load as an empty, healthy page", async () => {
    vi.mocked(platformApi.issues).mockRejectedValue(
      new ApiError({ status: 500, code: "X", message: "Boom" }),
    );
    vi.mocked(platformApi.health).mockRejectedValue(
      new ApiError({ status: 500, code: "X", message: "Boom" }),
    );
    render(<IssuesPage />);
    expect(await screen.findByText(/Health could not be checked/)).toBeInTheDocument();
    expect(await screen.findByText("Issues could not be loaded.")).toBeInTheDocument();
    expect(screen.queryByText(/No issues found/)).not.toBeInTheDocument();
    expect(screen.queryByText(/checks passed/)).not.toBeInTheDocument();
  });
});
