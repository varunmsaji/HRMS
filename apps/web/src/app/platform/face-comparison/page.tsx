"use client";

import { useEffect, useState } from "react";

import { PageHeader } from "@/components/common/page-header";
import { PaginationControls } from "@/components/common/pagination-controls";
import { Badge } from "@/components/ui/badge";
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
import type { PaginationMeta } from "@/lib/api/types";
import {
  platformApi,
  type CompanyListItem,
  type FaceComparison,
  type FaceComparisonSetup,
  type FaceComparisonSummary,
  type FaceEngineReport,
  type FaceGroundTruth,
} from "@/lib/platform/api";

const ENGINE: Record<string, string> = {
  facepp: "Face++",
  opensource: "Open source",
  azure: "Azure",
  compreface: "CompreFace",
};
const engineName = (code: string | null) => (code ? (ENGINE[code.toLowerCase()] ?? code) : "—");

const RESULT: Record<string, string> = {
  MATCHED: "Accepted",
  NO_MATCH: "Rejected",
  IDENTITY_INCONSISTENT: "Rejected (photos differ)",
  NO_FACE: "No face found",
  AMBIGUOUS_FACE: "Several faces",
  NOT_ENROLLED: "Not enrolled",
  TIMEOUT: "Timed out",
  ERROR: "Error",
  PROVIDER_ERROR: "Error",
};

/** Which engine decides / which is compared. The two directions are never mixed in one total. */
const PAIRS = [
  { value: "facepp:opensource", label: "Face++ decides, open source compared" },
  { value: "opensource:facepp", label: "Open source decides, Face++ compared" },
];

const percent = (ratio: number | null) => (ratio === null ? "—" : `${(ratio * 100).toFixed(1)}%`);
const ms = (value: number | null) => (value === null ? "—" : `${Math.round(value)} ms`);

async function allCompanies(): Promise<CompanyListItem[]> {
  const first = await platformApi.listCompanies({ page: 1 });
  const items = [...first.items];
  for (let page = 2; page <= first.pagination.total_pages; page += 1) {
    items.push(...(await platformApi.listCompanies({ page })).items);
  }
  return items;
}

export default function FaceComparisonPage() {
  const [companies, setCompanies] = useState<CompanyListItem[]>([]);
  const [setup, setSetup] = useState<FaceComparisonSetup | null>(null);
  const [companyId, setCompanyId] = useState("");
  const [pair, setPair] = useState(PAIRS[0]!.value);
  const [agreement, setAgreement] = useState("");
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [summary, setSummary] = useState<FaceComparisonSummary | null>(null);
  const [items, setItems] = useState<FaceComparison[]>([]);
  const [pagination, setPagination] = useState<PaginationMeta | null>(null);
  const [saving, setSaving] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([allCompanies(), platformApi.faceSetup()])
      .then(([list, current]) => {
        setCompanies(list);
        setSetup(current);
        setCompanyId((id) => id || (list[0]?.id ?? ""));
      })
      .catch((e) => setError(describeApiError(e)));
  }, []);

  useEffect(() => {
    if (!companyId) return;
    let cancelled = false;
    const [primary_provider, shadow_provider] = pair.split(":") as [string, string];
    const query = { company_id: companyId, primary_provider, shadow_provider };
    Promise.all([
      platformApi.faceSummary(query),
      platformApi.faceComparisons({ ...query, agreement: agreement || undefined, page }),
    ])
      .then(([totals, list]) => {
        if (cancelled) return;
        setSummary(totals);
        setItems(list.items);
        setPagination(list.pagination);
        setError(null);
      })
      .catch((e) => {
        if (cancelled) return;
        // Never leave another company's numbers on screen under this one's name.
        setSummary(null);
        setItems([]);
        setPagination(null);
        setError(describeApiError(e));
      });
    return () => {
      cancelled = true;
    };
  }, [companyId, pair, agreement, page, reloadKey]);

  async function label(row: FaceComparison, value: string) {
    setSaving(row.id);
    try {
      await platformApi.labelFaceComparison(companyId, row.id, (value || null) as FaceGroundTruth | null);
      setReloadKey((k) => k + 1);
    } catch (e) {
      setError(describeApiError(e));
    } finally {
      setSaving(null);
    }
  }

  const [primaryCode, shadowCode] = pair.split(":") as [string, string];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Face comparison"
        description="Each face punch is decided by one engine and checked again by the other. The second check never changes the punch. Only platform super admins can see this page."
      />
      {setup ? (
        <p className="text-sm text-foreground-secondary">
          {setup.enabled
            ? `Comparison is on: ${engineName(setup.primary_provider)} decides, ${engineName(setup.shadow_provider)} is compared.`
            : "Comparison is switched off on this server, so no new results are being recorded."}
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      ) : null}

      <div className="flex flex-wrap gap-2">
        <NativeSelect
          className="w-72"
          value={companyId}
          aria-label="Company"
          onChange={(e) => {
            setCompanyId(e.target.value);
            setPage(1);
          }}
        >
          {companies.length === 0 ? <option value="">No companies</option> : null}
          {companies.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          className="w-80"
          value={pair}
          aria-label="Engines"
          onChange={(e) => {
            setPair(e.target.value);
            setPage(1);
          }}
        >
          {PAIRS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </NativeSelect>
      </div>

      {shadowCode === "facepp" ? (
        <p className="text-sm text-foreground-secondary">
          Employees are not enrolled in Face++ just for comparison, because that would send their
          photos to an outside company. New punches here will show “Not enrolled”.
        </p>
      ) : null}

      {summary ? (
        <>
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <Stat label="Punches checked" value={summary.total} />
            <Stat
              label="Engines agree"
              value={summary.agreement_pct === null ? "—" : `${summary.agreement_pct}%`}
              note={`of ${summary.comparable} with two results`}
            />
            <Stat label={`Only ${engineName(primaryCode)} accepted`} value={summary.primary_only_matched} />
            <Stat label={`Only ${engineName(shadowCode)} accepted`} value={summary.shadow_only_matched} />
            <Stat
              label="Not enrolled for comparison"
              value={summary.shadow_not_enrolled}
              note={`in ${engineName(shadowCode)}`}
            />
          </dl>
          <div className="grid gap-4 lg:grid-cols-2">
            <EngineCard title={`${engineName(primaryCode)} (decides)`} report={summary.primary} />
            <EngineCard title={`${engineName(shadowCode)} (compared)`} report={summary.shadow} />
          </div>
          <p className="text-xs text-foreground-muted">
            Agreement does not show which engine is right. For real accuracy, mark each test punch
            below as the right person or a different person. Rates from a few punches are not
            reliable.
          </p>
        </>
      ) : null}

      <TableContainer>
        <TableToolbar>
          <NativeSelect
            className="w-56"
            value={agreement}
            aria-label="Agreement filter"
            onChange={(e) => {
              setAgreement(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All punches</option>
            <option value="disagree">Engines disagree</option>
            <option value="agree">Engines agree</option>
          </NativeSelect>
        </TableToolbar>
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>When</TableHead>
              <TableHead>Signed in as</TableHead>
              <TableHead>{engineName(primaryCode)}</TableHead>
              <TableHead>{engineName(shadowCode)}</TableHead>
              <TableHead>Agree</TableHead>
              <TableHead>Who was it really?</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((row) => (
              <TableRow key={row.id}>
                <TableCell className="whitespace-nowrap tabular-nums text-foreground-secondary">
                  {new Date(row.created_at).toLocaleString()}
                </TableCell>
                <TableCell>
                  <span className="font-medium text-foreground">{row.employee_name ?? "Unknown"}</span>
                  <span className="block text-xs text-foreground-muted">{row.employee_code}</span>
                </TableCell>
                <TableCell>
                  <Verdict
                    result={row.primary_result}
                    matched={row.primary_error ? null : row.primary_matched}
                    score={row.primary_score}
                    threshold={row.primary_threshold}
                    latency={row.primary_latency_ms}
                  />
                </TableCell>
                <TableCell>
                  <Verdict
                    result={row.shadow_result}
                    matched={row.shadow_matched}
                    score={row.shadow_score}
                    threshold={row.shadow_threshold}
                    latency={row.shadow_latency_ms}
                  />
                </TableCell>
                <TableCell>
                  {row.results_agree === null ? "—" : row.results_agree ? "Yes" : "No"}
                </TableCell>
                <TableCell>
                  <NativeSelect
                    className="w-44"
                    aria-label={`Who punched as ${row.employee_name ?? "this employee"}`}
                    value={row.ground_truth ?? ""}
                    disabled={saving === row.id}
                    onChange={(e) => void label(row, e.target.value)}
                  >
                    <option value="">Not marked</option>
                    <option value="GENUINE">Right person</option>
                    <option value="IMPOSTOR">Different person</option>
                  </NativeSelect>
                </TableCell>
              </TableRow>
            ))}
            {items.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} className="py-6 text-center text-foreground-muted">
                  No compared punches yet.
                </TableCell>
              </TableRow>
            ) : null}
          </TableBody>
        </Table>
        {pagination ? <PaginationControls pagination={pagination} onPageChange={setPage} /> : null}
      </TableContainer>
    </div>
  );
}

