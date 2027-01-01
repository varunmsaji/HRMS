import { describe, expect, it } from "vitest";

import type { ErrorDetail } from "@/lib/api/types";
import {
  ApiError,
  describeApiError,
  describeLifecycleError,
  describeRefusal,
  errorReference,
  isRetryableError,
  NetworkError,
} from "@/lib/api/errors";
import { compensationInfoToPayload, validateCompensationInfo } from "@/lib/onboarding/public-wizard";

function apiError(status: number, code: string, message: string, detail?: Partial<ErrorDetail>) {
  return new ApiError({ status, code, message, details: detail ? [detail as ErrorDetail] : [] });
}

describe("describeLifecycleError", () => {
  it("explains a master record that active employees still depend on", () => {
    const err = apiError(409, "MASTER_DATA_HAS_ACTIVE_EMPLOYEES", "blocked", {
      field: "is_active",
      code: "MASTER_DATA_HAS_ACTIVE_EMPLOYEES",
      message: "blocked",
      context: { kind: "branch", active_employee_count: 3 },
    });
    const text = describeLifecycleError(err);
    expect(text).toContain("branch");
    expect(text).toContain("3 active employees are");
    expect(text).toContain("Reassign them first");
  });

  it("uses the singular for a single employee", () => {
    const err = apiError(409, "MASTER_DATA_HAS_ACTIVE_EMPLOYEES", "x", {
      code: "MASTER_DATA_HAS_ACTIVE_EMPLOYEES",
      context: { kind: "grade", active_employee_count: 1 },
    });
    expect(describeLifecycleError(err)).toContain("1 active employee is");
  });

  it("surfaces the inactive-master message", () => {
    const msg = "branch_id references an inactive branch; choose an active one";
    const err = apiError(422, "INACTIVE_MASTER_DATA", msg, { code: "INACTIVE_BRANCH", message: msg });
    expect(describeLifecycleError(err)).toBe(msg);
  });

  it("names the company currency on a compensation currency mismatch", () => {
    const err = apiError(422, "COMPENSATION_CURRENCY_MISMATCH", "m", {
      code: "COMPENSATION_CURRENCY_MISMATCH",
      message: "currency must match the company currency (INR)",
    });
    expect(describeLifecycleError(err)).toContain("(INR)");
  });

  it("falls back to the validation detail, then the message", () => {
    expect(
      describeLifecycleError(apiError(422, "VALIDATION_ERROR", "bad", { code: "x", message: "CTC must be greater than 0" })),
    ).toBe("CTC must be greater than 0");
    expect(describeLifecycleError(apiError(500, "INTERNAL", "boom"))).toBe("boom");
  });
});

describe("onboarding compensation currency", () => {
  it("does not hard-code a currency: blank is omitted so the server uses the company's", () => {
    expect(compensationInfoToPayload({ annualCtc: "1000", currency: "" })).toEqual({
      annual_ctc_minor: 100000,
    });
    expect(compensationInfoToPayload({ annualCtc: "1000", currency: "usd" })).toEqual({
      annual_ctc_minor: 100000,
      currency: "USD",
    });
    expect(validateCompensationInfo({ annualCtc: "1000", currency: "" })).toEqual({});
  });
});

describe("support references and retryability", () => {
  it("adds the reference only to server and connectivity failures", () => {
    const server = new ApiError({ status: 500, code: "INTERNAL_ERROR", message: "An unexpected error occurred", requestId: "r-500" });
    const offline = new NetworkError({ requestId: "r-0" });
    const conflict = new ApiError({ status: 409, code: "CONFLICT", message: "Already exists", requestId: "r-409" });
    const noId = new ApiError({ status: 500, code: "INTERNAL_ERROR", message: "Boom" });

    expect(describeApiError(server)).toBe("An unexpected error occurred (Reference: r-500)");
    expect(errorReference(offline)).toBe("r-0");
    expect(describeApiError(conflict)).toBe("Already exists");
    expect(describeApiError(noId)).toBe("Boom");
  });

  it("never shows the message of a non-API error", () => {
    const text = describeApiError(new TypeError("Cannot read properties of undefined (reading 'secret')"));
    expect(text).toBe("Something went wrong. Please try again.");
    expect(describeApiError("raw string")).toBe("Something went wrong. Please try again.");
  });

  it("shows the server's short reference for a 5xx, falling back to the request id", () => {
    const withRef = new ApiError({ status: 500, code: "INTERNAL_ERROR", message: "An unexpected error occurred", requestId: "uuid-1", reference: "ERR-1A2B3C4D" });
    const noRef = new ApiError({ status: 502, code: "BAD_GATEWAY", message: "x", requestId: "uuid-2" });
    const client = new ApiError({ status: 422, code: "X", message: "Bad", requestId: "uuid-3", reference: "ERR-IGNORED0" });
    expect(describeApiError(withRef)).toBe("An unexpected error occurred (Reference: ERR-1A2B3C4D)");
    expect(errorReference(noRef)).toBe("uuid-2");
    expect(errorReference(client)).toBeNull();
  });

  it("only treats no-response, gateway and rate-limit failures as retryable", () => {
    const make = (status: number) => new ApiError({ status, code: "X", message: "x" });
    expect(isRetryableError(new NetworkError())).toBe(true);
    expect([502, 503, 504, 429].map((s) => isRetryableError(make(s)))).toEqual([true, true, true, true]);
    expect([400, 401, 403, 409, 422, 500].map((s) => isRetryableError(make(s)))).toEqual([
      false, false, false, false, false, false,
    ]);
    expect(isRetryableError(new Error("x"))).toBe(false);
  });
});

describe("describeRefusal", () => {
  it("says who can change a person's own pay instead of a plain refusal", () => {
    const own = apiError(403, "OWN_RECORD_CHANGE_NOT_ALLOWED", "Ask another HR administrator.");
    expect(describeRefusal(own)).toBe("Ask another HR administrator.");
    expect(describeRefusal(apiError(403, "PERMISSION_DENIED", "Permission X is required"))).toBe(
      "You don't have permission to do that",
    );
  });
});
