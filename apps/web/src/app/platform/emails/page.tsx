"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { PageHeader } from "@/components/common/page-header";
import { PaginationControls } from "@/components/common/pagination-controls";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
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
  TableToolbar,
} from "@/components/ui/table";
import type { PaginationMeta } from "@/lib/api/types";
import { describeApiError } from "@/lib/api/errors";
import {
  platformApi,
  type EmailFollowUp,
  type EmailLogDetail,
  type EmailLogItem,
  type EmailResendResult,
} from "@/lib/platform/api";

import { ResendDialog } from "./resend-dialog";

const STATUS_LABEL: Record<EmailLogItem["status"], string> = {
  ACCEPTED: "Accepted by provider",
  FAILED: "Failed",
  LOGGED_ONLY: "Not sent (dev log)",
};

const FOLLOW_UP_LABEL: Record<Exclude<EmailFollowUp, "NEEDS_ATTENTION">, string> = {
  RETRYING: "Will be tried again automatically",
  TRIED_AGAIN: "Tried again later",
  SENT_LATER: "Sent later",
};

const RESULT_NOTICE: Record<EmailResendResult, string> = {
  QUEUED: "The email is queued and will be sent shortly. Reload to see the result.",
  SENT: "A new email with a fresh link was accepted by the mail provider.",
  FAILED: "The new attempt failed too. Check the mail settings before trying again.",
  LOGGED_ONLY: "Not sent: this server only writes emails to its log.",
};

function CompanyName({ email }: { email: EmailLogItem }) {
  if (!email.company_id) return <>—</>;
  return (
    <Link href={`/platform/companies/${email.company_id}`} className="text-primary hover:underline">
      {email.company_name ?? "Unknown company"}
    </Link>
  );
}

