"use client";

import { ChevronDown, ChevronRight } from "lucide-react";
import Link from "next/link";
import { Fragment, useCallback, useEffect, useState } from "react";

import { PageHeader } from "@/components/common/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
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
import { describeApiError } from "@/lib/api/errors";
import { reportHandledError } from "@/lib/observability/report-client-error";
import {
  platformApi,
  type HealthCheck,
  type Issue,
  type Issues,
  type PlatformHealth,
} from "@/lib/platform/api";

import { healthText, issueTitle, KIND } from "./labels";

const LAST_VISIT_KEY = "hrms.platform.issues.last-visit";
const STATUS = {
  problem: { label: "Problem", variant: "danger" },
  warning: { label: "Check", variant: "warning" },
  unknown: { label: "Unknown", variant: "secondary" },
  ok: { label: "OK", variant: "success" },
} as const;
const ORDER: HealthCheck["status"][] = ["problem", "warning", "unknown", "ok"];

function lastVisit(): number | null {
  try {
    const stored = Number(localStorage.getItem(LAST_VISIT_KEY));
    return stored > 0 ? stored : null;
  } catch {
    return null;
  }
}

const time = (iso: string | null) => (iso ? new Date(iso).toLocaleString() : "—");

function logsHref(issue: Issue): string | null {
  const search = new URLSearchParams();
  if (issue.reference) search.set("q", issue.reference);
  else if (issue.request_id) search.set("request_id", issue.request_id);
  else return null;
  return `/platform/logs?${search}`;
}

function affected(issue: Issue): string {
  if (issue.companies.length === 0) return "Not recorded";
  const first = issue.companies[0]!;
  const name = first.name ?? "Deleted company";
  return issue.companies.length === 1 ? name : `${name} and ${issue.companies.length - 1} more`;
}

