"use client";

import { useCallback, useEffect, useState } from "react";

import { RunStatusBadge } from "@/components/automation/run-status-badge";
import { CompanyDate } from "@/components/common/company-date";
import { EmptyState } from "@/components/common/empty-state";
import { ErrorState } from "@/components/common/error-state";
import { LoadingState } from "@/components/common/loading-state";
import { PaginationControls } from "@/components/common/pagination-controls";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import {
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { apiClient } from "@/lib/api/client";
import { describeApiError } from "@/lib/api/errors";
import type { PaginationMeta } from "@/lib/api/types";
import { formatDateTime } from "@/lib/attendance/format";
import { reasonLabel, STATUS_LABEL, subjectLabel } from "@/lib/automation/labels";
import {
  AUTOMATION_PATH,
  type AutomationExecution,
  type AutomationTemplate,
  type RunStatus,
} from "@/lib/automation/types";

const PAGE_SIZE = 20;
type Kind = "subject" | "sweep" | "all";

/** What the automations did: one row per person told, or one per daily check. */
export function HistoryPanel({
  templates,
  canManage,
  timezone,
  onChanged,
}: {
  templates: AutomationTemplate[];
  canManage: boolean;
  timezone: string;
  /** Called after a retry, so the summary figures above can refresh. */
  onChanged: () => void;
}) {
  const [kind, setKind] = useState<Kind>("subject");
  const [code, setCode] = useState("");
  const [status, setStatus] = useState<RunStatus | "">("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [confirming, setConfirming] = useState<AutomationExecution | null>(null);
  const [page, setPage] = useState(1);
  const [rows, setRows] = useState<AutomationExecution[] | null>(null);
  const [pagination, setPagination] = useState<PaginationMeta | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    apiClient
      .getList<AutomationExecution>(`${AUTOMATION_PATH}/executions`, {
        page,
        per_page: PAGE_SIZE,
        template_code: code || undefined,
        status: status || undefined,
        kind: kind === "all" ? undefined : kind,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      })
      .then((envelope) => {
        if (cancelled) return;
        setRows(envelope.data);
        setPagination(envelope.pagination ?? null);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(describeApiError(err));
      });
    return () => {
      cancelled = true;
    };
  }, [kind, code, status, dateFrom, dateTo, page, attempt]);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);

  function filter<T>(setter: (value: T) => void) {
    return (value: T) => {
      setter(value);
      setPage(1);
      setRows(null);
    };
  }

  async function retry(row: AutomationExecution) {
    setConfirming(null);
    setRetrying(row.id);
    setNotice(null);
    try {
      const updated = await apiClient.post<AutomationExecution>(
        `${AUTOMATION_PATH}/executions/${row.id}/retry`,
      );
      setNotice({
        tone: updated.status === "SUCCEEDED" ? "ok" : "bad",
        text:
          updated.status === "SUCCEEDED"
            ? "Retried: the notification was sent."
            : `Retried: ${STATUS_LABEL[updated.status].toLowerCase()}.`,
      });
      reload();
      onChanged();
    } catch (err) {
      setNotice({ tone: "bad", text: describeApiError(err) });
    } finally {
      setRetrying(null);
    }
  }

  const titleOf = (c: string) => templates.find((t) => t.code === c)?.title ?? c;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3" role="group" aria-label="Filter the history">
        <label className="space-y-1 text-xs font-medium text-foreground-secondary">
          Show
          <NativeSelect value={kind} onChange={(e) => filter<Kind>(setKind)(e.target.value as Kind)}>
            <option value="subject">Each person told</option>
            <option value="sweep">Daily checks</option>
            <option value="all">Everything</option>
          </NativeSelect>
        </label>
        <label className="space-y-1 text-xs font-medium text-foreground-secondary">
          Automation
          <NativeSelect value={code} onChange={(e) => filter<string>(setCode)(e.target.value)}>
            <option value="">All automations</option>
            {templates.map((t) => (
              <option key={t.code} value={t.code}>
                {t.title}
              </option>
            ))}
          </NativeSelect>
        </label>
        <label className="space-y-1 text-xs font-medium text-foreground-secondary">
          Outcome
          <NativeSelect
            value={status}
            onChange={(e) => filter<RunStatus | "">(setStatus)(e.target.value as RunStatus | "")}
          >
            <option value="">Any outcome</option>
            {(["SUCCEEDED", "PARTIAL", "FAILED", "DEAD", "SKIPPED"] as RunStatus[]).map((s) => (
              <option key={s} value={s}>
                {STATUS_LABEL[s]}
              </option>
            ))}
          </NativeSelect>
        </label>
      </div>

      <div className="flex flex-wrap items-end gap-3" role="group" aria-label="Filter by date">
        <label className="space-y-1 text-xs font-medium text-foreground-secondary">
          From
          <Input
            type="date"
            value={dateFrom}
            max={dateTo || undefined}
            onChange={(e) => filter<string>(setDateFrom)(e.target.value)}
          />
        </label>
        <label className="space-y-1 text-xs font-medium text-foreground-secondary">
          To
          <Input
            type="date"
            value={dateTo}
            min={dateFrom || undefined}
            onChange={(e) => filter<string>(setDateTo)(e.target.value)}
          />
        </label>
        {dateFrom || dateTo ? (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              setDateFrom("");
              setDateTo("");
              setPage(1);
              setRows(null);
            }}
          >
            Clear dates
          </Button>
        ) : null}
      </div>

      {notice ? (
        <p role={notice.tone === "bad" ? "alert" : "status"} className={notice.tone === "bad" ? "text-sm text-danger" : "text-sm text-success"}>
          {notice.text}
        </p>
      ) : null}

      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : rows === null ? (
        <LoadingState />
      ) : rows.length === 0 ? (
        <EmptyState
          title="Nothing here yet"
          description="Once an automation is on and its time has passed, each daily check and each person told will be listed here."
        />
      ) : (
        <TableContainer>
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Automation history">
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>When</TableHead>
                <TableHead>Automation</TableHead>
                <TableHead>Who</TableHead>
                <TableHead>Outcome</TableHead>
                <TableHead>Details</TableHead>
                {canManage ? <TableHead align="right">Actions</TableHead> : null}
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((row) => {
                const isCheck = row.subject_type === "RULE";
                const detail = reasonLabel(row.failure_code ?? row.skip_reason);
                const canRetry = canManage && !isCheck && (row.status === "FAILED" || row.status === "DEAD");
                return (
                  <TableRow key={row.id}>
                    <TableCell className="whitespace-nowrap text-xs">
                      <div className="font-medium text-foreground">
                        {row.date_is_utc_detection ? "Noticed " : null}
                        <CompanyDate value={row.business_date} />
                        {row.date_is_utc_detection ? " (UTC)" : null}
                      </div>
                      <div className="text-foreground-muted">{formatDateTime(row.created_at, timezone)}</div>
                    </TableCell>
                    <TableCell className="text-sm">{titleOf(row.template_code)}</TableCell>
                    <TableCell className="text-sm">
                      {isCheck ? (
                        <span className="text-foreground-secondary">{subjectLabel("RULE")}</span>
                      ) : row.subject_name ? (
                        row.subject_name
                      ) : (
                        subjectLabel(row.subject_type)
                      )}
                    </TableCell>
                    <TableCell>
                      <RunStatusBadge status={row.status} />
                    </TableCell>
                    <TableCell className="text-xs text-foreground-secondary">
                      {isCheck ? checkDetail(row) : (detail ?? "")}
                      {row.attempt > 1 ? ` (${row.attempt} tries)` : ""}
                    </TableCell>
                    {canManage ? (
                      <TableCell align="right">
                        {canRetry ? (
                          <Button
                            type="button"
                            variant="outline"
                            size="xs"
                            disabled={retrying !== null}
                            onClick={() => setConfirming(row)}
                            aria-label={`Retry ${row.subject_name ?? subjectLabel(row.subject_type)}`}
                          >
                            {retrying === row.id ? "Retrying…" : "Retry"}
                          </Button>
                        ) : null}
                      </TableCell>
                    ) : null}
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
          </div>
          {pagination ? (
            <PaginationControls pagination={pagination} onPageChange={setPage} />
          ) : null}
        </TableContainer>
      )}
      <Dialog open={confirming !== null} onOpenChange={(open) => (!open ? setConfirming(null) : null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Try this notification again?</DialogTitle>
            <DialogDescription>
              {confirming
                ? `${titleOf(confirming.template_code)} for ${confirming.subject_name ?? subjectLabel(confirming.subject_type)}. `
                : ""}
              It is sent once if it still applies. Anything already delivered is never sent twice.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setConfirming(null)}>
              Cancel
            </Button>
            <Button type="button" onClick={() => (confirming ? void retry(confirming) : null)}>
              Retry
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function checkDetail(row: AutomationExecution): string {
  const n = (key: string) => (typeof row.trace[key] === "number" ? (row.trace[key] as number) : 0);
  const reason = reasonLabel(row.failure_code ?? row.skip_reason);
  if (reason) return reason;
  const subjects = n("subjects");
  return subjects === 0 ? "Nobody needed a note." : `${subjects} checked, ${n("succeeded")} notified.`;
}