function EmailLog() {
  const [items, setItems] = useState<EmailLogItem[]>([]);
  const [pagination, setPagination] = useState<PaginationMeta | null>(null);
  const [page, setPage] = useState(1);
  const searchParams = useSearchParams();
  const [status, setStatus] = useState(searchParams.get("status") ?? "");
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<EmailLogDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [resending, setResending] = useState<EmailLogItem | null>(null);
  const [notice, setNotice] = useState<EmailResendResult | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    platformApi
      .emails({ page, status: status || undefined, q: q || undefined })
      .then((r) => {
        if (cancelled) return;
        setItems(r.items);
        setPagination(r.pagination);
        setError(null);
      })
      .catch((e) => {
        if (!cancelled) setError(describeApiError(e));
      });
    return () => {
      cancelled = true;
    };
  }, [page, status, q, reloadKey]);

  const resent = useCallback((result: EmailResendResult) => {
    setNotice(result);
    setResending(null);
    setPage(1);
    setReloadKey((k) => k + 1);
  }, []);

  const view = (id: string) =>
    platformApi
      .email(id)
      .then(setOpen)
      .catch((e) => setError(describeApiError(e)));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Email log"
        description="Every email the platform sends. “Accepted” means the mail provider took the message, not that it was delivered. Single-use links are masked."
      />
      {error ? (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      ) : null}
      {notice ? (
        <div role="status" className="flex items-center gap-3 text-sm">
          <span className={notice === "FAILED" ? "text-danger" : "text-foreground-secondary"}>
            {RESULT_NOTICE[notice]}
          </span>
          <Button variant="outline" size="xs" onClick={() => setReloadKey((k) => k + 1)}>
            Reload
          </Button>
        </div>
      ) : null}
      <TableContainer>
        <TableToolbar>
          <form
            className="flex flex-wrap gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              setQ(search.trim());
              setPage(1);
            }}
          >
            <Input
              className="w-72"
              placeholder="Recipient or subject"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Search emails"
            />
            <Button type="submit" variant="outline">
              Search
            </Button>
            <NativeSelect
              className="w-56"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setPage(1);
              }}
              aria-label="Status filter"
            >
              <option value="">All statuses</option>
              <option value="ACCEPTED">Accepted</option>
              <option value="NEEDS_ATTENTION">Not sent, last 7 days</option>
              <option value="FAILED">All failed attempts</option>
              <option value="LOGGED_ONLY">Not sent (dev log)</option>
            </NativeSelect>
          </form>
        </TableToolbar>
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>When</TableHead>
              <TableHead>To</TableHead>
              <TableHead>Company</TableHead>
              <TableHead>Subject</TableHead>
              <TableHead>Status</TableHead>
              <TableHead align="right">Detail</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((e) => (
              <TableRow key={e.id}>
                <TableCell className="whitespace-nowrap tabular-nums text-foreground-secondary">
                  {new Date(e.created_at).toLocaleString()}
                </TableCell>
                <TableCell className="font-medium text-foreground">{e.recipient}</TableCell>
                <TableCell>
                  <CompanyName email={e} />
                </TableCell>
                <TableCell>
                  {e.subject}
                  {e.kind ? (
                    <div className="break-all font-mono text-xs text-foreground-muted">{e.kind}</div>
                  ) : null}
                </TableCell>
                <TableCell className="text-foreground-secondary">
                  {STATUS_LABEL[e.status]}
                  {e.failure_class ? ` (${e.failure_class})` : ""}
                  {e.follow_up && e.follow_up !== "NEEDS_ATTENTION" ? (
                    <div className="text-xs text-foreground-muted">{FOLLOW_UP_LABEL[e.follow_up]}</div>
                  ) : null}
                  {e.follow_up === "NEEDS_ATTENTION" && e.needs_company ? (
                    <div className="text-xs text-foreground-muted">
                      Had a private link: the company must send a new invitation
                    </div>
                  ) : null}
                </TableCell>
                <TableCell align="right">
                  <div className="flex justify-end gap-2">
                    {e.follow_up === "NEEDS_ATTENTION" && !e.needs_company ? (
                      <Button size="xs" onClick={() => setResending(e)}>
                        Send again
                      </Button>
                    ) : null}
                    <Button variant="outline" size="xs" onClick={() => void view(e.id)}>
                      View
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            ))}
            {items.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} className="py-6 text-center text-foreground-muted">
                  No emails.
                </TableCell>
              </TableRow>
            ) : null}
          </TableBody>
        </Table>
        {pagination ? (
          <PaginationControls pagination={pagination} onPageChange={setPage} />
        ) : null}
      </TableContainer>
      {open ? (
        <Card>
          <CardContent className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">{open.subject}</h2>
              <Button variant="outline" size="sm" onClick={() => setOpen(null)}>
                Close
              </Button>
            </div>
            <dl className="grid grid-cols-[8rem_1fr] gap-y-1">
              <dt className="text-foreground-muted">To</dt>
              <dd>{open.recipient}</dd>
              <dt className="text-foreground-muted">From</dt>
              <dd>{open.sender ?? "—"}</dd>
              <dt className="text-foreground-muted">Sent</dt>
              <dd>{new Date(open.created_at).toLocaleString()}</dd>
              <dt className="text-foreground-muted">Provider</dt>
              <dd>{open.provider}</dd>
              <dt className="text-foreground-muted">Status</dt>
              <dd>{STATUS_LABEL[open.status]}</dd>
              <dt className="text-foreground-muted">Type</dt>
              <dd>{open.kind ?? "—"}</dd>
              <dt className="text-foreground-muted">Company</dt>
              <dd>
                <CompanyName email={open} />
              </dd>
              <dt className="text-foreground-muted">Request ID</dt>
              <dd>{open.request_id ?? "—"}</dd>
              <dt className="text-foreground-muted">Duration</dt>
              <dd>{open.duration_ms != null ? `${open.duration_ms} ms` : "—"}</dd>
              {open.status === "FAILED" ? (
                <>
                  <dt className="text-foreground-muted">Failure</dt>
                  <dd>
                    {open.failure_class} · {open.error_type}
                    {open.status_code ? ` · HTTP/SMTP ${open.status_code}` : ""}
                    {open.retryable ? " · retryable" : ""}
                  </dd>
                </>
              ) : null}
            </dl>
            <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded border border-border bg-surface-secondary p-3 text-xs">
              {open.text_body}
            </pre>
          </CardContent>
        </Card>
      ) : null}
      {resending ? (
        <ResendDialog email={resending} onClose={() => setResending(null)} onDone={resent} />
      ) : null}
    </div>
  );
}

export default function PlatformEmailsPage() {
  return (
    <Suspense fallback={null}>
      <EmailLog />
    </Suspense>
  );
}
