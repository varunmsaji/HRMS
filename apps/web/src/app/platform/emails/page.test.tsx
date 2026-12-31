import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { platformApi, type Dashboard, type EmailLogItem } from "@/lib/platform/api";

import PlatformDashboardPage from "../page";
import PlatformEmailsPage from "./page";

let query = "";
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(query) }));

const failed: EmailLogItem = {
  id: "e1",
  created_at: "2026-12-30T10:00:00Z",
  kind: "platform._notify",
  provider: "smtp",
  status: "FAILED",
  recipient: "asha@acme.test",
  sender: null,
  subject: "Your company is approved",
  company_id: "c1",
  company_name: "Acme",
  request_id: null,
  failure_class: "timeout",
  error_type: "TimeoutError",
  status_code: null,
  retryable: true,
  duration_ms: 10,
  follow_up: "NEEDS_ATTENTION",
  needs_company: false,
};

function mockEmails(...items: EmailLogItem[]) {
  return vi.spyOn(platformApi, "emails").mockResolvedValue({ items, pagination: null as never });
}

beforeEach(() => {
  query = "";
});
afterEach(() => vi.restoreAllMocks());

describe("email log", () => {
  it("names the company and sends a failed email again after confirming", async () => {
    const list = mockEmails(failed);
    const resend = vi.spyOn(platformApi, "resendEmail").mockResolvedValue("QUEUED");
    render(<PlatformEmailsPage />);

    expect(await screen.findByRole("link", { name: "Acme" })).toHaveAttribute("href", "/platform/companies/c1");
    fireEvent.click(screen.getByRole("button", { name: "Send again" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/get\s+this email twice/)).toBeInTheDocument();
    expect(resend).not.toHaveBeenCalled();
    fireEvent.click(within(dialog).getByRole("button", { name: "Send again" }));

    expect(await screen.findByText(/queued and will be sent shortly/)).toBeInTheDocument();
    expect(resend).toHaveBeenCalledExactlyOnceWith("e1");
    await waitFor(() => expect(list).toHaveBeenCalledTimes(2));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("keeps the dialog open with the reason when it cannot be sent", async () => {
    mockEmails(failed);
    vi.spyOn(platformApi, "resendEmail").mockRejectedValue(new Error("boom"));
    render(<PlatformEmailsPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Send again" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Send again" }));
    expect(await within(dialog).findByRole("alert")).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Send again" })).toBeEnabled();
  });

  it("offers no resend where it would not help, and says why", async () => {
    mockEmails(
      { ...failed, id: "a", needs_company: true },
      { ...failed, id: "b", follow_up: "SENT_LATER" },
      { ...failed, id: "c", follow_up: "RETRYING" },
      { ...failed, id: "d", status: "ACCEPTED", failure_class: null, follow_up: null },
    );
    render(<PlatformEmailsPage />);
    expect(await screen.findByText(/company must send a new invitation/)).toBeInTheDocument();
    expect(screen.getByText("Sent later")).toBeInTheDocument();
    expect(screen.getByText("Will be tried again automatically")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Send again" })).not.toBeInTheDocument();
  });

  it("opens with the filter from the link", async () => {
    query = "status=NEEDS_ATTENTION";
    const list = mockEmails();
    render(<PlatformEmailsPage />);
    expect(await screen.findByText("No emails.")).toBeInTheDocument();
    expect(list).toHaveBeenCalledWith(expect.objectContaining({ status: "NEEDS_ATTENTION" }));
  });
});

describe("dashboard warning", () => {
  const dashboard: Dashboard = {
    counts_by_status: {},
    total_companies: 0,
    pending_count: 0,
    oldest_pending_since: null,
    trials_expiring_within_7_days: 0,
    trials_ended_count: 0,
    registrations_last_30_days: [],
    registrations_total_30_days: 0,
    locked_company_admins: 0,
    active_platform_admins: 1,
    pending: [],
    trials_expiring: [],
    trials_ended: [],
    retention_due: [],
    recent_activity: [],
  };

  it("links to the emails that were not sent", async () => {
    vi.spyOn(platformApi, "dashboard").mockResolvedValue({ ...dashboard, failed_emails_count: 2 });
    render(<PlatformDashboardPage />);
    expect(await screen.findByText("2 emails were not sent")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View failed emails" })).toHaveAttribute(
      "href",
      "/platform/emails?status=NEEDS_ATTENTION",
    );
  });

  it.each([0, null, undefined])("is absent when the count is %s", async (count) => {
    vi.spyOn(platformApi, "dashboard").mockResolvedValue({ ...dashboard, failed_emails_count: count });
    render(<PlatformDashboardPage />);
    expect(await screen.findByText("Platform dashboard")).toBeInTheDocument();
    expect(screen.queryByText(/not sent/)).not.toBeInTheDocument();
  });
});
