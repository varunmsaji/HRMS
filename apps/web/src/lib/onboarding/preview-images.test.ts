import { afterEach, expect, it, vi } from "vitest";

import { inlineOwnImages } from "@/lib/onboarding/preview-images";

const ORIGIN = "https://app.example.com";
const image = (src: string) => `<img src="${src}" alt="x">`;

afterEach(() => vi.unstubAllGlobals());

it("embeds this app's images only, and leaves one that fails", async () => {
  const mock = vi.fn(async (url: string) =>
    url.endsWith("/missing.png")
      ? new Response(null, { status: 404 })
      : new Response("AB", { headers: { "Content-Type": "image/png" } }),
  );
  vi.stubGlobal("fetch", mock);
  const [own, missing, foreign] = [
    `${ORIGIN}/company-logo/1?v=2`,
    `${ORIGIN}/missing.png`,
    "https://app.example.com.evil.example/a.png",
  ];
  expect(await inlineOwnImages(image(own) + image(missing) + image(foreign), ORIGIN)).toBe(
    image("data:image/png;base64,QUI=") + image(missing) + image(foreign),
  );
  expect(mock).toHaveBeenCalledTimes(2);
});
