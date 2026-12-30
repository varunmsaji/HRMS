"use client";

import { ScanFace } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { EmptyState } from "@/components/common/empty-state";
import { ErrorState } from "@/components/common/error-state";
import { LoadingState } from "@/components/common/loading-state";
import { useToast } from "@/components/common/toast";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { apiClient } from "@/lib/api/client";
import { describeApiError } from "@/lib/api/errors";
import { formatDateTime } from "@/lib/attendance/format";
import type { FaceBulkOpenResult, FaceRosterEntry, FaceRosterView } from "@/lib/attendance/types";

const ROSTER_PATH = "/attendance/face-enrollment/roster";
const OPEN_PATH = "/attendance/face-enrollment/windows";
/** Also the most people the server opens in one request, so "select all" always fits. */
const PAGE_SIZE = 50;

interface FaceEnrollmentRosterProps {
  view: FaceRosterView;
  timezone: string;
}

/** Why this person is on the list, in a few words. */
function situation(entry: FaceRosterEntry, timezone: string): { label: string; detail: string } {
  if (entry.enrollment_state === "PENDING_APPROVAL") {
    return { label: "Waiting for approval", detail: `Photos sent ${formatDateTime(entry.submitted_at ?? null, timezone)}` };
  }
  const when = formatDateTime(entry.window_expires_at, timezone);
  if (entry.enrollment_state === "ENROLLMENT_AVAILABLE") return { label: "Open", detail: `Closes ${when}` };
  if (!entry.has_login) return { label: "No login yet", detail: "They cannot enroll until they set up their login." };
  if (entry.tries_used_up) return { label: "No tries left", detail: "They used every try before it closed." };
  if (entry.window_expires_at) return { label: "Expired", detail: `Closed ${when}` };
  if (entry.enrollment_state === "REJECTED") return { label: "Rejected", detail: "Their photos were not approved." };
  if (entry.enrollment_state === "REVOKED") return { label: "Revoked", detail: "Their face record was removed." };
  return { label: "Not opened", detail: "Not open now." };
}

const EMPTY: Record<FaceRosterView, { title: string; description: string }> = {
  PENDING_APPROVAL: {
    title: "No photos are waiting for approval.",
    description: "People appear here once they have sent their face photos.",
  },
  NEEDS_OPENING: {
    title: "Nobody is waiting for HR.",
    description: "Everyone has enrolled, is waiting for approval, or can enroll now.",
  },
  OPEN: {
    title: "Nobody has an open enrollment.",
    description: "People appear here while they can enroll and have not done it yet.",
  },
};

/** HR's list of people whose face enrollment is not finished. Photos are approved on the employee's
 * own page, where they are shown; people HR has to open it for can be opened together, everyone ticked. The server decides person by person, so some can open while others are refused;
 * those are named with the reason. */
