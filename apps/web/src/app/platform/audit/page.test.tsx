import { render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { platformApi, type AuditDetails, type AuditEntry, type CompanyDetail } from "@/lib/platform/api";
import { auditChanges } from "@/lib/platform/audit";

import CompanyDetailPage from "../companies/[id]/page";
import PlatformAuditPage from "./page";

vi.mock("next/navigation", () => ({ useParams: () => ({ id: "c1" }) }));

const NOTHING: AuditDetails = {
  plan: null,
  seat_limit: null,
  trial_ends_at: null,
  admin_username: null,
  admin_role: null,
  email_kind: null,
};

function entry(details: Partial<AuditDetails> | null, overrides: Partial<AuditEntry> = {}): AuditEntry {
  return {
    id: "a1",
    created_at: "2026-12-31T10:00:00Z",
    actor_username: "varun",
    action: "SUBSCRIPTION_CHANGED",
    company_id: "c1",
    company_name: "Acme",
    details: details && { ...NOTHING, ...details },
    reason: null,
    before_status: null,
    after_status: null,
    request_id: null,
    ...overrides,
  };
}

const PLAN_AND_SEATS = entry({
  plan: { before: "Basic", after: "Pro" },
  seat_limit: { before: null, after: 100 },
});

function mockLog(items: AuditEntry[]) {
  const pagination = { page: 1, per_page: 25, total: items.length, total_pages: 1 } as never;
  vi.spyOn(platformApi, "auditLog").mockResolvedValue({ items, pagination });
}

afterEach(() => vi.restoreAllMocks());

describe("auditChanges", () => {
  it("lists every change of one entry", () => {
    expect(auditChanges(PLAN_AND_SEATS)).toEqual(["Plan: Basic → Pro", "Seat limit: plan default → 100"]);
  });

  it("shows only the new trial end when the old one was not recorded", () => {
    const after = "2027-01-15T12:00:00Z";
    const [old] = auditChanges(entry({ trial_ends_at: { before: null, after } }));
    expect(old).toMatch(/^Trial now ends .*2027/);
    const [both] = auditChanges(entry({ trial_ends_at: { before: "2026-12-20T12:00:00Z", after } }));
    expect(both).toMatch(/^Trial end: .*2026 → .*2027/);
  });

  it("names the admin and the kind of email", () => {
    expect(auditChanges(entry({ admin_username: "ravi", admin_role: "SUPER_ADMIN" }))).toEqual([
      "Added ravi as Super admin",
    ]);
    expect(auditChanges(entry({ admin_username: "ravi" }))).toEqual(["Admin: ravi"]);
    expect(auditChanges(entry({ email_kind: "onboarding_invite" }))).toEqual(["Email: Onboarding invite"]);
  });

  it("leaves out what stayed the same, and copes with an older API", () => {
    expect(auditChanges(entry({ plan: { before: "Pro", after: "Pro" } }))).toEqual([]);
    expect(auditChanges(entry(null, { details: undefined }))).toEqual([]);
  });
});

describe("audit pages", () => {
  it("show the company and what changed on the audit log", async () => {
    mockLog([
      PLAN_AND_SEATS,
      entry(null, { id: "a2", action: "COMPANY_SUSPENDED", before_status: "ACTIVE", after_status: "SUSPENDED" }),
      entry(null, { id: "a3", action: "PLATFORM_LOGIN", company_id: null, company_name: null }),
    ]);
    render(<PlatformAuditPage />);

    const changed = (await screen.findByText("Plan: Basic → Pro")).closest("tr")!;
    expect(within(changed).getByText("Seat limit: plan default → 100")).toBeInTheDocument();
    expect(within(changed).getByRole("link", { name: "Acme" })).toHaveAttribute(
      "href",
      "/platform/companies/c1",
    );
    expect(screen.getByText("ACTIVE → SUSPENDED")).toBeInTheDocument();
    const login = screen.getByText("PLATFORM_LOGIN", { selector: "td *" }).closest("tr")!;
    expect(within(login).queryByRole("link")).not.toBeInTheDocument();
  });

  it("show what changed in the company's history", async () => {
    mockLog([PLAN_AND_SEATS]);
    vi.spyOn(platformApi, "plans").mockResolvedValue([]);
    vi.spyOn(platformApi, "getCompany").mockResolvedValue({
      id: "c1",
      name: "Acme",
      status: "ACTIVE",
      created_at: "2026-10-01T10:00:00Z",
      subscription: null,
      usage: { employees: 1, active_users: 1 },
    } as CompanyDetail);
    render(<CompanyDetailPage />);
    expect(
      await screen.findByText(/\(Plan: Basic → Pro; Seat limit: plan default → 100\)/),
    ).toBeInTheDocument();
  });
});
