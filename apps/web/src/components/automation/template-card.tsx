"use client";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { CompanyDate } from "@/components/common/company-date";
import { RunStatusBadge } from "@/components/automation/run-status-badge";
import { isContinuing, lastRunSummary } from "@/lib/automation/labels";
import type { AutomationTemplate } from "@/lib/automation/types";

interface TemplateCardProps {
  template: AutomationTemplate;
  canManage: boolean;
  busy: boolean;
  /** False for a caller who may not see any run status (branch-limited HR, branch managers). */
  showRunStatus?: boolean;
  /** The API lists this automation as needing attention (a failed or unfinished check, a rule that
   * could not run, or settings that need review). */
  attention?: boolean;
  onOpen: () => void;
  onTurnOn: () => void;
  onTurnOff: () => void;
}

/** One automation in the library: what it does, whether it is on, and what it last did. */
export function TemplateCard({ template, canManage, busy, showRunStatus = true, attention = false, onOpen, onTurnOn, onTurnOff }: TemplateCardProps) {
  const { rule, last_run: run } = template;
  const state = !rule ? "Not set up" : rule.enabled ? "On" : "Off";
  const tone = !rule ? "secondary" : rule.enabled ? "success" : "outline";
  const headingId = `automation-${template.code}`;
  return (
    <Card aria-labelledby={headingId}>
      <CardContent className="flex h-full flex-col gap-3 p-5">
        <div className="flex flex-wrap items-center gap-2">
          <h3 id={headingId} className="text-base font-semibold text-foreground">
            {template.title}
          </h3>
          <Badge variant={tone}>{state}</Badge>
          {rule?.outdated ? <Badge variant="warning">Needs review</Badge> : null}
          {showRunStatus && attention && !rule?.outdated ? <Badge variant="warning">Needs attention</Badge> : null}
        </div>
        <p className="text-xs uppercase tracking-wide text-foreground-muted">{template.category}</p>
        <p className="text-sm text-foreground-secondary">{template.description}</p>
        {showRunStatus ? (
          <div className="text-sm text-foreground-secondary" aria-label="Last check">
            {run ? (
              <p className="flex flex-wrap items-center gap-2">
                <span>
                  {run.date_is_utc_detection ? "Noticed" : "Last check"} <CompanyDate value={run.business_date} />
                  {run.date_is_utc_detection ? " (UTC)" : ""}:
                </span>
                <RunStatusBadge status={run.status} inProgress={isContinuing(run.status, run.summary)} />
                <span>{lastRunSummary(run)}</span>
              </p>
            ) : (
              <p>{rule?.enabled ? "Has not run yet." : "Has not run."}</p>
            )}
          </div>
        ) : null}
        <div className="mt-auto flex flex-wrap items-center gap-2 pt-1">
          <Button type="button" variant="outline" size="sm" onClick={onOpen} disabled={busy}>
            {canManage ? (rule ? "Edit settings" : "Set up") : "View settings"}
          </Button>
          {canManage && rule ? (
            rule.enabled ? (
              <Button type="button" variant="outline" size="sm" onClick={onTurnOff} disabled={busy}>
                Turn off
              </Button>
            ) : (
              <Button type="button" size="sm" onClick={onTurnOn} disabled={busy}>
                Turn on
              </Button>
            )
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}
