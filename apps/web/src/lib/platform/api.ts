/** Client for the platform console (`/v1/platform/*`). Separate from `apiClient` on purpose:
 * platform tokens are a different identity from tenant sessions, live only in `sessionStorage`
 * (gone when the tab closes), are never refreshed (the API issues short-lived tokens), and
 * must never be sent to — or mixed with — tenant routes. */

import { ApiError, NetworkError } from "@/lib/api/errors";
import type { ErrorEnvelope, ListEnvelope, PaginationMeta } from "@/lib/api/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "hrms.platform.session";
const TIMEOUT_MS = 30_000;

export type CompanyStatus =
  | "PENDING_APPROVAL"
  | "TRIAL"
  | "ACTIVE"
  | "SUSPENDED"
  | "REJECTED"
  | "TERMINATED";

export interface CompanyListItem {
  id: string;
  name: string;
  status: CompanyStatus;
  industry_code: string | null;
  company_size: string | null;
  created_at: string;
  trial_ends_at: string | null;
  admin_email: string | null;
  admin_name: string | null;
}

export interface CompanyDetail extends CompanyListItem {
  country_code: string;
  timezone: string;
  status_reason: string | null;
  status_changed_at: string | null;
  approved_at: string | null;
  retention_until: string | null;
  admin_locked: boolean;
  subscription: {
    plan_code: string;
    plan_name: string;
    status: string;
    trial_ends_at: string | null;
    seat_limit_override: number | null;
  } | null;
  usage: { employees: number; active_users: number };
}

export interface EmailLogItem {
  id: string;
  created_at: string;
  kind: string | null;
  provider: string;
  status: "ACCEPTED" | "FAILED" | "LOGGED_ONLY";
  recipient: string;
  sender: string | null;
  subject: string;
  company_id: string | null;
  request_id: string | null;
  failure_class: string | null;
  error_type: string | null;
  status_code: number | null;
  retryable: boolean | null;
  duration_ms: number | null;
  company_name?: string | null;
  /** What happened after a failed attempt; null when it did not fail. */
  follow_up?: EmailFollowUp | null;
  /** The email held a link only the company can issue again, so it cannot be resent from here. */
  needs_company?: boolean;
}

export type EmailFollowUp = "NEEDS_ATTENTION" | "RETRYING" | "TRIED_AGAIN" | "SENT_LATER";

/** QUEUED: handed to the sending queue. The others were tried at once (emails with a new link);
 * LOGGED_ONLY: the development sender wrote it to the log and sent nothing. */
export type EmailResendResult = "QUEUED" | "SENT" | "FAILED" | "LOGGED_ONLY";

export interface EmailLogDetail extends EmailLogItem {
  text_body: string | null;
  html_body: string | null;
}

export type FaceGroundTruth = "GENUINE" | "IMPOSTOR";

/** One face punch checked by both engines. Scores are on each engine's own scale. */
export interface FaceComparison {
  id: string;
  created_at: string;
  employee_id: string;
  employee_code: string | null;
  employee_name: string | null;
  primary_provider: string;
  shadow_provider: string;
  primary_result: string;
  shadow_result: string;
  primary_matched: boolean;
  shadow_matched: boolean | null;
  primary_score: string | null;
  shadow_score: string | null;
  primary_threshold: string | null;
  shadow_threshold: string | null;
  primary_latency_ms: number | null;
  shadow_latency_ms: number | null;
  results_agree: boolean | null;
  primary_error: string | null;
  ground_truth: FaceGroundTruth | null;
}

export interface FaceEngineReport {
  provider: string | null;
  matched: number;
  latency: { samples: number; p50_ms: number | null; p95_ms: number | null };
  failures: { errors: number; timeouts: number; error_rate: number | null };
  labelled: {
    genuine_attempts: number;
    impostor_attempts: number;
    false_rejects: number;
    false_accepts: number;
    far: number | null;
    frr: number | null;
  };
}

export interface FaceComparisonSummary {
  total: number;
  comparable: number;
  both_matched: number;
  both_rejected: number;
  primary_only_matched: number;
  shadow_only_matched: number;
  agreement_pct: number | null;
  shadow_not_enrolled: number;
  primary: FaceEngineReport;
  shadow: FaceEngineReport;
}

export interface FaceComparisonSetup {
  enabled: boolean;
  primary_provider: string;
  shadow_provider: string;
}

export interface FaceComparisonQuery {
  company_id: string;
  primary_provider: string;
  shadow_provider: string;
}

/** What an action changed. A null field was not part of it. */
export interface AuditDetails {
  plan: { before: string | null; after: string | null } | null;
  /** A null side is the plan's own limit. */
  seat_limit: { before: number | null; after: number | null } | null;
  /** `before` is null when there was none, and on entries from before the old date was recorded. */
  trial_ends_at: { before: string | null; after: string } | null;
  /** Null for a plain admin, like the two below. */
  admin_username: string | null;
  admin_role: string | null;
  email_kind: string | null;
}

