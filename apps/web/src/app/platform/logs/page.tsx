"use client";

import { useSearchParams } from "next/navigation";
import { Fragment, Suspense, useCallback, useEffect, useRef, useState } from "react";

import { PageHeader } from "@/components/common/page-header";
import { Button } from "@/components/ui/button";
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
import { describeApiError } from "@/lib/api/errors";
import { platformApi, type LogEntry, type LogFileInfo } from "@/lib/platform/api";

const LEVELS = ["", "error", "warning", "info"];
const TRACEBACK_POINTER = "[traceback in errors.log]";

function levelClass(level: unknown): string {
  if (level === "error" || level === "critical") return "text-danger font-medium";
  if (level === "warning") return "text-warning font-medium";
  return "text-foreground-muted";
}

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

/** A reference or request can be in any file (an outage is a warning, so not in errors.log). */
const EVERY_FILE = "all";
const isReference = (text: string) => /^ERR-/i.test(text);

function LogsView() {
  // "Issues & health" links here with a reference or a request already filled in.
  const params = useSearchParams();
  const linkedText = params.get("q") ?? "";
  const linkedRequest = params.get("request_id") ?? "";
  const [files, setFiles] = useState<LogFileInfo[]>([]);
  const [enabled, setEnabled] = useState(true);
  const [channel, setChannel] = useState(linkedText || linkedRequest ? EVERY_FILE : "errors");
  const [level, setLevel] = useState("");
  const [q, setQ] = useState(linkedText);
  const [requestId, setRequestId] = useState(linkedRequest);
  const [applied, setApplied] = useState({ q: linkedText, requestId: linkedRequest });
  const [entries, setEntries] = useState<LogEntry[]>([]);
  const [nextBefore, setNextBefore] = useState<string | null>(null);
  const [truncated, setTruncated] = useState(false);
  const [open, setOpen] = useState<number | null>(null);
  const [traces, setTraces] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    platformApi
      .logFiles()
      .then((r) => {
        setFiles(r.files);
        setEnabled(r.enabled);
      })
      .catch((e) => setError(describeApiError(e)));
  }, []);

  // Only the newest request may fill the page: an older one that answers late would show the rows
  // (and the "Load older" position) of the previous filter under the new controls.
  const latest = useRef(0);
  const load = useCallback(
    async (before?: string) => {
      const request = ++latest.current;
      setLoading(true);
      setError(null);
      try {
        const r = await platformApi.logEntries({
          channel,
          level: level || undefined,
          q: applied.q || undefined,
          request_id: applied.requestId || undefined,
          before,
          limit: 100,
        });
        if (request !== latest.current) return;
        setEntries((prev) => (before ? [...prev, ...r.entries] : r.entries));
        setNextBefore(r.next_before);
        setTruncated(r.truncated);
        if (!before) setOpen(null);
      } catch (e) {
        if (request === latest.current) setError(describeApiError(e));
      } finally {
        if (request === latest.current) setLoading(false);
      }
    },
    [channel, level, applied],
  );

  useEffect(() => {
    void load();
  }, [load]);

  async function showTraceback(entry: LogEntry) {
    const id = entry.request_id ?? (entry.task_id as string | undefined);
    if (!id) return;
    try {
      const r = await platformApi.logEntries({ channel: "errors", request_id: id, limit: 20 });
      const match = r.entries.find((e) => typeof e.exception === "string");
      setTraces((t) => ({
        ...t,
        [id]: match
          ? String(match.exception)
          : "No traceback found in errors.log (it may have rotated away).",
      }));
    } catch (e) {
      setTraces((t) => ({ ...t, [id]: describeApiError(e) }));
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="System logs"
        description="Read-only view of the server log files. Secrets and personal data are masked when written. Each view is recorded."
      />
      {!enabled ? (
        <p className="text-sm text-warning">
          File logging is turned off on this server (LOG_TO_FILES=false).
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      ) : null}
      <TableContainer>
        <TableToolbar>
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              const text = q.trim();
              if (isReference(text) || requestId.trim()) {
                setChannel(EVERY_FILE);
                setLevel("");
              }
              setApplied({ q: text, requestId: requestId.trim() });
            }}
          >
            <NativeSelect
              className="w-60"
              value={channel}
              onChange={(e) => setChannel(e.target.value)}
              aria-label="Log file"
            >
              <option value={EVERY_FILE}>All files</option>
              {(files.length
                ? files
                : [{ channel: "errors", size_bytes: 0, modified_at: null, backups: 0 }]
              ).map((f) => (
                <option key={f.channel} value={f.channel}>
                  {f.channel}.log ({formatBytes(f.size_bytes)})
                </option>
              ))}
            </NativeSelect>
            <NativeSelect
              className="w-40"
              value={level}
              onChange={(e) => setLevel(e.target.value)}
              aria-label="Level"
            >
              {LEVELS.map((l) => (
                <option key={l} value={l}>
                  {l ? l : "All levels"}
                </option>
              ))}
            </NativeSelect>
            <Input
              className="w-56"
              placeholder="ERR- reference or text"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              aria-label="Search text"
            />
            <Input
              className="w-64"
              placeholder="Request ID"
              value={requestId}
              onChange={(e) => setRequestId(e.target.value)}
              aria-label="Request ID"
            />
            <Button type="submit" size="sm">
              Search
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => void load()}>
              Refresh
            </Button>
          </form>
        </TableToolbar>
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>Time</TableHead>
              <TableHead>Level</TableHead>
              <TableHead>Event</TableHead>
              <TableHead>Source</TableHead>
              <TableHead>Request / task</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {entries.map((e, i) => {
              // A `client_error` record's own request_id is the report's; the failed call is in
              // client_request_id.
              const id = (
                e.event === "client_error" ? e.client_request_id : (e.request_id ?? e.task_id)
              ) as string | undefined;
              const hasPointer = e.exception === TRACEBACK_POINTER;
              return (
                <Fragment key={`${e.timestamp}-${i}`}>
                  <TableRow
                    className="cursor-pointer"
                    onClick={() => setOpen(open === i ? null : i)}
                  >
                    <TableCell className="whitespace-nowrap tabular-nums text-foreground-secondary">
                      {e.timestamp ? new Date(e.timestamp).toLocaleString() : "—"}
                    </TableCell>
                    <TableCell className={levelClass(e.level)}>
                      {String(e.level ?? "—")}
                    </TableCell>
                    <TableCell>
                      {String(e.event ?? "—")}
                      {e.outcome ? ` · ${String(e.outcome)}` : ""}
                    </TableCell>
                    <TableCell className="text-foreground-secondary">
                      {String(e.service ?? "")}{" "}
                      {e.error_code ? `· ${String(e.error_code)}` : ""}
                    </TableCell>
                    <TableCell className="font-mono text-xs">{id ?? "—"}</TableCell>
                  </TableRow>
                  {open === i ? (
                    <TableRow className="bg-surface-secondary">
                      <TableCell colSpan={5} className="space-y-3 py-3">
                        <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words text-xs">
                          {JSON.stringify(e, null, 2)}
                        </pre>
                        {hasPointer && id ? (
                          <div>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => void showTraceback(e)}
                            >
                              Show traceback
                            </Button>
                            {traces[id] ? (
                              <pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap text-xs text-danger">
                                {traces[id]}
                              </pre>
                            ) : null}
                          </div>
                        ) : null}
                        {id ? (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => {
                              setChannel(EVERY_FILE);
                              setLevel("");
                              setQ("");
                              setRequestId(id);
                              setApplied({ q: "", requestId: id });
                            }}
                          >
                            Everything for this request
                          </Button>
                        ) : null}
                      </TableCell>
                    </TableRow>
                  ) : null}
                </Fragment>
              );
            })}
            {!entries.length && !loading ? (
              <TableRow>
                <TableCell colSpan={5} className="py-6 text-center text-foreground-muted">
                  No matching entries.
                </TableCell>
              </TableRow>
            ) : null}
          </TableBody>
        </Table>
      </TableContainer>
      {truncated ? (
        <p className="text-xs text-foreground-muted">
          Older rotated files were not fully searched (scan limit reached).
        </p>
      ) : null}
      {nextBefore ? (
        <div className="flex justify-end">
          <Button variant="outline" size="sm" disabled={loading} onClick={() => void load(nextBefore)}>
            Load older
          </Button>
        </div>
      ) : null}
    </div>
  );
}

export default function PlatformLogsPage() {
  return (
    <Suspense fallback={null}>
      <LogsView />
    </Suspense>
  );
}
