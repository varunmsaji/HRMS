// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import { GET } from "@/app/company-logo/[id]/route";

const ID = "3f2b8c1e-0000-4000-8000-000000000001";
const get = (id: string) => GET(new Request("http://x/"), { params: Promise.resolve({ id }) });

function upstream(body: string, type: string, status = 200) {
  const mock = vi.fn().mockResolvedValue(new Response(body, { status, headers: { "Content-Type": type } }));
  vi.stubGlobal("fetch", mock);
  return mock;
}

afterEach(() => vi.unstubAllGlobals());

describe("company logo address", () => {
  it("passes the image through", async () => {
    const mock = upstream("png-bytes", "image/png");
    const response = await get(ID);
    expect(response.status).toBe(200);
    expect(response.headers.get("Content-Type")).toBe("image/png");
    expect(await response.text()).toBe("png-bytes");
    expect(mock.mock.calls[0]![0]).toMatch(new RegExp(`/v1/public/companies/${ID}/logo$`));
  });

  it("never calls the API for something that is not a company id", async () => {
    const mock = upstream("x", "image/png");
    expect((await get("../../auth/me")).status).toBe(404);
    expect(mock).not.toHaveBeenCalled();
  });

  it("never serves anything but an image, and does not cache a failure", async () => {
    upstream("<script>", "text/html");
    const html = await get(ID);
    expect(html.status).toBe(502);
    expect(html.headers.get("Cache-Control")).toBe("no-store");
    upstream("{}", "application/json", 404);
    expect((await get(ID)).status).toBe(404);
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("down")));
    expect((await get(ID)).status).toBe(502);
  });
});
