import { describe, expect, it } from "vitest";

import {
  isContinuing,
  lastRunSummary,
  needsAttention,
  previewHeadline,
  previewPartialNote,
  reasonLabel,
  sweepDetail,
} from "@/lib/automation/labels";
import type { AutomationExecution, DryRunResult, ExecutionTotals, LastRun } from "@/lib/automation/types";

const run = (over: Partial<LastRun>): LastRun => ({
  status: "PENDING",
  business_date: "2026-11-30",
  finished_at: null,
  summary: {},
  skip_reason: null,
  date_is_utc_detection: false,
  ...over,
});

describe("a daily check that continues over several runs", () => {
  it("is in progress, not a problem", () => {
    expect(isContinuing("PENDING", { phase: "continuing" })).toBe(true);
    expect(needsAttention("PENDING")).toBe(false);
  });

  it("is not in progress when finished, failed or merely waiting", () => {
    expect(isContinuing("SUCCEEDED", { phase: "continuing" })).toBe(false);
    expect(isContinuing("PENDING", {})).toBe(false);
    expect(isContinuing("PENDING", undefined)).toBe(false);
  });

  it("says how far it has got on the template card", () => {
    const text = lastRunSummary(run({ summary: { phase: "continuing", finished: 1200, subjects: 500 } }));
    expect(text).toContain("In progress");
    expect(text).toContain("1200");
  });

  it("explains a check that ran out of day and one that hit its limit", () => {
    expect(reasonLabel("expired_unfinished")).toMatch(/day ended/i);
    expect(reasonLabel("discovery_limit")).toMatch(/more people/i);
    expect(needsAttention("PARTIAL")).toBe(true);
    expect(needsAttention("DEAD")).toBe(true);
  });
});

const totals = (over: Partial<ExecutionTotals>): ExecutionTotals => ({
  succeeded: 0,
  skipped: 0,
  dead: 0,
  failed: 0,
  pending: 0,
  finished: 0,
  ...over,
});

const sweep = (over: Partial<AutomationExecution>): AutomationExecution => ({
  id: "1",
  template_code: "MISSING_PUNCH",
  subject_type: "RULE",
  subject_id: null,
  subject_name: null,
  business_date: "2026-11-30",
  status: "SUCCEEDED",
  attempt: 1,
  skip_reason: null,
  failure_code: null,
  trace: {},
  started_at: null,
  finished_at: null,
  created_at: "2026-11-30T10:00:00Z",
  date_is_utc_detection: false,
  ...over,
});

describe("a daily check's History line reports the whole day, not the last pass", () => {
  it("uses the per-person totals after several passes, not the last pass's own counts", () => {
    const text = sweepDetail(
      sweep({
        trace: { complete: true, discovered: 10, subjects: 10, succeeded: 1 },
        totals: totals({ succeeded: 9, skipped: 1, finished: 10 }),
      }),
    );
    expect(text).toBe("10 found: 9 notified, 1 skipped.");
    expect(text).not.toContain("1 notified");
  });

  it("says how far a continuing check has got and that the remainder is unknown", () => {
    const text = sweepDetail(
      sweep({
        status: "PENDING",
        trace: { phase: "continuing", succeeded: 3 },
        totals: totals({ succeeded: 6, finished: 6 }),
      }),
    );
    expect(text).toContain("6 done so far");
    expect(text).toContain("this run: 3");
    expect(text).toMatch(/not known/);
    expect(text).not.toMatch(/of \d+/);
  });

  it("keeps failures and gave-ups visible and never invents a total it does not have", () => {
    const text = sweepDetail(
      sweep({
        status: "PARTIAL",
        trace: { complete: true, discovered: 5 },
        totals: totals({ succeeded: 3, failed: 1, dead: 1, finished: 4 }),
      }),
    );
    expect(text).toBe("5 found: 3 notified, 1 failed, 1 gave up.");
  });

  it("explains an expired check and how many were done before it stopped", () => {
    const text = sweepDetail(
      sweep({
        status: "PARTIAL",
        failure_code: "expired_unfinished",
        totals: totals({ succeeded: 40, finished: 40 }),
      }),
    );
    expect(text).toMatch(/day ended/i);
    expect(text).toContain("40 were done before it stopped");
  });

  it("accounts for people told on an earlier day, and says so only for a finished scan", () => {
    const weekly = sweep({
      trace: { complete: true, discovered: 10 },
      totals: totals({ succeeded: 3, finished: 3 }),
    });
    expect(sweepDetail(weekly)).toBe("10 found: 3 notified, 7 already done earlier.");
    const inProgress = sweep({
      status: "PENDING",
      trace: { phase: "continuing", discovered: 10 },
      totals: totals({ succeeded: 3, finished: 3 }),
    });
    expect(sweepDetail(inProgress)).not.toMatch(/earlier/);
    const noneEarlier = sweep({
      trace: { complete: true, discovered: 4 },
      totals: totals({ succeeded: 3, failed: 1, finished: 3 }),
    });
    expect(sweepDetail(noneEarlier)).toBe("4 found: 3 notified, 1 failed.");
  });

  it("shows people still waiting for a retry, and never a remaining count it cannot know", () => {
    const text = sweepDetail(
      sweep({
        status: "PARTIAL",
        trace: { complete: true, discovered: 6 },
        totals: totals({ succeeded: 4, failed: 1, pending: 1, finished: 4 }),
      }),
    );
    expect(text).toBe("6 found: 4 notified, 1 failed, 1 waiting.");
    expect(text).not.toMatch(/remain/i);
  });

  it("falls back to the row's own figures when there are no whole-day totals (older rows)", () => {
    expect(sweepDetail(sweep({ trace: { subjects: 5, succeeded: 5 } }))).toBe("5 checked, 5 notified.");
  });

  it("explains a check stopped because its rule was switched off", () => {
    expect(reasonLabel("rule_disabled")).toMatch(/switched off/i);
  });

  it("says nobody needed a note only when a finished scan found nobody", () => {
    expect(sweepDetail(sweep({ trace: { complete: true, discovered: 0 }, totals: totals({}) }))).toBe(
      "Nobody needed a note.",
    );
  });
});

describe("a preview never presents a partial count as a total", () => {
  const preview = (over: Partial<DryRunResult>): DryRunResult => ({
    business_date: "2026-11-30",
    total: 6,
    truncated: true,
    items: [],
    ...over,
  });

  it("states a complete count plainly", () => {
    expect(previewHeadline(preview({ total: 6 }))).toBe("6 notes would be sent today.");
    expect(previewPartialNote(preview({}))).toBe("");
  });

  it("says 'at least' and explains when the preview stopped early", () => {
    const partial = preview({ total_exact: false, stopped_because: "pages" });
    expect(previewHeadline(partial)).toBe("At least 6 notes would be sent today.");
    expect(previewPartialNote(partial)).toMatch(/stopped early/);
    expect(previewPartialNote(partial)).toMatch(/not limited/);
  });

  it("does not say nobody would be told when it simply found nobody before stopping", () => {
    expect(previewHeadline(preview({ total: 0, total_exact: false }))).toBe(
      "Nobody was found before the preview stopped.",
    );
  });
});
