import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { platformApi, type CompanyDetail, type CompanyListItem, type Dashboard } from "@/lib/platform/api";
import { trialEnded } from "@/lib/platform/trial";

import CompanyDetailPage from "./companies/[id]/page";
import PlatformDashboardPage from "./page";

vi.mock("next/navigation", () => ({ useParams: () => ({ id: "c1" }) }));

const DAY = 86_400_000;
const inDays = (n: number) => new Date(Date.now() + n * DAY).toISOString();

const company: CompanyListItem = {
  id: "c1",
  name: "Acme",
  status: "TRIAL",
  industry_code: null,
  company_size: null,
  created_at: inDays(-60),
  trial_ends_at: inDays(-10),
  admin_email: "admin@acme.test",
  admin_name: "Asha",
};

const dashboard: Dashboard = {
  counts_by_status: { TRIAL: 1 },
  total_companies: 1,
  pending_count: 0,
  oldest_pending_since: null,
  trials_expiring_within_7_days: 0,
  trials_ended_count: 1,
  registrations_last_30_days: [],
  registrations_total_30_days: 0,
  locked_company_admins: 0,
  active_platform_admins: 1,
  pending: [],
  trials_expiring: [],
  trials_ended: [company],
  retention_due: [],
  recent_activity: [],
};

function detail(overrides: Partial<CompanyDetail>): CompanyDetail {
  return {
    ...company,
    country_code: "IN",
    timezone: "Asia/Kolkata",
    status_reason: null,
    status_changed_at: null,
    approved_at: null,
    retention_until: null,
    admin_locked: false,
    subscription: { plan_code: "FREE", plan_name: "Free", status: "TRIALING", trial_ends_at: null, seat_limit_override: null },
    usage: { employees: 1, active_users: 1 },
    ...overrides,
  };
}

function mockDetail(overrides: Partial<CompanyDetail>) {
  vi.spyOn(platformApi, "getCompany").mockResolvedValue(detail(overrides));
  vi.spyOn(platformApi, "auditLog").mockResolvedValue({ items: [], pagination: {} as never });
  vi.spyOn(platformApi, "plans").mockResolvedValue([]);
}

afterEach(() => vi.restoreAllMocks());

describe("ended trials", () => {
  it("counts only a company still on trial after its end date", () => {
    expect(trialEnded(company)).toBe(true);
    expect(trialEnded({ status: "TRIAL", trial_ends_at: inDays(1) })).toBe(false);
    expect(trialEnded({ status: "TRIAL", trial_ends_at: null })).toBe(false);
    expect(trialEnded({ status: "SUSPENDED", trial_ends_at: inDays(-10) })).toBe(false);
  });

  it("are listed on the dashboard, where the company can be made active", async () => {
    vi.spyOn(platformApi, "dashboard").mockResolvedValue(dashboard);
    const act = vi.spyOn(platformApi, "act").mockResolvedValue(detail({ status: "ACTIVE" }));
    render(<PlatformDashboardPage />);

    expect(await screen.findByText(/Trial ended, still has full access/)).toBeInTheDocument();
    expect(screen.getByText(/trial ended 10d ago/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Make active" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click([...dialog.querySelectorAll("button")].find((b) => b.textContent === "Make active")!);
    await waitFor(() => expect(act).toHaveBeenCalledWith("c1", "activate", {}));
  });

  it("show no warning on the dashboard when there are none", async () => {
    vi.spyOn(platformApi, "dashboard").mockResolvedValue({ ...dashboard, trials_ended_count: 0, trials_ended: [] });
    render(<PlatformDashboardPage />);
    expect(await screen.findByText("Platform dashboard")).toBeInTheDocument();
    expect(screen.queryByText(/still has full access/)).not.toBeInTheDocument();
  });

  it("are pointed out on the company page", async () => {
    mockDetail({});
    render(<CompanyDetailPage />);
    expect(await screen.findByText(/The trial ended on/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Make active" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "+7 days" })).toBeInTheDocument();
  });

  it("leave no trial actions on an active company", async () => {
    mockDetail({ status: "ACTIVE", trial_ends_at: null });
    render(<CompanyDetailPage />);
    expect(await screen.findByRole("button", { name: "Suspend" })).toBeInTheDocument();
    expect(screen.queryByText(/The trial ended on/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Make active" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "+7 days" })).not.toBeInTheDocument();
  });
});