export default function IssuesPage() {
  const [days, setDays] = useState("7");
  const [company, setCompany] = useState("");
  const [kind, setKind] = useState("");
  const [companies, setCompanies] = useState<{ id: string; name: string }[]>([]);
  const [data, setData] = useState<Issues | null>(null);
  const [health, setHealth] = useState<PlatformHealth | null>(null);
  const [issuesError, setIssuesError] = useState<string | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  // Read once, before this visit replaces it.
  const [previousVisit] = useState(lastVisit);

  useEffect(() => {
    let cancelled = false;
    platformApi
      .issues({ days: Number(days), company_id: company || undefined })
      .then((result) => {
        if (cancelled) return;
        setData(result);
        setIssuesError(null);
        // Only companies that have issues are worth choosing, so the list comes from the issues.
        if (!company) {
          const found = new Map<string, string>();
          for (const issue of result.issues)
            for (const c of issue.companies) found.set(c.id, c.name ?? "Deleted company");
          setCompanies(
            [...found].map(([id, name]) => ({ id, name })).sort((a, b) => a.name.localeCompare(b.name)),
          );
        }
        try {
          localStorage.setItem(LAST_VISIT_KEY, String(Date.now()));
        } catch (e) {
          reportHandledError(e); // storage unavailable: nothing is marked as new
        }
      })
      .catch((e) => {
        if (cancelled) return;
        // Never leave an old list on screen looking like the current one.
        setData(null);
        setIssuesError(describeApiError(e));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [days, company, reloadKey]);

  useEffect(() => {
    let cancelled = false;
    platformApi
      .health()
      .then((result) => {
        if (cancelled) return;
        setHealth(result);
        setHealthError(null);
      })
      .catch((e) => {
        if (cancelled) return;
        setHealth(null);
        setHealthError(describeApiError(e));
      });
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const refresh = useCallback(() => {
    setLoading(true);
    setReloadKey((k) => k + 1);
  }, []);

  const issues = (data?.issues ?? []).filter((i) => !kind || i.kind === kind);
  const isNew = (issue: Issue) =>
    previousVisit !== null &&
    issue.last_seen !== null &&
    new Date(issue.last_seen).getTime() > previousVisit;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Issues & health"
        description="Everything that went wrong, grouped, and how the server is doing now."
        actions={
          <Button variant="outline" size="sm" onClick={refresh} disabled={loading}>
            Refresh
          </Button>
        }
      />

      <HealthPanel health={health} error={healthError} />

      <section className="space-y-3" aria-labelledby="issues-heading">
        <h2 id="issues-heading" className="text-base font-semibold">
          Issues
        </h2>
        {issuesError ? (
          <p role="alert" className="text-sm text-danger">
            {issuesError}
          </p>
        ) : null}
        {data && !data.enabled ? (
          <p role="alert" className="text-sm text-warning">
            This server is not saving log files, so issues cannot be listed.
          </p>
        ) : null}
        <TableContainer>
          <TableToolbar>
            <div className="flex flex-wrap items-center gap-2">
              <NativeSelect
                className="w-40"
                aria-label="Period"
                value={days}
                onChange={(e) => {
                  setLoading(true);
                  setDays(e.target.value);
                }}
              >
                <option value="1">Last 24 hours</option>
                <option value="7">Last 7 days</option>
                <option value="30">Last 30 days</option>
              </NativeSelect>
              <NativeSelect
                className="w-44"
                aria-label="Type"
                value={kind}
                onChange={(e) => setKind(e.target.value)}
              >
                <option value="">All types</option>
                {Object.entries(KIND).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </NativeSelect>
              <NativeSelect
                className="w-56"
                aria-label="Company"
                value={company}
                onChange={(e) => {
                  setLoading(true);
                  setCompany(e.target.value);
                }}
              >
                <option value="">All companies</option>
                {companies.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </NativeSelect>
            </div>
          </TableToolbar>
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Issue</TableHead>
                <TableHead>Type</TableHead>
                <TableHead>Company</TableHead>
                <TableHead className="text-right">Times</TableHead>
                <TableHead>Last seen</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {issues.map((issue) => {
                const expanded = open === issue.id;
                const Chevron = expanded ? ChevronDown : ChevronRight;
                return (
                  <Fragment key={issue.id}>
                    <TableRow>
                      <TableCell>
                        <button
                          type="button"
                          className="flex items-start gap-2 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                          aria-expanded={expanded}
                          onClick={() => setOpen(expanded ? null : issue.id)}
                        >
                          <Chevron className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                          <span>
                            <span className="flex flex-wrap items-center gap-2 font-medium">
                              {issueTitle(issue)}
                              {issue.severity === "error" ? (
                                <Badge variant="danger">Error</Badge>
                              ) : (
                                <Badge variant="warning">Warning</Badge>
                              )}
                              {isNew(issue) ? <Badge variant="default">New</Badge> : null}
                            </span>
                            {issue.where ? (
                              <span className="block break-all font-mono text-xs text-foreground-muted">
                                {issue.where}
                              </span>
                            ) : null}
                          </span>
                        </button>
                      </TableCell>
                      <TableCell>{KIND[issue.kind]}</TableCell>
                      <TableCell>{affected(issue)}</TableCell>
                      <TableCell className="text-right tabular-nums">{issue.count}</TableCell>
                      <TableCell className="whitespace-nowrap tabular-nums">
                        {time(issue.last_seen)}
                      </TableCell>
                    </TableRow>
                    {expanded ? (
                      <TableRow className="bg-surface-secondary hover:bg-surface-secondary">
                        <TableCell colSpan={5}>
                          <IssueDetails issue={issue} />
                        </TableCell>
                      </TableRow>
                    ) : null}
                  </Fragment>
                );
              })}
              {issues.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5} className="py-6 text-center text-foreground-muted">
                    {loading
                      ? "Loading…"
                      : data?.enabled
                        ? "No issues found for these filters."
                        : "Issues could not be loaded."}
                  </TableCell>
                </TableRow>
              ) : null}
            </TableBody>
          </Table>
        </TableContainer>
        {data?.truncated ? (
          <p className="text-xs text-warning">
            There was too much to read, so some issues may be missing. Choose a shorter period.
          </p>
        ) : null}
        <p className="text-xs text-foreground-muted">
          {previousVisit !== null
            ? "“New” means it happened since you last opened this page in this browser. "
            : ""}
          Older entries are removed as the log files fill up, so a long period may not be complete.
          Timeouts and lost connections on a user&apos;s device are not recorded.
        </p>
      </section>
    </div>
  );
}

function IssueDetails({ issue }: { issue: Issue }) {
  const href = logsHref(issue);
  return (
    <div className="space-y-3 py-2 text-sm">
      <dl className="grid gap-x-6 gap-y-1 sm:grid-cols-[max-content_1fr]">
        <dt className="text-foreground-muted">First seen in this period</dt>
        <dd>{time(issue.first_seen)}</dd>
        <dt className="text-foreground-muted">Error</dt>
        <dd className="break-all font-mono text-xs leading-5">{issue.error ?? "—"}</dd>
        <dt className="text-foreground-muted">Log event</dt>
        <dd className="break-all font-mono text-xs leading-5">
          {issue.event} ({issue.service})
        </dd>
        <dt className="text-foreground-muted">Latest reference</dt>
        <dd className="break-all font-mono text-xs leading-5">
          {issue.reference ?? issue.request_id ?? "—"}
        </dd>
        <dt className="text-foreground-muted">Users affected</dt>
        <dd>{issue.users || "Not recorded"}</dd>
        <dt className="text-foreground-muted">Companies</dt>
        <dd>
          {issue.companies.length === 0 ? "Not recorded" : null}
          <ul>
            {issue.companies.map((c) => (
              <li key={c.id}>
                {c.name ? (
                  <Link href={`/platform/companies/${c.id}`} className="text-primary hover:underline">
                    {c.name}
                  </Link>
                ) : (
                  "Deleted company"
                )}
                : {c.count}
              </li>
            ))}
            {issue.companies.length > 0 && issue.count_without_company > 0 ? (
              <li>Company not recorded: {issue.count_without_company}</li>
            ) : null}
          </ul>
        </dd>
      </dl>
      {href ? (
        <Button asChild size="sm" variant="outline">
          <Link href={href}>Show the latest one in the logs</Link>
        </Button>
      ) : null}
    </div>
  );
}

function HealthPanel({ health, error }: { health: PlatformHealth | null; error: string | null }) {
  const checks = [...(health?.checks ?? [])].sort(
    (a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status),
  );
  const attention = checks.filter((c) => c.status !== "ok");
  const fine = checks.filter((c) => c.status === "ok");
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Server health</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {error ? (
          <p role="alert" className="text-sm text-danger">
            Health could not be checked. {error}
          </p>
        ) : null}
        {!health && !error ? <p className="text-sm text-foreground-muted">Loading…</p> : null}
        {health ? (
          <>
            {attention.length ? (
              <HealthList checks={attention} />
            ) : (
              <p className="text-sm font-medium text-success">All {fine.length} checks passed.</p>
            )}
            {fine.length ? (
              <details>
                <summary className="cursor-pointer text-sm text-primary">
                  Show {fine.length} passed {fine.length === 1 ? "check" : "checks"}
                </summary>
                <div className="mt-2">
                  <HealthList checks={fine} />
                </div>
              </details>
            ) : null}
            <p className="text-xs text-foreground-muted">
              Checked {time(health.checked_at)}. Not covered here: backups, document storage, the web
              server, the biometric receiver and whether alerts are switched on.
            </p>
          </>
        ) : null}
      </CardContent>
    </Card>
  );
}

function HealthList({ checks }: { checks: HealthCheck[] }) {
  return (
    <ul className="grid gap-x-6 sm:grid-cols-2">
      {checks.map((check) => {
        const { label, detail } = healthText(check);
        return (
          <li
            key={check.key}
            className="flex items-center justify-between gap-3 border-b border-border py-2 text-sm"
          >
            <span>
              {label}
              <span className="block text-xs text-foreground-muted">{detail}</span>
            </span>
            <Badge variant={STATUS[check.status].variant} dot>
              {STATUS[check.status].label}
            </Badge>
          </li>
        );
      })}
    </ul>
  );
}
