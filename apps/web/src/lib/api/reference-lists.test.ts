import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/lib/api/client", () => ({ apiClient: { get: vi.fn() } }));

import { apiClient } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { referenceLists } from "@/lib/api/reference-lists";

const refuse = (status: number) =>
  vi.mocked(apiClient.get).mockRejectedValue(new ApiError({ status, code: "X", message: "x" }));

describe("referenceLists", () => {
  afterEach(() => vi.resetAllMocks());

  it("returns the list and names nothing when it loads", async () => {
    vi.mocked(apiClient.get).mockResolvedValue([{ id: "b1" }]);
    const lists = referenceLists();
    expect(await lists.load("/branches", "branches")).toEqual([{ id: "b1" }]);
    expect(lists.failed).toEqual([]);
  });

  it("names a list that failed or was refused", async () => {
    for (const status of [403, 500]) {
      refuse(status);
      const lists = referenceLists();
      expect(await lists.load("/branches", "branches")).toEqual([]);
      expect(lists.failed).toEqual(["branches"]);
    }
  });

  it("stays quiet on a read-only page only when the viewer may not read the list", async () => {
    refuse(403);
    const refused = referenceLists({ readOnly: true });
    await refused.load("/branches", "branches");
    expect(refused.failed).toEqual([]);

    refuse(500);
    const broken = referenceLists({ readOnly: true });
    await broken.load("/branches", "branches");
    expect(broken.failed).toEqual(["branches"]);
  });

  it("passes a cancelled request on", async () => {
    vi.mocked(apiClient.get).mockRejectedValue(new DOMException("gone", "AbortError"));
    await expect(referenceLists().load("/branches", "branches")).rejects.toThrow();
  });
});
