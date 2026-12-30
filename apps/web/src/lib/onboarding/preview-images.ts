import { reportHandledError } from "@/lib/observability/report-client-error";

/** The email preview runs in a fully sandboxed frame, where the content policy's `'self'` matches
 * nothing and only `data:` images load. This puts the email's logos, which this app serves, into
 * the preview's HTML so the sandbox can stay as strict as it is. The email that is sent keeps the
 * plain addresses. An image that can't be fetched is left alone and shows its alt text. */
export async function inlineOwnImages(html: string, origin = window.location.origin) {
  const sources = new Set(
    [...html.matchAll(/<img src="([^"]+)"/g)]
      .map((match) => match[1]!)
      .filter((source) => source.startsWith(`${origin}/`)),
  );
  let result = html;
  await Promise.all(
    [...sources].map(async (source) => {
      try {
        const response = await fetch(source, { credentials: "omit" });
        const type = response.headers.get("Content-Type") ?? "";
        if (!response.ok || !/^image\/(png|jpeg)$/.test(type)) return;
        const bytes = new Uint8Array(await response.arrayBuffer());
        let binary = "";
        for (const byte of bytes) binary += String.fromCharCode(byte);
        result = result.replaceAll(`<img src="${source}"`, `<img src="data:${type};base64,${btoa(binary)}"`);
      } catch (err) {
        reportHandledError(err);
      }
    }),
  );
  return result;
}