export function FaceEnrollmentRoster({ view, timezone }: FaceEnrollmentRosterProps) {
  const { toast } = useToast();
  const [page, setPage] = useState(1);
  const [reload, setReload] = useState(0);
  const [loaded, setLoaded] = useState<{ key: string; items: FaceRosterEntry[]; total: number } | null>(null);
  const [failed, setFailed] = useState<{ key: string; message: string } | null>(null);
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());
  const [refused, setRefused] = useState<{ id: string; name: string; message: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const requestKey = `${view}:${page}:${reload}`;

  useEffect(() => {
    let cancelled = false;
    apiClient
      .getList<FaceRosterEntry>(ROSTER_PATH, { view, page, per_page: PAGE_SIZE })
      .then((res) => {
        if (cancelled) return;
        const total = res.pagination?.total ?? res.data.length;
        // Opening everyone on the last page leaves it empty: step back to one that has people.
        if (res.data.length === 0 && page > 1) setPage(Math.max(1, Math.ceil(total / PAGE_SIZE)));
        else setLoaded({ key: requestKey, items: res.data, total });
      })
      .catch((err: unknown) => {
        if (!cancelled) setFailed({ key: requestKey, message: describeApiError(err) });
      });
    return () => {
      cancelled = true;
    };
  }, [view, page, requestKey]);

  const items = loaded?.key === requestKey ? loaded.items : null;
  const error = failed?.key === requestKey ? failed.message : null;
  const total = loaded?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const canOpen = view === "NEEDS_OPENING";
  const selectable = canOpen ? (items ?? []).filter((e) => e.has_login) : [];
  const allSelected = selectable.length > 0 && selectable.every((e) => selected.has(e.employee_id));

  function goTo(next: number) {
    setSelected(new Set());
    setRefused([]);
    setPage(next);
  }

  function toggle(id: string, on: boolean) {
    const next = new Set(selected);
    if (on) next.add(id);
    else next.delete(id);
    setSelected(next);
  }

  async function openSelected() {
    if (busy || !items || selected.size === 0) return;
    setBusy(true);
    setRefused([]);
    try {
      const result = await apiClient.post<FaceBulkOpenResult>(OPEN_PATH, { employee_ids: [...selected] });
      const names = new Map(items.map((e) => [e.employee_id, e.employee_name]));
      const notOpened = result.results.filter((r) => !r.opened);
      const untold = result.results.filter((r) => r.opened && r.notification_status !== "QUEUED").length;
      setRefused(
        notOpened.map((r) => ({
          id: r.employee_id,
          name: names.get(r.employee_id) ?? "Employee",
          message: r.message ?? "Could not be opened.",
        })),
      );
      toast({
        title: `Face enrollment opened for ${result.opened} ${result.opened === 1 ? "person" : "people"}`,
        description: untold > 0 ? `${untold} of them could not be emailed. Please tell them yourself.` : undefined,
        variant: notOpened.length > 0 ? "warning" : "success",
      });
      setSelected(new Set());
      setReload((n) => n + 1);
    } catch (err) {
      toast({ title: "Could not open face enrollment", description: describeApiError(err), variant: "danger" });
    } finally {
      setBusy(false);
    }
  }

  const refusals =
    refused.length > 0 ? (
      <div role="alert" className="space-y-1 rounded-md border border-border p-4 text-sm">
        <p className="font-medium text-foreground">Not opened for {refused.length}:</p>
        <ul className="space-y-1 text-foreground-secondary">
          {refused.map((r) => (
            <li key={r.id}>
              {r.name}: {r.message}
            </li>
          ))}
        </ul>
      </div>
    ) : null;

  if (error) return <ErrorState message={error} onRetry={() => setReload((n) => n + 1)} />;
  if (items === null) return <LoadingState label="Loading employees…" />;
  if (items.length === 0) {
    return (
      <div className="space-y-3">
        {refusals}
        <EmptyState
          icon={ScanFace}
          title={EMPTY[view].title}
          description={EMPTY[view].description}
        />
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {canOpen ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex items-center gap-3 text-sm text-foreground">
            <Checkbox
              checked={allSelected}
              disabled={busy || selectable.length === 0}
              onChange={(e) => setSelected(new Set(e.target.checked ? selectable.map((s) => s.employee_id) : []))}
            />
            Select everyone on this page
          </label>
          <Button type="button" disabled={busy || selected.size === 0} onClick={() => void openSelected()}>
            {busy ? "Opening…" : `Open enrollment${selected.size > 0 ? ` for ${selected.size}` : ""}`}
          </Button>
        </div>
      ) : null}
      {refusals}
      <ul className="divide-y divide-border rounded-md border border-border">
        {items.map((entry) => {
          const { label, detail } = situation(entry, timezone);
          return (
            <li key={entry.employee_id} className="flex items-center gap-3 px-4 py-3">
              {canOpen ? (
                <Checkbox
                  aria-label={`Select ${entry.employee_name}`}
                  checked={selected.has(entry.employee_id)}
                  disabled={busy || !entry.has_login}
                  onChange={(e) => toggle(entry.employee_id, e.target.checked)}
                />
              ) : null}
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Link
                    href={`/app/employees/${entry.employee_id}?tab=attendance`}
                    className="text-sm font-medium text-foreground hover:underline"
                  >
                    {entry.employee_name}
                  </Link>
                  <span className="text-xs text-foreground-muted">{entry.employee_code}</span>
                  <Badge variant={canOpen ? "outline" : view === "PENDING_APPROVAL" ? "warning" : "info"}>{label}</Badge>
                </div>
                <p className="text-sm text-foreground-secondary">{detail}</p>
              </div>
              {view === "PENDING_APPROVAL" ? (
                <Button asChild variant="outline" size="sm">
                  <Link
                    href={`/app/employees/${entry.employee_id}?tab=attendance`}
                    aria-label={`Review photos of ${entry.employee_name}`}
                  >
                    Review photos
                  </Link>
                </Button>
              ) : null}
            </li>
          );
        })}
      </ul>
      {pages > 1 ? (
        <div className="flex items-center justify-between text-sm text-foreground-secondary">
          <span>
            Page {page} of {pages} · {total} people
          </span>
          <div className="flex gap-2">
            <Button type="button" variant="outline" size="sm" disabled={busy || page <= 1} onClick={() => goTo(page - 1)}>
              Previous
            </Button>
            <Button type="button" variant="outline" size="sm" disabled={busy || page >= pages} onClick={() => goTo(page + 1)}>
              Next
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