export interface AuditEntry {
  id: string;
  created_at: string;
  actor_username: string | null;
  action: string;
  company_id: string | null;
  /** Absent on an older API, like `details`. */
  company_name?: string | null;
  details?: AuditDetails | null;
  reason: string | null;
  before_status: string | null;
  after_status: string | null;
  request_id: string | null;
}

export interface Dashboard {
  counts_by_status: Record<string, number>;
  total_companies: number;
  pending_count: number;
  oldest_pending_since: string | null;
  /** Trials still running that end within 7 days. */
  trials_expiring_within_7_days: number;
  /** Trials past their end date; the company keeps full access until someone acts. */
  trials_ended_count: number;
  /** Failed emails nothing is retrying, last 7 days. Null for a plain admin; absent on an older API. */
  failed_emails_count?: number | null;
  registrations_last_30_days: { day: string; count: number }[];
  registrations_total_30_days: number;
  locked_company_admins: number;
  active_platform_admins: number;
  pending: CompanyListItem[];
  trials_expiring: CompanyListItem[];
  trials_ended: CompanyListItem[];
  retention_due: CompanyListItem[];
  recent_activity: AuditEntry[];
}

export interface PlanItem {
  code: string;
  name: string;
  description: string | null;
}

export type PlatformRole = "ADMIN" | "SUPER_ADMIN";

export interface PlatformAdminItem {
  id: string;
  username: string;
  role: PlatformRole;
  status: "ACTIVE" | "DISABLED";
  locked: boolean;
  last_login_at: string | null;
  created_at: string;
  is_you: boolean;
}

interface StoredSession {
  accessToken: string;
  username: string;
  /** Absent in sessions stored before roles existed; treated as ADMIN. The API enforces it. */
  role?: PlatformRole;
  expiresAt: string;
}

