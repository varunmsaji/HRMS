"use client";

import { ScanFace } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { EmptyState } from "@/components/common/empty-state";
import { ErrorState } from "@/components/common/error-state";
import { LoadingState } from "@/components/common/loading-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api/client";
import { describeApiError } from "@/lib/api/errors";
import { FACE_SCANS_PATH, describeScanPhoto, faceScanResult, photoFailed } from "@/lib/attendance/face-scans";
import { formatDateTime } from "@/lib/attendance/format";
import type { FaceScan } from "@/lib/attendance/types";

const PAGE_SIZE = 25;

interface FaceScanLogProps {
  timezone: string;
  /** Limit to one employee. Omit for everyone the viewer can see. */
  employeeId?: string;
  /** Company-local dates (YYYY-MM-DD) of the scans. */
  dateFrom?: string;
  dateTo?: string;
  /** Name the employee on each line; off when the page is already about one. */
  showEmployee?: boolean;
  /** Also list the scans that passed. */
  includePassed?: boolean;
}

function badgeVariant(scan: FaceScan): "success" | "info" | "danger" | "warning" {
  if (scan.result === "MATCHED") return "success";
  if (scan.service_problem) return "info";
  return scan.result === "SPOOF_SUSPECTED" || scan.result === "CAPTURE_REPLAYED" ? "danger" : "warning";
}

/** Refused face punches and why, for HR (`ATTENDANCE.FACE_ENROLLMENT_MANAGE`; the server enforces
 * it and the viewer's scope). Results and scores only: photos of a punch are never kept. */
export function FaceScanLog({
  timezone,
  employeeId,
  dateFrom,
  dateTo,
  showEmployee = false,
  includePassed = false,
}: FaceScanLogProps) {
  // Each result is stored with the request it answers, so a changed filter reads as "loading".
  const [loaded, setLoaded] = useState<{ key: string; items: FaceScan[]; page: number; total: number } | null>(null);
  const [failed, setFailed] = useState<{ key: string; message: string } | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const requestKey = JSON.stringify([employeeId, dateFrom, dateTo, includePassed, attempt]);

  const fetchPage = useCallback(
    (page: number) =>
      apiClient.getList<FaceScan>(FACE_SCANS_PATH, {
        page,
        per_page: PAGE_SIZE,
        employee_id: employeeId,
        date_from: dateFrom,
        date_to: dateTo,
        outcome: includePassed ? "ALL" : "FAILED",
      }),
    [employeeId, dateFrom, dateTo, includePassed],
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
    // Not worked out from the item count: that falls short once a repeated scan is dropped.
    const page = loaded.page + 1;
    setLoadingMore(true);
    setFailed(null);
    try {
      const res = await fetchPage(page);
      // A scan made since the first page shifts the pages by one; never show the same one twice.
      const seen = new Set(items.map((s) => s.id));
      const more = res.data.filter((s) => !seen.has(s.id));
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
  if (items === null) return <LoadingState label="Loading face scans…" />;
  if (items.length === 0) {
    return (
      <EmptyState
        icon={ScanFace}
        title={includePassed ? "No face scans." : "No failed face scans."}
        description="Try a wider date range if you expected to see some."
      />
    );
  }

  return (
    <div className="space-y-3">
      <ol className="divide-y divide-border rounded-md border border-border">
        {items.map((scan) => {
          const { label, help } = faceScanResult(scan);
          return (
            <li key={scan.id} className="space-y-1 px-4 py-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={badgeVariant(scan)}>{label}</Badge>
                {showEmployee ? (
                  // The profile's Attendance tab: it also has the card for enrolling the face again.
                  <Link
                    href={`/app/employees/${scan.employee_id}?tab=attendance`}
                    className="text-sm font-medium text-foreground hover:underline"
                  >
                    {scan.employee_name}
                  </Link>
                ) : null}
                {scan.direction ? (
                  <span className="text-xs text-foreground-secondary">{scan.direction === "IN" ? "Punch in" : "Punch out"}</span>
                ) : null}
                <span className="ml-auto text-xs tabular-nums text-foreground-muted">
                  {formatDateTime(scan.scanned_at, timezone)}
                </span>
              </div>
              <p className="text-xs text-foreground-secondary">{help}</p>
              {scan.photos.length > 0 ? (
                <ul aria-label="Photos in this scan" className="text-xs tabular-nums">
                  {scan.photos.map((photo) => (
                    <li key={photo.number} className={photoFailed(photo) ? "font-medium text-foreground" : "text-foreground-muted"}>
                      {describeScanPhoto(photo)}
                    </li>
                  ))}
                </ul>
              ) : null}
            </li>
          );
        })}
      </ol>
      {error ? <p role="alert" className="text-xs text-danger">{error}</p> : null}
      <div className="flex items-center justify-between text-xs text-foreground-muted">
        <span>{`Showing ${items.length} of ${total}`}</span>
        {(loaded?.page ?? 1) * PAGE_SIZE < total ? (
          <Button type="button" size="sm" variant="outline" onClick={() => void loadMore()} disabled={loadingMore}>
            {loadingMore ? "Loading…" : "Load more"}
          </Button>
        ) : null}
      </div>
    </div>
  );
}
