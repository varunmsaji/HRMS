"use client";

import { Mail } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { EnableDialog } from "@/components/automation/enable-dialog";
import { HistoryPanel } from "@/components/automation/history-panel";
import { RuleDialog } from "@/components/automation/rule-dialog";
import { TemplateCard } from "@/components/automation/template-card";
import { ErrorState } from "@/components/common/error-state";
import { LoadingState } from "@/components/common/loading-state";
import { PageHeader } from "@/components/common/page-header";
import { TabBar } from "@/components/ui/tab-bar";
import { apiClient } from "@/lib/api/client";
import { describeApiError, isApiError } from "@/lib/api/errors";
import { needsAttention, STATUS_LABEL } from "@/lib/automation/labels";
import {
  AUTOMATION_MANAGE,
  AUTOMATION_PATH,
  type AutomationRule,
  type AutomationStats,
  type AutomationTemplate,
  type RunStatus,
} from "@/lib/automation/types";
import { usePermissions } from "@/lib/auth/use-permissions";

type Tab = "library" | "history";
const TABS = [
  { key: "library", label: "Automations" },
  { key: "history", label: "History" },
] as const;

/** The Automation Centre: which reminders a company has switched on, and what they did.
 *
 * Every automation here only sends notifications. None of them approves, rejects, confirms or
 * changes anything: those stay with people. The API decides who may change settings
 * (`AUTOMATION.MANAGE`); someone who may only look sees the same screen without the buttons. */
export default function AutomationPage() {
  const { can } = usePermissions();
  const canManage = can(AUTOMATION_MANAGE);
  const [tab, setTab] = useState<Tab>("library");
  const [templates, setTemplates] = useState<AutomationTemplate[] | null>(null);
  const [stats, setStats] = useState<AutomationStats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [editing, setEditing] = useState<string | null>(null);
  const [enabling, setEnabling] = useState<string | null>(null);
  const [busyCode, setBusyCode] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      apiClient.get<AutomationTemplate[]>(`${AUTOMATION_PATH}/templates`),
      apiClient.get<AutomationStats>(`${AUTOMATION_PATH}/stats`),
    ])
      .then(([list, summary]) => {
        if (cancelled) return;
        setTemplates(list);
        setStats(summary);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(describeApiError(err));
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  async function turnOff(template: AutomationTemplate) {
    if (!template.rule) return;
    setBusyCode(template.code);
    setActionError(null);
    setNotice(null);
    try {
      await apiClient.post<AutomationRule>(`${AUTOMATION_PATH}/rules/${template.code}/disable`, undefined, {
        ifMatch: String(template.rule.version),
      });
      setNotice(`“${template.title}” is off. It will not send anything until you turn it back on.`);
    } catch (err) {
      setActionError(
        isApiError(err) && err.code === "VERSION_CONFLICT"
          ? "Someone else changed this automation. The latest settings have been loaded; please try again."
          : describeApiError(err),
      );
    } finally {
      setBusyCode(null);
      reload();
    }
  }

  const editingTemplate = templates?.find((t) => t.code === editing) ?? null;
  const enablingTemplate = templates?.find((t) => t.code === enabling) ?? null;
  const timezone = templates?.[0]?.company_timezone ?? "UTC";
  // What the API withholds is not offered: History, Preview and totals unless `full`, and no run
  // status at all when `none` (branch-limited HR, branch managers).
  const canSeeDetails = stats ? stats.visibility === "full" : true;
  const canSeeStatus = stats ? stats.visibility !== "none" : true;
  const attention = (stats?.rules_needing_attention ?? []).map(
    (code) => templates?.find((t) => t.code === code)?.title ?? code,
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Automation Centre"
        description="Reminders that run on their own so nothing is missed. They only send notifications: approving, confirming and changing records always stay with people."
        actions={
          <Link
            href="/app/attendance-digests"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
          >
            <Mail className="h-4 w-4" aria-hidden="true" />
            Attendance emails
          </Link>
        }
      />

      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : templates === null ? (
        <LoadingState />
      ) : (
        <>
          {canSeeStatus && attention.length > 0 ? (
            <div role="alert" className="rounded-md border border-warning-border bg-warning-subtle px-3 py-2 text-sm text-foreground">
              Needs attention: the latest daily check for {attention.join(", ")} did not run or finish cleanly.{" "}
              {canSeeDetails ? "Open History to see what happened." : "Ask a company administrator to take a look."}
            </div>
          ) : null}
          {stats && canSeeDetails ? <StatsStrip stats={stats} /> : null}

          {canSeeDetails ? (
            <TabBar tabs={TABS} value={tab} onChange={setTab} label="Automation sections" />
          ) : null}

          {notice ? (
            <p role="status" className="text-sm text-success">
              {notice}
            </p>
          ) : null}
          {actionError ? (
            <p role="alert" className="text-sm text-danger">
              {actionError}
            </p>
          ) : null}

          {tab === "library" || !canSeeDetails ? (
            <div className="grid gap-4 md:grid-cols-2">
              {templates.map((template) => (
                <TemplateCard
                  key={template.code}
                  template={template}
                  canManage={canManage}
                  busy={busyCode === template.code}
                  showRunStatus={canSeeStatus}
                  attention={stats?.rules_needing_attention.includes(template.code) ?? false}
                  onOpen={() => {
                    setNotice(null);
                    setEditing(template.code);
                  }}
                  onTurnOn={() => {
                    setNotice(null);
                    setEnabling(template.code);
                  }}
                  onTurnOff={() => void turnOff(template)}
                />
              ))}
            </div>
          ) : (
            <HistoryPanel templates={templates} canManage={canManage} timezone={timezone} onChanged={reload} />
          )}
        </>
      )}

      {editingTemplate ? (
        <RuleDialog
          key={`${editingTemplate.code}-${editingTemplate.rule?.version ?? 0}`}
          template={editingTemplate}
          canManage={canManage}
          canPreview={canSeeDetails}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setNotice(
              `Saved “${editingTemplate.title}”. ${editingTemplate.rule?.enabled ? "The new settings apply from the next check." : "It is off until you turn it on."}`,
            );
            setEditing(null);
            reload();
          }}
          onStale={reload}
        />
      ) : null}

      {enablingTemplate ? (
        <EnableDialog
          template={enablingTemplate}
          onClose={() => setEnabling(null)}
          onEnabled={() => {
            setNotice(`“${enablingTemplate.title}” is on. It will run at its next check after the set time.`);
            setEnabling(null);
            reload();
          }}
          onStale={reload}
        />
      ) : null}
    </div>
  );
}

function StatsStrip({ stats }: { stats: AutomationStats }) {
  const order: RunStatus[] = ["SUCCEEDED", "PARTIAL", "FAILED", "DEAD", "SKIPPED"];
  const total = order.reduce((sum, s) => sum + (stats.by_status[s] ?? 0), 0);
  return (
    <section aria-label={`Last ${stats.days} days`} className="flex flex-wrap gap-x-6 gap-y-1 text-sm text-foreground-secondary">
      <span>
        Last {stats.days} days: <strong className="text-foreground">{total}</strong> {total === 1 ? "person" : "people"} handled
      </span>
      {order
        .filter((s) => (stats.by_status[s] ?? 0) > 0 && s !== "SUCCEEDED")
        .map((s) => (
          <span key={s} className={needsAttention(s) ? "text-danger" : undefined}>
            {STATUS_LABEL[s]}: <strong>{stats.by_status[s]}</strong>
          </span>
        ))}
    </section>
  );
}