export function loadPlatformSession(): StoredSession | null {
  try {
    const raw = sessionStorage.getItem(TOKEN_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as StoredSession;
    if (new Date(parsed.expiresAt).getTime() <= Date.now()) {
      sessionStorage.removeItem(TOKEN_KEY);
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

export function clearPlatformSession(): void {
  try {
    sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable */
  }
}

async function call<T>(
  method: string,
  path: string,
  options: { body?: unknown; query?: Record<string, string | number | undefined>; auth?: boolean } = {},
): Promise<{ data: T; raw: unknown }> {
  const session = options.auth === false ? null : loadPlatformSession();
  if (options.auth !== false && !session) {
    throw new ApiError({ status: 401, code: "UNAUTHORIZED", message: "Please sign in again." });
  }
  const search = new URLSearchParams();
  for (const [k, v] of Object.entries(options.query ?? {})) if (v !== undefined && v !== "") search.set(k, String(v));
  const url = `${API_BASE_URL}/v1/platform${path}${search.size ? `?${search}` : ""}`;
  const requestId = crypto.randomUUID();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response: Response;
  try {
    response = await fetch(url, {
      method,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        "X-Request-Id": requestId,
        ...(session ? { Authorization: `Bearer ${session.accessToken}` } : {}),
      },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new NetworkError({ requestId });
  } finally {
    clearTimeout(timer);
  }

  if (response.status === 204) return { data: undefined as T, raw: null };
  let payload: unknown = null;
  try {
    payload = await response.json();
  } catch {
    /* no JSON body (proxy error) */
  }
  if (!response.ok) {
    const envelope = payload as ErrorEnvelope | null;
    if (response.status === 401 && session) clearPlatformSession();
    throw new ApiError({
      status: response.status,
      code: envelope?.error?.code ?? "UNKNOWN_ERROR",
      message: envelope?.error?.message ?? "Something went wrong. Please try again.",
      details: envelope?.error?.details ?? [],
      reference: envelope?.error?.reference ?? null,
      requestId: envelope?.error?.request_id ?? response.headers.get("X-Request-Id") ?? requestId,
    });
  }
  return { data: (payload as { data: T }).data, raw: payload };
}

export const platformApi = {
  async login(username: string, password: string): Promise<void> {
    const { data } = await call<{
      access_token: string;
      expires_at: string;
      username: string;
      role: PlatformRole;
    }>(
      "POST",
      "/auth/login",
      { body: { username, password }, auth: false },
    );
    sessionStorage.setItem(
      TOKEN_KEY,
      JSON.stringify({
        accessToken: data.access_token,
        username: data.username,
        role: data.role,
        expiresAt: data.expires_at,
      }),
    );
  },
  async logout(): Promise<void> {
    try {
      await call("POST", "/auth/logout");
    } finally {
      clearPlatformSession();
    }
  },
  dashboard: async () => (await call<Dashboard>("GET", "/dashboard")).data,
  async listCompanies(query: { status?: string; q?: string; page?: number }) {
    const { raw } = await call<CompanyListItem[]>("GET", "/companies", {
      query: { ...query, per_page: 25 },
    });
    const env = raw as ListEnvelope<CompanyListItem>;
    return { items: env.data, pagination: env.pagination as PaginationMeta };
  },
  getCompany: async (id: string) => (await call<CompanyDetail>("GET", `/companies/${id}`)).data,
  act: async (id: string, action: string, body: Record<string, unknown>) =>
    (await call<CompanyDetail>("POST", `/companies/${id}/${action}`, { body })).data,
  patchSubscription: async (id: string, body: Record<string, unknown>) =>
    (await call<CompanyDetail>("PATCH", `/companies/${id}/subscription`, { body })).data,
  unlockAdmin: async (id: string) =>
    (await call<CompanyDetail>("POST", `/companies/${id}/admin/unlock`)).data,
  plans: async () => (await call<PlanItem[]>("GET", "/plans")).data,
  resendVerification: async (id: string) =>
    (await call<CompanyDetail>("POST", `/companies/${id}/admin/resend-verification`)).data,
  listAdmins: async () => (await call<PlatformAdminItem[]>("GET", "/admins")).data,
  createAdmin: async (username: string, password: string, role: PlatformRole) =>
    (await call<PlatformAdminItem>("POST", "/admins", { body: { username, password, role } })).data,
  setAdminStatus: async (id: string, enabled: boolean) =>
    (await call<PlatformAdminItem>("POST", `/admins/${id}/${enabled ? "enable" : "disable"}`)).data,
  resetAdminPassword: async (id: string, password: string) =>
    (await call<PlatformAdminItem>("POST", `/admins/${id}/reset-password`, { body: { password } })).data,
  async auditLog(query: { company_id?: string; action?: string; page?: number }) {
    const { raw } = await call<AuditEntry[]>("GET", "/audit-log", { query: { ...query, per_page: 25 } });
    const env = raw as ListEnvelope<AuditEntry>;
    return { items: env.data, pagination: env.pagination as PaginationMeta };
  },
  async emails(query: { status?: string; q?: string; company_id?: string; page?: number }) {
    const { raw } = await call<EmailLogItem[]>("GET", "/emails", { query: { ...query, per_page: 25 } });
    const env = raw as ListEnvelope<EmailLogItem>;
    return { items: env.data, pagination: env.pagination as PaginationMeta };
  },
  email: async (id: string) => (await call<EmailLogDetail>("GET", `/emails/${id}`)).data,
  resendEmail: async (id: string) =>
    (await call<{ result: EmailResendResult }>("POST", `/emails/${id}/resend`)).data.result,
  faceSetup: async () =>
    (await call<FaceComparisonSetup>("GET", "/face-comparisons/setup")).data,
  async faceComparisons(query: FaceComparisonQuery & { agreement?: string; page?: number }) {
    const { raw } = await call<FaceComparison[]>("GET", "/face-comparisons", {
      query: { ...query, per_page: 25 },
    });
    const env = raw as ListEnvelope<FaceComparison>;
    return { items: env.data, pagination: env.pagination as PaginationMeta };
  },
  faceSummary: async (query: FaceComparisonQuery) =>
    (await call<FaceComparisonSummary>("GET", "/face-comparisons/summary", { query: { ...query } })).data,
  labelFaceComparison: async (companyId: string, id: string, truth: FaceGroundTruth | null) =>
    (
      await call<FaceComparison>("PATCH", `/face-comparisons/${id}/ground-truth`, {
        query: { company_id: companyId },
        body: { ground_truth: truth },
      })
    ).data,
  logFiles: async () =>
    (await call<LogFiles>("GET", "/logs/files")).data,
  logEntries: async (query: {
    channel: string;
    level?: string;
    q?: string;
    request_id?: string;
    before?: string;
    limit?: number;
  }) => (await call<LogEntries>("GET", "/logs/entries", { query })).data,
  issues: async (query: { days: number; company_id?: string }) =>
    (await call<Issues>("GET", "/issues", { query })).data,
  health: async () => (await call<PlatformHealth>("GET", "/health")).data,
};

export type IssueKind = "server" | "job" | "app" | "email" | "slow";
export interface Issue {
  id: string;
  kind: IssueKind;
  severity: "error" | "warning";
  service: string;
  event: string;
  error: string | null;
  where: string | null;
  count: number;
  first_seen: string | null;
  last_seen: string | null;
  reference: string | null;
  request_id: string | null;
  companies: { id: string; name: string | null; count: number }[];
  count_without_company: number;
  users: number;
}
export interface Issues {
  enabled: boolean;
  since: string;
  issues: Issue[];
  truncated: boolean;
}
export interface HealthCheck {
  key: string;
  status: "ok" | "warning" | "problem" | "unknown";
  value: number | null;
  limit: number | null;
  at: string | null;
}
export interface PlatformHealth {
  checked_at: string;
  checks: HealthCheck[];
}

export interface LogFileInfo {
  channel: string;
  size_bytes: number;
  modified_at: string | null;
  backups: number;
}
export interface LogFiles {
  enabled: boolean;
  files: LogFileInfo[];
}
export type LogEntry = Record<string, unknown> & {
  timestamp?: string;
  level?: string;
  event?: string;
  request_id?: string;
};
export interface LogEntries {
  channel: string;
  entries: LogEntry[];
  next_before: string | null;
  truncated: boolean;
}