function Stat({ label, value, note }: { label: string; value: string | number; note?: string }) {
  return (
    <div className="rounded-lg border border-border bg-surface p-3">
      <dt className="text-xs text-foreground-muted">{label}</dt>
      <dd className="mt-1 text-xl font-semibold tabular-nums">{value}</dd>
      {note ? <dd className="text-xs text-foreground-muted">{note}</dd> : null}
    </div>
  );
}

function EngineCard({ title, report }: { title: string; report: FaceEngineReport }) {
  const { labelled, latency, failures } = report;
  const rows: [string, string][] = [
    [
      "Wrong person accepted",
      `${percent(labelled.far)} (${labelled.false_accepts} of ${labelled.impostor_attempts} marked)`,
    ],
    [
      "Right person rejected",
      `${percent(labelled.frr)} (${labelled.false_rejects} of ${labelled.genuine_attempts} marked)`,
    ],
    ["Typical time per punch", ms(latency.p50_ms)],
    ["Slowest 5% take over", ms(latency.p95_ms)],
    ["Errors and timeouts", `${failures.errors} (${percent(failures.error_rate)})`],
  ];
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <dl className="space-y-2 text-sm">
          {rows.map(([name, value]) => (
            <div key={name} className="flex justify-between gap-4">
              <dt className="text-foreground-muted">{name}</dt>
              <dd className="text-right tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

function Verdict({
  result,
  matched,
  score,
  threshold,
  latency,
}: {
  result: string;
  matched: boolean | null;
  score: string | null;
  threshold: string | null;
  latency: number | null;
}) {
  const variant = matched === null ? "warning" : matched ? "success" : "danger";
  const details = [
    score !== null ? `score ${Number(score).toFixed(2)}` : null,
    score !== null && threshold !== null ? `needs ${Number(threshold).toFixed(2)}` : null,
    latency !== null ? `${latency} ms` : null,
  ].filter(Boolean);
  return (
    <div className="space-y-1">
      <Badge variant={variant}>{RESULT[result] ?? result}</Badge>
      <span className="block whitespace-nowrap text-xs tabular-nums text-foreground-muted">
        {details.join(" · ")}
      </span>
    </div>
  );
}
