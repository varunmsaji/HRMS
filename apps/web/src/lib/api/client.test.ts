import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { isAbortError } from "@/hooks/use-latest-request";
import { apiClient } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { reportClientError } from "@/lib/observability/report-client-error";
import { loadSession, saveSession, SESSION_EXPIRED_EVENT, type StoredSession } from "@/lib/auth/token-storage";

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

const SAMPLE_SESSION: StoredSession = {
  accessToken: "access-1",
  companyId: "company-1",
  companies: [],
  expiresAt: Date.now() + 60_000,
};

// The real reporter sends its own `fetch`, which would consume the responses these tests queue.
vi.mock("@/lib/observability/report-client-error", () => ({
  reportClientError: vi.fn(),
  reportHandledError: vi.fn(),
}));

describe("apiClient", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("unwraps a successful DataEnvelope and attaches auth headers", async () => {
    saveSession(SAMPLE_SESSION);
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ data: { hello: "world" }, meta: { request_id: "r1" } }));
    vi.stubGlobal("fetch", fetchMock);

    const result = await apiClient.get<{ hello: string }>("/some/path");

    expect(result).toEqual({ hello: "world" });
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit & { headers: Record<string, string> }];
    expect(init.headers.Authorization).toBe("Bearer access-1");
    expect(init.headers["X-Company-Id"]).toBe("company-1");
  });

  it("throws an ApiError built from the error envelope on a non-2xx response", async () => {
    saveSession(SAMPLE_SESSION);
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        jsonResponse(
          { error: { code: "CONFLICT", message: "Already exists", details: [], request_id: "r1" } },
          409,
        ),
      ),
    );

    await expect(apiClient.get("/some/path")).rejects.toMatchObject({
      status: 409,
      code: "CONFLICT",
      message: "Already exists",
    });
  });

  it("refreshes once on a 401 and retries the original request", async () => {
    saveSession(SAMPLE_SESSION);
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        jsonResponse({ error: { code: "INVALID_TOKEN", message: "expired", details: [], request_id: "r1" } }, 401),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          data: {
            access_token: "access-2",
            token_type: "Bearer",
            expires_in_minutes: 15,
            company_id: "company-1",
            companies: [],
          },
          meta: { request_id: "r2" },
        }),
      )
      .mockResolvedValueOnce(jsonResponse({ data: { ok: true }, meta: { request_id: "r3" } }));
    vi.stubGlobal("fetch", fetchMock);

    const result = await apiClient.get<{ ok: boolean }>("/protected");

    expect(result).toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(loadSession()?.accessToken).toBe("access-2");
  });

  it("clears the session and dispatches session-expired when refresh also fails", async () => {
    saveSession(SAMPLE_SESSION);
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        jsonResponse({ error: { code: "INVALID_TOKEN", message: "expired", details: [], request_id: "r1" } }, 401),
      )
      .mockResolvedValueOnce(
        jsonResponse({ error: { code: "INVALID_TOKEN", message: "invalid", details: [], request_id: "r2" } }, 401),
      );
    vi.stubGlobal("fetch", fetchMock);

    const expiredHandler = vi.fn();
    window.addEventListener(SESSION_EXPIRED_EVENT, expiredHandler);

    await expect(apiClient.get("/protected")).rejects.toBeInstanceOf(ApiError);
    expect(loadSession()).toBeNull();
    expect(expiredHandler).toHaveBeenCalledTimes(1);

    window.removeEventListener(SESSION_EXPIRED_EVENT, expiredHandler);
  });

  it.each([
    ["a server fault", () => Promise.resolve(jsonResponse(null, 503))],
    ["rate limiting", () => Promise.resolve(jsonResponse(null, 429))],
    ["a lost connection", () => Promise.reject(new TypeError("Failed to fetch"))],
  ])("keeps the session when the refresh fails through %s, and recovers on the next try", async (_name, failRefresh) => {
    saveSession(SAMPLE_SESSION);
    const unauthorised = () =>
      Promise.resolve(
        jsonResponse({ error: { code: "INVALID_TOKEN", message: "expired", details: [], request_id: "r1" } }, 401),
      );
    const fetchMock = vi.fn().mockImplementationOnce(unauthorised).mockImplementationOnce(failRefresh);
    vi.stubGlobal("fetch", fetchMock);
    const expiredHandler = vi.fn();
    window.addEventListener(SESSION_EXPIRED_EVENT, expiredHandler);

    await expect(apiClient.get("/protected")).rejects.toMatchObject({ status: 0, code: "NETWORK_ERROR" });
    expect(loadSession()).toEqual(SAMPLE_SESSION);
    expect(expiredHandler).not.toHaveBeenCalled();

    fetchMock
      .mockImplementationOnce(unauthorised)
      .mockResolvedValueOnce(
        jsonResponse({
          data: { access_token: "access-2", token_type: "Bearer", expires_in_minutes: 15, company_id: "company-1", companies: [] },
          meta: { request_id: "r2" },
        }),
      )
      .mockResolvedValueOnce(jsonResponse({ data: { ok: true }, meta: { request_id: "r3" } }));
    await expect(apiClient.get("/protected")).resolves.toEqual({ ok: true });
    expect(loadSession()?.accessToken).toBe("access-2");

    window.removeEventListener(SESSION_EXPIRED_EVENT, expiredHandler);
  });

  it("SEC-06: sends credentials: include so the HttpOnly refresh cookie travels cross-origin", async () => {
    saveSession(SAMPLE_SESSION);
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ data: { hello: "world" }, meta: { request_id: "r1" } }));
    vi.stubGlobal("fetch", fetchMock);

    await apiClient.get<{ hello: string }>("/some/path");

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(init.credentials).toBe("include");
  });

  it("rejects with an AbortError (not an ApiError) when the caller cancels", async () => {
    saveSession(SAMPLE_SESSION);
    const fetchMock = vi.fn(
      (_url: string, init: RequestInit) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => reject(new TypeError("aborted")));
        }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();

    const pending = apiClient.get("/some/path", { signal: controller.signal }).catch((e: unknown) => e);
    controller.abort();

    const error = await pending;
    expect(isAbortError(error)).toBe(true);
    expect(error).not.toBeInstanceOf(ApiError);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("keeps the request id it sent on a network failure, so support can find the attempt", async () => {
    saveSession(SAMPLE_SESSION);
    const fetchMock = vi.fn().mockRejectedValueOnce(new TypeError("network down"));
    vi.stubGlobal("fetch", fetchMock);

    const error = await apiClient.get("/some/path").catch((e: unknown) => e);
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const sent = (init.headers as Record<string, string>)["X-Request-Id"];
    expect(error).toMatchObject({ status: 0, code: "NETWORK_ERROR", requestId: sent });
  });

  it("reports OFFLINE when the browser has no connectivity", async () => {
    saveSession(SAMPLE_SESSION);
    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(new TypeError("offline")));
    const onLine = vi.spyOn(window.navigator, "onLine", "get").mockReturnValue(false);

    await expect(apiClient.get("/some/path")).rejects.toMatchObject({ status: 0, code: "OFFLINE" });
    onLine.mockRestore();
  });

  it("times out a hung request, says a write may have applied, and never retries it", async () => {
    vi.useFakeTimers();
    saveSession(SAMPLE_SESSION);
    const fetchMock = vi.fn(
      (_url: string, init: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
        }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const pending = apiClient.post("/leave-applications", { a: 1 }, { timeoutMs: 5_000 }).catch((e: unknown) => e);
    await vi.advanceTimersByTimeAsync(5_000);
    const error = await pending;
    vi.useRealTimers();

    expect(error).toMatchObject({ status: 0, code: "REQUEST_TIMEOUT" });
    expect((error as Error).message).toMatch(/may or may not have been saved/);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("keeps the server's 5xx reference, and never shows a bare status for a body-less error", async () => {
    saveSession(SAMPLE_SESSION);
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        jsonResponse(
          { error: { code: "INTERNAL_ERROR", message: "An unexpected error occurred", details: [], request_id: "r9", reference: "ERR-1A2B3C4D" } },
          500,
        ),
      ),
    );
    await expect(apiClient.get("/x")).rejects.toMatchObject({ status: 500, reference: "ERR-1A2B3C4D" });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({ ok: false, status: 500, json: async () => { throw new SyntaxError("x"); } } as unknown as Response),
    );
    const error = (await apiClient.get("/x").catch((e: unknown) => e)) as Error;
    expect(error.message).toBe("Something went wrong. Please try again.");
  });

  it("turns a proxy 502 without a JSON body into a readable, referenced error", async () => {
    saveSession(SAMPLE_SESSION);
    const fetchMock = vi.fn().mockResolvedValueOnce({
      ok: false,
      status: 502,
      json: async () => {
        throw new SyntaxError("not json");
      },
    } as unknown as Response);
    vi.stubGlobal("fetch", fetchMock);

    const error = await apiClient.get("/some/path").catch((e: unknown) => e);
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(error).toMatchObject({
      status: 502,
      code: "SERVICE_UNAVAILABLE",
      requestId: (init.headers as Record<string, string>)["X-Request-Id"],
    });
    expect((error as Error).message).toMatch(/temporarily unavailable/);
  });

  it("prefers the server's request id from the envelope, then the response header", async () => {
    saveSession(SAMPLE_SESSION);
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(
          jsonResponse({ error: { code: "INTERNAL_ERROR", message: "x", details: [], request_id: "srv-1" } }, 500),
        )
        .mockResolvedValueOnce({
          ok: false,
          status: 500,
          headers: new Headers({ "X-Request-Id": "hdr-2" }),
          json: async () => null,
        } as unknown as Response),
    );

    await expect(apiClient.get("/a")).rejects.toMatchObject({ requestId: "srv-1" });
    await expect(apiClient.get("/b")).rejects.toMatchObject({ requestId: "hdr-2" });
  });

  it("wraps a fetch rejection (offline/DNS failure) as a NetworkError", async () => {
    saveSession(SAMPLE_SESSION);
    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(new TypeError("network down")));

    await expect(apiClient.get("/some/path")).rejects.toMatchObject({
      status: 0,
      code: "NETWORK_ERROR",
    });
  });

  it("reports a failed call with its method and path", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(new Response("{}", { status: 500 })),
    );
    await expect(apiClient.get("/payslips", { authenticated: false })).rejects.toBeInstanceOf(ApiError);
    expect(reportClientError).toHaveBeenLastCalledWith(expect.any(ApiError), "api", {
      method: "GET",
      path: "/payslips",
    });
  });
});
