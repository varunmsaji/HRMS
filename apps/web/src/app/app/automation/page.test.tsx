import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/api/client", () => ({
  apiClient: { get: vi.fn(), put: vi.fn(), post: vi.fn(), getList: vi.fn() },
}));
const can = vi.fn<(code: string) => boolean>();
vi.mock("@/lib/auth/use-permissions", () => ({ usePermissions: () => ({ can }) }));
vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

import AutomationPage from "@/app/app/automation/page";
import { apiClient } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import type {
  AutomationExecution,
  AutomationStats,
  AutomationTemplate,
  DryRunResult,
} from "@/lib/automation/types";

const get = vi.mocked(apiClient.get);
const put = vi.mocked(apiClient.put);
const post = vi.mocked(apiClient.post);
const getList = vi.mocked(apiClient.getList);

const TIME = { type: "string", default: "09:00", pattern: "^([01]\\d|2[0-3]):[0-5]\\d$" };

function template(over: Partial<AutomationTemplate> = {}): AutomationTemplate {
  return {
    code: "PROBATION_ENDING",
    version: 1,
    title: "Probation ending reminder",
    description: "Tells the manager a probation period is about to end.",
    category: "Employee lifecycle",
    notification_type: "AUTOMATION_PROBATION_ENDING",
    param_schema: {
      properties: {
        local_time: TIME,
        lead_days: { type: "integer", default: 7, minimum: 1, maximum: 90 },
      },
    },
    defaults: { local_time: "09:00", lead_days: 7 },
    company_timezone: "Asia/Kolkata",
    rule: null,
    last_run: null,
    ...over,
  };
}

const RULE = {
  id: "r1",
  template_code: "PROBATION_ENDING",
  template_version: 1,
  enabled: false,
  params: { local_time: "09:00", lead_days: 7 },
  version: 3,
  updated_at: "2026-11-30T09:00:00Z",
  outdated: false,
};

const STATS: AutomationStats = { days: 30, by_status: {}, rules_needing_attention: [], visibility: "full" };

function serve(templates: AutomationTemplate[], stats: AutomationStats = STATS) {
  get.mockImplementation(async (path: string) => {
    if (path === "/automation/templates") return templates;
    if (path === "/automation/stats") return stats;
    throw new Error(`unexpected GET ${path}`);
  });
}

function dry(over: Partial<DryRunResult> = {}): DryRunResult {
  return { business_date: "2026-11-30", total: 0, truncated: false, items: [], ...over };
}

beforeEach(() => {
  for (const m of [get, put, post, getList]) m.mockReset();
  can.mockReset();
  can.mockReturnValue(true);
});
afterEach(cleanup);

describe("Automation Centre library", () => {
  it("lists each automation with whether it is on and what it last did", async () => {
    serve([
      template({ rule: { ...RULE, enabled: true }, last_run: { status: "SUCCEEDED", business_date: "2026-11-30", finished_at: null, summary: { subjects: 2, succeeded: 2 }, skip_reason: null, date_is_utc_detection: false } }),
      template({ code: "MISSING_PUNCH", title: "Missing punch reminder" }),
    ]);
    render(<AutomationPage />);
    const card = await screen.findByRole("heading", { name: "Probation ending reminder" });
    const scope = within(card.closest("div")!.parentElement!);
    expect(scope.getByText("On")).toBeInTheDocument();
    expect(scope.getByText(/2 notified/)).toBeInTheDocument();
    expect(scope.getByText("30/11/2026", { exact: false })).toBeInTheDocument();
    expect(screen.getByText("Not set up")).toBeInTheDocument();
    expect(screen.getByText(/only send notifications/i)).toBeInTheDocument();
  });

  it("warns, in words, about an automation whose last check did not finish", async () => {
    serve(
      [template({ rule: { ...RULE, enabled: true }, last_run: { status: "PARTIAL", business_date: "2026-11-30", finished_at: null, summary: { subjects: 3, succeeded: 2, failed: 1 }, skip_reason: null, date_is_utc_detection: false } })],
      { ...STATS, by_status: { FAILED: 1 }, rules_needing_attention: ["PROBATION_ENDING"] },
    );
    render(<AutomationPage />);
    expect(await screen.findByText(/did not run or finish cleanly/)).toHaveTextContent("Probation ending reminder");
    expect(screen.getByText("Needs attention")).toBeInTheDocument();
    expect(screen.getByText(/2 notified, 1 failed/)).toBeInTheDocument();
  });

  it("offers no channel choice and links to the separate attendance emails settings", async () => {
    serve([template()]);
    render(<AutomationPage />);
    await screen.findByRole("heading", { name: "Probation ending reminder" });
    expect(screen.queryByRole("combobox", { name: /channel|send by/i })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /attendance emails/i })).toHaveAttribute("href", "/app/attendance-digests");
  });

  it("shows a load failure with a retry", async () => {
    get.mockRejectedValue(new ApiError({ status: 500, code: "BOOM", message: "Server trouble" }));
    render(<AutomationPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent(/server trouble/i);
    expect(screen.getByRole("button", { name: /try again|retry/i })).toBeInTheDocument();
  });
});

