/** `GET /company-logo/{company id}` - the uploaded company logo as an image, for invitation emails.
 *
 * Emails need a public address, and this app's own is the one the API already puts in them (it is
 * also the only image origin the email preview's content policy allows). */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const IMAGE_TYPES = new Set(["image/png", "image/jpeg"]);

const failure = (status: number) =>
  new Response(null, { status, headers: { "Cache-Control": "no-store" } });

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!UUID.test(id)) return failure(404);

  let upstream: Response;
  try {
    upstream = await fetch(`${API_BASE_URL}/v1/public/companies/${id}/logo`, {
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    return failure(502);
  }
  if (upstream.status === 404) return failure(404);
  const type = upstream.headers.get("Content-Type") ?? "";
  if (!upstream.ok || !IMAGE_TYPES.has(type)) return failure(502);
  return new Response(await upstream.arrayBuffer(), {
    headers: { "Content-Type": type, "Cache-Control": "public, max-age=3600" },
  });
}
