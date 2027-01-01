import type { ErrorDetail } from "@/lib/api/types";
import { reportHandledError } from "@/lib/observability/report-client-error";

/** Thrown for every non-2xx API response and for network failures (status 0). */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: ErrorDetail[];
  readonly requestId: string | null;
  /** Short support reference the server logged for a 5xx (`ERR-1A2B3C4D`), when it sent one. */
  readonly reference: string | null;

  constructor(params: {
    status: number;
    code: string;
    message: string;
    details?: ErrorDetail[];
    requestId?: string | null;
    reference?: string | null;
  }) {
    super(params.message);
    this.name = "ApiError";
    this.status = params.status;
    this.code = params.code;
    this.details = params.details ?? [];
    this.requestId = params.requestId ?? null;
    this.reference = params.reference ?? null;
  }
}

/**
 * The request never produced an HTTP response (status 0). `code` says why:
 * - `NETWORK_ERROR` — the server could not be reached (DNS, refused, CORS-blocked);
 * - `OFFLINE` — the browser reports no connectivity at all;
 * - `REQUEST_TIMEOUT` — no response within the client's timeout. For a write the outcome is
 *   unknown: the server may have applied it, so callers must not resubmit blindly.
 * `requestId` is the id this client sent, so support can still find the attempt in server logs.
 */
export class NetworkError extends ApiError {
  constructor(params: { code?: string; message?: string; requestId?: string | null } = {}) {
    super({
      status: 0,
      code: params.code ?? "NETWORK_ERROR",
      message: params.message ?? "Could not reach the server. Check your connection and try again.",
      requestId: params.requestId ?? null,
    });
    this.name = "NetworkError";
  }
}

export function offlineError(requestId: string | null): NetworkError {
  return new NetworkError({
    code: "OFFLINE",
    message: "You appear to be offline. Check your connection and try again.",
    requestId,
  });
}

export function timeoutError(requestId: string | null, isWrite: boolean): NetworkError {
  return new NetworkError({
    code: "REQUEST_TIMEOUT",
    message: isWrite
      ? "The server took too long to respond. Your change may or may not have been saved — refresh to check before trying again."
      : "The server took too long to respond. Please try again.",
    requestId,
  });
}

/**
 * FastAPI's own `RequestValidationError` handler joins Pydantic's `loc` tuple with "." (e.g.
 * "body.admin_password"), while `AppError`s raised directly from service code use the bare
 * field name (e.g. "admin_password" — see `organisation/service.py`'s weak-password check).
 * Matching on the last dot-segment handles both without the caller needing to know which path
 * produced the error.
 */
/**
 * Like `getFieldError`, but matches the *tail* of the dotted path, so `contact.email` and
 * `address.country_code` can be told apart from a top-level `country_code`. A detail whose path
 * is `body.contact.email` matches `("contact", "email")`.
 */
export function getNestedFieldError(details: ErrorDetail[], ...path: string[]): string | undefined {
  const wanted = path.join(".");
  return details.find((detail) => {
    if (!detail.field) return false;
    return detail.field === wanted || detail.field.endsWith(`.${wanted}`);
  })?.message;
}

export function getFieldError(details: ErrorDetail[], field: string): string | undefined {
  return details.find((detail) => {
    if (!detail.field) return false;
    const segments = detail.field.split(".");
    return segments[segments.length - 1] === field;
  })?.message;
}

/** Extract the current resource from a STALE_RESOURCE error, when provided by the API. */
export function getStaleResourceCurrent<T>(error: ApiError): T | null {
  const detail = error.details.find((item) => item.code === "STALE_RESOURCE");
  const context = detail?.context;
  if (!context || typeof context !== "object") return null;
  const current = (context as { current?: unknown }).current;
  return current && typeof current === "object" ? (current as T) : null;
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

/**
 * The support reference for a failure the user cannot fix themselves (a server error or no
 * response at all) — the request id the API logged it under. `null` for ordinary 4xx outcomes
 * (validation, permission, conflict), which the message already explains.
 */
export function errorReference(error: unknown): string | null {
  if (!isApiError(error)) return null;
  if (error.status !== 0 && error.status < 500) return null;
  // The server's short reference when it sent one; otherwise the request id (network failures,
  // proxy errors and older servers have no reference).
  return error.reference ?? error.requestId;
}

/** True when repeating the *same read* is reasonable: no response, a gateway/availability
 * failure, or rate limiting. Never use this to resubmit a write automatically. */
export function isRetryableError(error: unknown): boolean {
  if (!isApiError(error)) return false;
  return error.status === 0 || error.status === 429 || [502, 503, 504].includes(error.status);
}

/** A human-readable fallback for surfaces that just need one line of text (toasts, banners).
 * Server and connectivity failures carry their support reference. */
export function describeApiError(error: unknown): string {
  if (isApiError(error)) {
    const reference = errorReference(error);
    return reference ? `${error.message} (Reference: ${reference})` : error.message;
  }
  // Never the message of a non-API error (a TypeError, a library failure): it can hold internals.
  // The user sees only the line below, so report it or nobody will ever know.
  reportHandledError(error);
  return "Something went wrong. Please try again.";
}

/** {@link describeApiError} for an error state that may be empty: the fallback when there is no
 * error, otherwise the safe text (with the support reference for a server failure). */
export function describeError(error: ApiError | null | undefined, fallback: string): string {
  return error ? describeApiError(error) : fallback;
}

/**
 * Human-readable text for the employee-lifecycle rejections: an assignment pointing at an
 * inactive master record (`INACTIVE_<KIND>`, 422), deactivating a master record active employees
 * still depend on (`MASTER_DATA_HAS_ACTIVE_EMPLOYEES`, 409), a compensation in a currency other
 * than the company's (`COMPENSATION_CURRENCY_MISMATCH`, 422) and a non-positive CTC. Anything
 * else falls back to {@link describeApiError}.
 */
export function describeLifecycleError(error: unknown): string {
  if (!isApiError(error)) return describeApiError(error);
  const detail = error.details[0];
  const code = detail?.code ?? error.code;

  if (code === "MASTER_DATA_HAS_ACTIVE_EMPLOYEES") {
    const context = detail?.context as { kind?: string; active_employee_count?: number } | undefined;
    const kind = context?.kind ?? "record";
    const count = context?.active_employee_count;
    const who =
      typeof count === "number"
        ? `${count} active employee${count === 1 ? " is" : "s are"}`
        : "Active employees are";
    return `This ${kind} can't be deactivated: ${who} still assigned to it. Reassign them first, then try again.`;
  }
  if (code.startsWith("INACTIVE_")) {
    return detail?.message ?? "That selection is inactive. Choose an active one.";
  }
  if (code === "COMPENSATION_CURRENCY_MISMATCH") {
    return detail?.message
      ? `Compensation must be in the company currency — ${detail.message}.`
      : "Compensation must be in the company's currency.";
  }
  if (error.status === 422 && detail?.message) return detail.message;
  return describeApiError(error);
}

/**
 * The line for a refused (403) change. Usually the person lacks the permission; when they tried
 * to change their own pay, bank or job details (`OWN_RECORD_CHANGE_NOT_ALLOWED`) the server says
 * who can do it instead, so that is shown.
 */
export function describeRefusal(error: ApiError): string {
  return error.code === "OWN_RECORD_CHANGE_NOT_ALLOWED"
    ? describeApiError(error)
    : "You don't have permission to do that";
}