describe("setting up an automation", () => {
  it("builds the form from the template, says what the time means, and validates before calling the server", async () => {
    serve([template()]);
    const user = userEvent.setup();
    render(<AutomationPage />);
    await user.click(await screen.findByRole("button", { name: "Set up" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByLabelText("Run after")).toHaveValue("09:00");
    expect(within(dialog).getByLabelText(/remind this many days before/i)).toHaveValue(7);
    expect(within(dialog).getByText(/IST/)).toBeInTheDocument();
    expect(within(dialog).getByText(/up to 15 minutes after/)).toBeInTheDocument();

    await user.clear(within(dialog).getByLabelText(/remind this many days before/i));
    await user.type(within(dialog).getByLabelText(/remind this many days before/i), "200");
    await user.click(within(dialog).getByRole("button", { name: "Save" }));
    expect(await within(dialog).findByText(/at most 90/)).toBeInTheDocument();
    expect(put).not.toHaveBeenCalled();
  });

  it("saves a new rule without If-Match, and says it is still off", async () => {
    serve([template()]);
    put.mockResolvedValue(RULE);
    const user = userEvent.setup();
    render(<AutomationPage />);
    await user.click(await screen.findByRole("button", { name: "Set up" }));
    const dialog = await screen.findByRole("dialog");
    await user.clear(within(dialog).getByLabelText(/remind this many days before/i));
    await user.type(within(dialog).getByLabelText(/remind this many days before/i), "10");
    await user.click(within(dialog).getByRole("button", { name: "Save" }));
    await waitFor(() =>
      expect(put).toHaveBeenCalledWith(
        "/automation/rules/PROBATION_ENDING",
        { params: { local_time: "09:00", lead_days: 10 } },
        undefined,
      ),
    );
    expect(await screen.findByText(/off until you turn it on/)).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("sends the rule's version as If-Match when editing, and reloads on a conflict", async () => {
    serve([template({ rule: RULE })]);
    put.mockRejectedValue(new ApiError({ status: 409, code: "VERSION_CONFLICT", message: "Changed by someone else" }));
    const user = userEvent.setup();
    render(<AutomationPage />);
    await user.click(await screen.findByRole("button", { name: "Edit settings" }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Save" }));
    await waitFor(() =>
      expect(put).toHaveBeenCalledWith("/automation/rules/PROBATION_ENDING", expect.anything(), { ifMatch: "3" }),
    );
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(/someone else changed/i);
    await waitFor(() => expect(get.mock.calls.filter(([p]) => p === "/automation/templates").length).toBeGreaterThan(1));
  });

  it("shows the server's message beside the setting it refused", async () => {
    serve([template()]);
    put.mockRejectedValue(
      new ApiError({
        status: 422,
        code: "INVALID_PARAMETERS",
        message: "The rule's parameters are not valid",
        details: [{ field: "lead_days", code: "INVALID_PARAMETER", message: "Too long for this company" }],
      }),
    );
    const user = userEvent.setup();
    render(<AutomationPage />);
    await user.click(await screen.findByRole("button", { name: "Set up" }));
    await user.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Too long for this company")).toBeInTheDocument();
  });

  it("previews with the values on screen and says nothing was sent", async () => {
    serve([template()]);
    post.mockResolvedValue(
      dry({ total: 1, items: [{ subject_type: "EMPLOYEE", subject_id: "e1", period: "p", recipient_count: 2, title: "Probation ending soon", body: "Sam's probation ends soon." }] }),
    );
    const user = userEvent.setup();
    render(<AutomationPage />);
    await user.click(await screen.findByRole("button", { name: "Set up" }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Preview" }));
    await waitFor(() =>
      expect(post).toHaveBeenCalledWith("/automation/templates/PROBATION_ENDING/dry-run", {
        params: { local_time: "09:00", lead_days: 7 },
      }),
    );
    expect(await within(dialog).findByText(/1 note would be sent today/)).toBeInTheDocument();
    expect(within(dialog).getByText(/Nothing has been sent/)).toBeInTheDocument();
    expect(within(dialog).getByText("Sam's probation ends soon.")).toBeInTheDocument();
    expect(put).not.toHaveBeenCalled();
  });
});

describe("turning an automation on and off", () => {
  it("asks first, shows today's reach, then enables with the rule's version", async () => {
    serve([template({ rule: RULE })]);
    post.mockImplementation(async (path: string) => {
      if (path.endsWith("/dry-run")) return dry({ total: 4 });
      return { ...RULE, enabled: true, version: 4 };
    });
    const user = userEvent.setup();
    render(<AutomationPage />);
    await user.click(await screen.findByRole("button", { name: "Turn on" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/never approves, rejects, confirms or changes anything/i)).toBeInTheDocument();
    expect(await within(dialog).findByText(/would be sent/)).toHaveTextContent("4");
    expect(post).not.toHaveBeenCalledWith(expect.stringContaining("/enable"), undefined, expect.anything());
    await user.click(within(dialog).getByRole("button", { name: "Turn on" }));
    await waitFor(() =>
      expect(post).toHaveBeenCalledWith("/automation/rules/PROBATION_ENDING/enable", undefined, { ifMatch: "3" }),
    );
    expect(await screen.findByText(/is on\. It will run/)).toBeInTheDocument();
  });

  it("turns off straight away, since stopping is always safe", async () => {
    serve([template({ rule: { ...RULE, enabled: true } })]);
    post.mockResolvedValue({ ...RULE, enabled: false, version: 4 });
    const user = userEvent.setup();
    render(<AutomationPage />);
    await user.click(await screen.findByRole("button", { name: "Turn off" }));
    await waitFor(() =>
      expect(post).toHaveBeenCalledWith("/automation/rules/PROBATION_ENDING/disable", undefined, { ifMatch: "3" }),
    );
    expect(await screen.findByText(/will not send anything until you turn it back on/)).toBeInTheDocument();
  });

  it("can still be turned on when today's reach cannot be worked out", async () => {
    serve([template({ rule: RULE })]);
    post.mockImplementation(async (path: string) => {
      if (path.endsWith("/dry-run")) throw new ApiError({ status: 500, code: "BOOM", message: "x" });
      return { ...RULE, enabled: true };
    });
    const user = userEvent.setup();
    render(<AutomationPage />);
    await user.click(await screen.findByRole("button", { name: "Turn on" }));
    const dialog = await screen.findByRole("dialog");
    expect(await within(dialog).findByText(/could not work out today/)).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Turn on" })).toBeEnabled();
  });
});

describe("a person who may only view", () => {
  beforeEach(() => can.mockReturnValue(false));

  it("sees settings and can preview, but has nothing to save or switch", async () => {
    serve([template({ rule: { ...RULE, enabled: true } })]);
    post.mockResolvedValue(dry({ total: 3 }));
    const user = userEvent.setup();
    render(<AutomationPage />);
    expect(await screen.findByRole("heading", { name: "Probation ending reminder" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /turn on|turn off|set up|edit settings/i })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "View settings" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByLabelText("Run after")).toBeDisabled();
    expect(within(dialog).queryByRole("button", { name: "Save" })).not.toBeInTheDocument();
    expect(within(dialog).getByText(/only an administrator can change them/)).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Preview" }));
    expect(await within(dialog).findByText(/3 notes would be sent today/)).toBeInTheDocument();
  });
});

describe("a company-wide HR administrator (status only)", () => {
  beforeEach(() => can.mockReturnValue(false));
  const STATUS: AutomationStats = { days: 30, by_status: {}, rules_needing_attention: [], visibility: "status" };
  const enabled = () =>
    template({
      rule: { ...RULE, enabled: true },
      last_run: { status: "SUCCEEDED", business_date: "2026-11-30", finished_at: null, summary: {}, skip_reason: null, date_is_utc_detection: false },
    });

  it("sees the last-run status, but no History, Preview, totals or counts", async () => {
    serve([enabled()], STATUS);
    const user = userEvent.setup();
    render(<AutomationPage />);
    expect(await screen.findByRole("heading", { name: "Probation ending reminder" })).toBeInTheDocument();
    expect(screen.getByText("Done")).toBeInTheDocument(); // the status
    expect(screen.queryByText(/Nobody needed a note|notified|checked/)).not.toBeInTheDocument(); // no counts
    expect(screen.queryByRole("tab", { name: "History" })).not.toBeInTheDocument();
    expect(screen.queryByText(/people? handled/)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "View settings" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).queryByRole("button", { name: "Preview" })).not.toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it("is told to ask an administrator when a rule needs attention", async () => {
    serve([enabled()], { ...STATUS, rules_needing_attention: ["PROBATION_ENDING"] });
    render(<AutomationPage />);
    expect(await screen.findByText(/did not run or finish cleanly/)).toHaveTextContent("Ask a company administrator");
    expect(screen.queryByText(/Open History/)).not.toBeInTheDocument();
  });
});

describe("a branch-limited HR administrator or branch manager (no run information)", () => {
  beforeEach(() => can.mockReturnValue(false));
  const NONE: AutomationStats = { days: 30, by_status: {}, rules_needing_attention: [], visibility: "none" };

  it("sees rule settings only: no status, last check, History, Preview or totals", async () => {
    serve([template({ rule: { ...RULE, enabled: true }, last_run: null })], NONE);
    const user = userEvent.setup();
    render(<AutomationPage />);
    expect(await screen.findByRole("heading", { name: "Probation ending reminder" })).toBeInTheDocument();
    expect(screen.getByText("On")).toBeInTheDocument(); // the rule's own setting
    expect(screen.queryByLabelText("Last check")).not.toBeInTheDocument();
    expect(screen.queryByText(/Has not run/)).not.toBeInTheDocument();
    expect(screen.queryByText("Needs attention")).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "History" })).not.toBeInTheDocument();
    expect(screen.queryByText(/people? handled/)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "View settings" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).queryByRole("button", { name: "Preview" })).not.toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });

  it("shows no attention banner even if the server sent a rule code", async () => {
    serve([template({ rule: { ...RULE, enabled: true }, last_run: null })], { ...NONE, rules_needing_attention: ["PROBATION_ENDING"] });
    render(<AutomationPage />);
    await screen.findByRole("heading", { name: "Probation ending reminder" });
    expect(screen.queryByText(/did not run or finish cleanly/)).not.toBeInTheDocument();
  });
});

describe("a rule that cannot run", () => {
  const marker = (skip_reason: string) =>
    template({
      rule: { ...RULE, enabled: true },
      last_run: { status: "SKIPPED", business_date: "2026-11-30", finished_at: null, summary: {}, skip_reason, date_is_utc_detection: false },
    });

  it.each([
    ["unknown_template", /no longer exists in this version/],
    ["invalid_params", /saved settings are no longer valid/],
    ["invalid_configuration", /saved settings are damaged/],
    ["unsupported_template_version", /switched off: review its settings/],
  ])("says why in words when the reason is %s, and asks for attention", async (reason, words) => {
    serve([marker(reason)], { ...STATS, rules_needing_attention: ["PROBATION_ENDING"] });
    render(<AutomationPage />);
    expect(await screen.findByText(words)).toBeInTheDocument();
    expect(screen.getByText("Needs attention")).toBeInTheDocument();
    expect(screen.queryByText("Done")).not.toBeInTheDocument();
    expect(screen.queryByText(/\(UTC\)/)).not.toBeInTheDocument(); // a company business date
  });

  it("does not ask for attention once the API no longer lists the rule (it was corrected)", async () => {
    serve([marker("invalid_params")], STATS);
    render(<AutomationPage />);
    await screen.findByRole("heading", { name: "Probation ending reminder" });
    expect(screen.queryByText("Needs attention")).not.toBeInTheDocument();
  });

  it("marks a rule saved under an older template version as needing review", async () => {
    serve([template({ rule: { ...RULE, enabled: false, outdated: true } })], {
      ...STATS,
      rules_needing_attention: ["PROBATION_ENDING"],
    });
    render(<AutomationPage />);
    expect(await screen.findByText("Needs review")).toBeInTheDocument();
    expect(screen.queryByText("Needs attention")).not.toBeInTheDocument();
  });
});

describe("a company whose time zone is not usable", () => {
  it("shows the reason on the card and asks for attention, never as a success", async () => {
    serve(
      [template({
        rule: { ...RULE, enabled: true },
        last_run: { status: "SKIPPED", business_date: "2026-11-30", finished_at: null, summary: {}, skip_reason: "no_valid_company_timezone", date_is_utc_detection: true },
      })],
      { ...STATS, rules_needing_attention: ["PROBATION_ENDING"] },
    );
    render(<AutomationPage />);
    expect(await screen.findByText(/time zone is missing or not valid/)).toBeInTheDocument();
    expect(screen.getByText("Needs attention")).toBeInTheDocument();
    expect(screen.queryByText("Done")).not.toBeInTheDocument();
    // The date is the UTC day it was noticed, never presented as the company's business date.
    expect(screen.getByLabelText("Last check")).toHaveTextContent(/Noticed .*\(UTC\)/);
    expect(screen.queryByText(/Last check 30/)).not.toBeInTheDocument();
  });
});

describe("history", () => {
  const row = (over: Partial<AutomationExecution> = {}): AutomationExecution => ({
    id: "x1",
    template_code: "PROBATION_ENDING",
    subject_type: "EMPLOYEE",
    subject_id: "e1",
    subject_name: "Sam Soon",
    business_date: "2026-11-30",
    status: "FAILED",
    attempt: 2,
    skip_reason: null,
    failure_code: "delivery_incomplete",
    trace: {},
    started_at: null,
    finished_at: null,
    created_at: "2026-11-30T10:00:00Z",
    date_is_utc_detection: false,
    ...over,
  });
  const pagination = { page: 1, per_page: 20, total: 3, total_pages: 1, next_cursor: null };

  async function openHistory(rows: AutomationExecution[]) {
    serve([template()]);
    getList.mockResolvedValue({ data: rows, pagination, meta: { request_id: "r" } });
    const user = userEvent.setup();
    render(<AutomationPage />);
    await user.click(await screen.findByRole("tab", { name: "History" }));
    return user;
  }

  it("lists who was told, with the outcome in words and the reason when it failed", async () => {
    await openHistory([row(), row({ id: "x2", subject_name: "Ann Able", status: "SUCCEEDED", failure_code: null, attempt: 1 })]);
    expect(await screen.findByText("Sam Soon")).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(within(table).getByText("Failed")).toBeInTheDocument();
    expect(within(table).getByText(/notification could not be created/i)).toBeInTheDocument();
    expect(screen.getByText(/2 tries/)).toBeInTheDocument();
    expect(getList).toHaveBeenCalledWith(
      "/automation/executions",
      expect.objectContaining({ page: 1, per_page: 20, kind: "subject" }),
    );
  });

  it("retries only a failed or abandoned person, and reports what happened", async () => {
    post.mockResolvedValue(row({ status: "SUCCEEDED" }));
    const user = await openHistory([row(), row({ id: "x2", subject_name: "Ann Able", status: "SUCCEEDED", failure_code: null })]);
    await screen.findByText("Sam Soon");
    expect(screen.getAllByRole("button", { name: /^Retry/ })).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Retry Sam Soon" }));
    // Nothing is sent until the person confirms.
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/never sent twice/i)).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
    await user.click(within(dialog).getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/automation/executions/x1/retry"));
    expect(await screen.findByText(/the notification was sent/i)).toBeInTheDocument();
  });

  it("does nothing when the retry confirmation is cancelled", async () => {
    const user = await openHistory([row()]);
    await user.click(await screen.findByRole("button", { name: "Retry Sam Soon" }));
    await user.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Cancel" }));
    expect(post).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("filters by a range of dates and can clear it, from page one each time", async () => {
    const user = await openHistory([row()]);
    await screen.findByText("Sam Soon");
    await user.type(screen.getByLabelText("From"), "2026-11-01");
    await waitFor(() =>
      expect(getList).toHaveBeenLastCalledWith(
        "/automation/executions",
        expect.objectContaining({ page: 1, date_from: "2026-11-01", date_to: undefined }),
      ),
    );
    await user.type(screen.getByLabelText("To"), "2026-11-30");
    await waitFor(() =>
      expect(getList).toHaveBeenLastCalledWith(
        "/automation/executions",
        expect.objectContaining({ date_from: "2026-11-01", date_to: "2026-11-30" }),
      ),
    );
    await user.click(screen.getByRole("button", { name: "Clear dates" }));
    await waitFor(() =>
      expect(getList).toHaveBeenLastCalledWith(
        "/automation/executions",
        expect.objectContaining({ date_from: undefined, date_to: undefined }),
      ),
    );
  });

  it("keeps a wide table reachable by keyboard on a narrow screen", async () => {
    await openHistory([row()]);
    const region = await screen.findByRole("region", { name: "Automation history" });
    expect(region).toHaveAttribute("tabindex", "0");
    expect(region.className).toMatch(/overflow-x-auto/);
    expect(within(region).getByRole("table")).toBeInTheDocument();
  });

  it("explains a refused retry", async () => {
    const user = await openHistory([row()]);
    post.mockRejectedValue(new ApiError({ status: 409, code: "NOT_RETRYABLE_NOT_FAILED", message: "This run cannot be retried" }));
    await user.click(await screen.findByRole("button", { name: "Retry Sam Soon" }));
    await user.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("This run cannot be retried")).toBeInTheDocument();
  });

  it("explains a skipped daily check caused by the company's time zone", async () => {
    await openHistory([
      row({
        subject_type: "RULE",
        subject_id: null,
        subject_name: null,
        status: "SKIPPED",
        failure_code: null,
        skip_reason: "no_valid_company_timezone",
        date_is_utc_detection: true,
      }),
    ]);
    expect(await screen.findByText(/time zone is missing or not valid/)).toBeInTheDocument();
    expect(within(screen.getByRole("table")).getByText("Skipped")).toBeInTheDocument();
    expect(within(screen.getByRole("table")).getByText(/Noticed .*\(UTC\)/)).toBeInTheDocument();
  });

  it("offers no retry to someone who cannot manage", async () => {
    can.mockReturnValue(false);
    await openHistory([row()]);
    await screen.findByText("Sam Soon");
    expect(screen.queryByRole("button", { name: /retry/i })).not.toBeInTheDocument();
  });

  it("goes back to the first page when a filter changes", async () => {
    const user = await openHistory([row()]);
    await screen.findByText("Sam Soon");
    await user.selectOptions(screen.getByLabelText("Outcome"), "FAILED");
    await waitFor(() =>
      expect(getList).toHaveBeenLastCalledWith(
        "/automation/executions",
        expect.objectContaining({ page: 1, status: "FAILED" }),
      ),
    );
    await user.selectOptions(screen.getByLabelText("Show"), "sweep");
    await waitFor(() =>
      expect(getList).toHaveBeenLastCalledWith("/automation/executions", expect.objectContaining({ kind: "sweep" })),
    );
  });

  it("describes a daily check in plain words", async () => {
    await openHistory([
      row({ id: "c1", subject_type: "RULE", subject_id: null, subject_name: null, status: "SUCCEEDED", failure_code: null, attempt: 1, trace: { subjects: 5, succeeded: 5 } }),
    ]);
    expect(await screen.findByText("Daily check")).toBeInTheDocument();
    expect(screen.getByText("5 checked, 5 notified.")).toBeInTheDocument();
  });

  it("shows an empty history kindly", async () => {
    await openHistory([]);
    expect(await screen.findByText("Nothing here yet")).toBeInTheDocument();
  });
});
