import { isApiError } from "@/lib/api/errors";

/**
 * EH-W-02 — sends a *scrubbed* description of a browser-side failure to the API so a developer can
 * find it by the reference the user was shown. Deliberately carries no message text (it can hold
 * user input or internals): only the error's class name, the top stack locations, the route
 * template-ish path without query/hash, the failed API call and, when set, the build.
 *
 * On by default; it only talks to our own API (`POST /v1/client-errors`). Set
 * `NEXT_PUBLIC_CLIENT_ERROR_REPORTING=false` at build time to turn it off.
 */
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const ENABLED = process.env.NEXT_PUBLIC_CLIENT_ERROR_REPORTING !== "false";

/** At most this many reports per page load, and never the same failure twice, so a render loop
 * cannot flood the API. */
const MAX_REPORTS_PER_PAGE = 10;
const MAX_FRAMES = 3;

export interface ClientErrorReport {
  source: "web";
  kind: "render" | "unhandled_rejection" | "uncaught" | "handled" | "api";
  error_class: string;
  frames: string[];
  path: string;
  /** Request id of the failed API call, when the error came from one. */
  request_id: string | null;
  reference: string | null;
  method: string | null;
  api_path: string | null;
  app_version: string | null;
}

/** The failed API call, when the report is made where it is known. */
export interface ApiCall {
  method: string;
  path: string;
}

/** `/employees/3f2a…/documents?q=priya` → `/employees/:id/documents`. A segment with a digit or of
 * token length is replaced, and the query (which can hold a searched name) is dropped. */
export function safeApiPath(path: string): string {
  return path
    .split("?")[0]!
    .split("/")
    .map((s) => (s.length >= 24 || /\d/.test(s) ? ":id" : s))
    .join("/");
}

const seen = new Set<string>();
/** The same failure passes several places (the API client, the screen, the error boundary). */
let reported = new WeakSet<object>();

/** `at fn (https://host/_next/static/chunks/x.js:1:2)` → `/_next/static/chunks/x.js:1:2`. */
export function topFrames(stack: string | undefined): string[] {
  if (!stack) return [];
  const frames: string[] = [];
  for (const line of stack.split("\n")) {
    const match = /\(?(https?:\/\/[^\s)]+|\/[^\s)]+:\d+:\d+)\)?\s*$/.exec(line.trim());
    if (!match) continue;
    const location = match[1]!;
    frames.push(location.replace(/^https?:\/\/[^/]+/, ""));
    if (frames.length === MAX_FRAMES) break;
  }
  return frames;
}

export function buildReport(
  error: unknown,
  kind: ClientErrorReport["kind"],
  path = typeof window !== "undefined" ? window.location.pathname : "",
  call?: ApiCall,
): ClientErrorReport {
  const api = isApiError(error) ? error : null;
  const err = error instanceof Error ? error : null;
  return {
    source: "web",
    kind,
    error_class: api ? `ApiError:${api.status}:${api.code}` : (err?.name ?? typeof error),
    frames: topFrames(err?.stack),
    path,
    request_id: api?.requestId ?? null,
    reference: api?.reference ?? null,
    method: call?.method ?? null,
    api_path: call ? safeApiPath(call.path) : null,
    app_version: process.env.NEXT_PUBLIC_APP_VERSION || null,
  };
}

/** A user-cancelled request or an expected 4xx is not a defect; everything else is worth knowing. */
export function isReportable(error: unknown): boolean {
  if (error instanceof DOMException && error.name === "AbortError") return false;
  if (isApiError(error)) return error.status === 0 ? false : error.status >= 500;
  return true;
}

export function reportClientError(
  error: unknown,
  kind: ClientErrorReport["kind"],
  call?: ApiCall,
): void {
  try {
    if (!isReportable(error)) return;
    if (typeof error === "object" && error !== null) {
      if (reported.has(error)) return;
      reported.add(error);
    }
    const report = buildReport(error, kind, undefined, call);
    const key = `${report.kind}|${report.error_class}|${report.frames[0] ?? ""}|${report.path}|${report.method} ${report.api_path}`;
    if (seen.has(key) || seen.size >= MAX_REPORTS_PER_PAGE) return;
    seen.add(key);
    if (!ENABLED) return;
    void fetch(`${API_BASE_URL}/v1/client-errors`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(report),
      keepalive: true,
    }).catch(() => undefined);
  } catch {
    // Reporting must never throw into the page it is trying to describe.
  }
}

/**
 * For a request whose failure the screen deliberately tolerates (a decorative lookup, a side
 * card): the UI degrades quietly, but a server failure or a bug inside the `.then` callback is
 * still reported for the developer. Expected outcomes (a 4xx, no connection, a cancelled request)
 * are not, so this is quiet for the normal "not allowed / offline" cases.
 */
export function reportHandledError(error: unknown): void {
  reportClientError(error, "handled");
}

/** `.catch(reportedFallback(null))` - reports like {@link reportHandledError}, then yields `value`. */
export function reportedFallback<T>(value: T): (error: unknown) => T {
  return (error) => {
    reportHandledError(error);
    return value;
  };
}

/** Test hook: forget what was already reported. */
export function resetReportedErrors(): void {
  seen.clear();
  reported = new WeakSet();
}
