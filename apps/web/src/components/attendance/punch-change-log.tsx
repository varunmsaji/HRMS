"use client";

import { History } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { EmptyState } from "@/components/common/empty-state";
import { ErrorState } from "@/components/common/error-state";
import { LoadingState } from "@/components/common/loading-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import { describeApiError } from "@/lib/api/errors";
import { formatDateTime } from "@/lib/attendance/format";
import {
  PUNCH_CHANGES_PATH,
  changeKindLabel,
  describePunchChange,
  describeRegularizationHandoff,
} from "@/lib/attendance/punch-changes";
import type { PunchChange } from "@/lib/attendance/types";

const PAGE_SIZE = 25;
/** A single day has a handful of changes; take them all in one request. */
const MAX_PAGE_SIZE = 100;

interface PunchChangeLogProps {
  timezone: string;
  /** Limit to one employee. Omit for everyone the viewer's attendance scope can see. */
  employeeId?: string;
  /** Company-local dates (YYYY-MM-DD) of the *punches* that were changed — not of the change. */
  dateFrom?: string;
  dateTo?: string;
  /** Name the employee on each line (company-wide view); off when the page is already about one. */
  showEmployee?: boolean;
  /** Keep only changes to these punches (a day's own punches, so an overnight shift's next-morning
   * punch-out is included and a neighbouring day's changes are not). Omit to show all. */
  onlyPunchIds?: ReadonlySet<string> | null;
  /** Bump to reload after the screen records a punch itself. */
  refreshKey?: number;
}

function changeKey(change: PunchChange): string {
  return `${change.kind}-${change.id}`;
}

/** The attendance change log: every punch a person added, corrected or dismissed by hand — who,
 * when, and the reason they gave. History only: nothing here can be edited or removed. The API
 * limits it to the viewer's attendance scope, so an employee sees changes to their own days. */
export function PunchChangeLog({
  timezone,
  employeeId,
  dateFrom,
  dateTo,
  showEmployee = false,
  onlyPunchIds = null,
  refreshKey = 0,
}: PunchChangeLogProps) {
  // Each result is stored with the request it answers, so a changed filter reads as "loading"
  // without resetting state inside the effect.
  const [loaded, setLoaded] = useState<{ key: string; items: PunchChange[]; page: number; total: number } | null>(null);
  const [failed, setFailed] = useState<{ key: string; message: string } | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const requestKey = JSON.stringify([employeeId, dateFrom, dateTo, Boolean(onlyPunchIds), attempt, refreshKey]);

  const fetchPage = useCallback(
    (page: number) =>
      apiClient.getList<PunchChange>(PUNCH_CHANGES_PATH, {
        page,
        per_page: onlyPunchIds ? MAX_PAGE_SIZE : PAGE_SIZE,
        employee_id: employeeId,
        date_from: dateFrom,
        date_to: dateTo,
      }),
    [employeeId, dateFrom, dateTo, onlyPunchIds],
  );

  useEffect(() => {
    let cancelled = false;
    fetchPage(1)
      .then((res) => {
        if (!cancelled) setLoaded({ key: requestKey, items: res.data, page: 1, total: res.pagination?.total ?? res.data.length });
      })
      .catch((err: unknown) => {
        if (!cancelled) setFailed({ key: requestKey, message: describeApiError(err) });
      });
    return () => {
      cancelled = true;
    };
  }, [fetchPage, requestKey]);

  const items = loaded && loaded.key === requestKey ? loaded.items : null;
  const total = loaded?.total ?? 0;
  const error = failed && failed.key === requestKey ? failed.message : null;

  async function loadMore() {
    if (!items || !loaded) return;
    // Not worked out from the item count: that falls short once a repeated change is dropped.
    const page = loaded.page + 1;
    setLoadingMore(true);
    try {
      const res = await fetchPage(page);
      // A change made since the first page shifts the pages by one; never show the same one twice.
      const seen = new Set(items.map(changeKey));
      const more = res.data.filter((c) => !seen.has(changeKey(c)));
      // Ignored if the filters changed while this was loading.
      setLoaded((now) =>
        now?.key === requestKey ? { key: requestKey, items: [...items, ...more], page, total: res.pagination?.total ?? total } : now,
      );
    } catch (err) {
      setFailed({ key: requestKey, message: describeApiError(err) });
    } finally {
      setLoadingMore(false);
    }
  }

  if (error && !items) return <ErrorState message={error} onRetry={() => setAttempt((n) => n + 1)} />;
  if (items === null) return <LoadingState label="Loading change history…" />;
  const shown = onlyPunchIds ? items.filter((c) => onlyPunchIds.has(c.punch_id)) : items;
  if (shown.length === 0) {
    return (
      <EmptyState
        icon={History}
        title="No manual changes."
        description="Punches added, corrected or dismissed by HR or a manager will be listed here, with who did it and why."
      />
    );
  }

  return (
    <div className="space-y-3">
      <ol className="divide-y divide-border rounded-md border border-border">
        {shown.map((change) => {
          const handoff = describeRegularizationHandoff(change);
          return (
            <li key={changeKey(change)} className="space-y-1 px-4 py-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={change.kind === "ADDED" ? "info" : "warning"}>{changeKindLabel(change.kind)}</Badge>
                {showEmployee && change.employee_name ? (
                  <Link
                    href={`/app/attendance/employee/${change.employee_id}`}
                    className="text-sm font-medium text-foreground hover:underline"
                  >
                    {change.employee_name}
                  </Link>
                ) : null}
                <span className="ml-auto text-xs tabular-nums text-foreground-muted">
                  {formatDateTime(change.changed_at, timezone)}
                </span>
              </div>
              <p className="text-sm text-foreground">{describePunchChange(change, timezone)}</p>
              {handoff ? <p className="text-xs text-foreground-secondary">{handoff}</p> : null}
              <p className="text-xs text-foreground-secondary">
                Reason: {change.reason ? change.reason : <span className="text-foreground-muted">none given</span>}
              </p>
            </li>
          );
        })}
      </ol>
      <div className="flex items-center justify-between text-xs text-foreground-muted">
        <span>{onlyPunchIds ? `${shown.length} change${shown.length === 1 ? "" : "s"}` : `Showing ${items.length} of ${total}`}</span>
        {!onlyPunchIds && (loaded?.page ?? 1) * PAGE_SIZE < total ? (
          <Button type="button" size="sm" variant="outline" onClick={() => void loadMore()} disabled={loadingMore}>
            {loadingMore ? "Loading…" : "Load more"}
          </Button>
        ) : !onlyPunchIds && items.length < total ? (
          // Every page is loaded, so what is missing was added at the top since: start again from there.
          <Button type="button" size="sm" variant="outline" onClick={() => setAttempt((n) => n + 1)}>
            Show newer changes
          </Button>
        ) : null}
      </div>
    </div>
  );
}
