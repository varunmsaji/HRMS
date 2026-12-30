/** Turns the file an admin picks into the small image stored as the company logo.
 *
 * The logo is saved as a `data:` URI: the content policy (`lib/security/csp.ts`) allows no other
 * image host, so a logo at a web address could never be shown. */

/** Same limit as the API (`COMPANY_LOGO_MAX_BYTES`). */
export const LOGO_MAX_BYTES = 48 * 1024;
export const LOGO_ACCEPT = "image/png,image/jpeg,image/webp";
const LOGO_MAX_SOURCE_BYTES = 10 * 1024 * 1024;
const UNREADABLE = "This file could not be read as an image. Choose a PNG, JPG or WebP file.";

/** Largest boxes first; a detailed logo steps down until it fits the limit. */
const BOXES = [
  [480, 160],
  [360, 120],
  [240, 80],
] as const;

export function isUploadedLogo(value: string | null | undefined): value is string {
  return Boolean(value?.startsWith("data:image/"));
}

/** Size inside the box, keeping the shape and never enlarging. */
export function fitWithin(width: number, height: number, maxWidth: number, maxHeight: number) {
  const scale = Math.min(1, maxWidth / width, maxHeight / height);
  return {
    width: Math.max(1, Math.round(width * scale)),
    height: Math.max(1, Math.round(height * scale)),
  };
}

/** Bytes held by a base64 `data:` URI. */
export function dataUriBytes(uri: string): number {
  const encoded = uri.slice(uri.indexOf(",") + 1);
  const padding = encoded.endsWith("==") ? 2 : encoded.endsWith("=") ? 1 : 0;
  return (encoded.length * 3) / 4 - padding;
}

/** The logo, or a `problem` to show the admin. */
export type LogoResult = { logo: string } | { problem: string };

export async function fileToLogo(file: File): Promise<LogoResult> {
  if (!LOGO_ACCEPT.split(",").includes(file.type)) return { problem: UNREADABLE };
  if (file.size > LOGO_MAX_SOURCE_BYTES) return { problem: "Choose an image smaller than 10 MB." };

  let bitmap: ImageBitmap;
  try {
    // Not an <img> with a blob: address, which the content policy blocks.
    bitmap = await createImageBitmap(file);
  } catch {
    return { problem: UNREADABLE };
  }
  try {
    for (const [maxWidth, maxHeight] of BOXES) {
      const size = fitWithin(bitmap.width, bitmap.height, maxWidth, maxHeight);
      const canvas = document.createElement("canvas");
      canvas.width = size.width;
      canvas.height = size.height;
      const context = canvas.getContext("2d");
      if (!context) return { problem: UNREADABLE };
      context.imageSmoothingQuality = "high";
      context.drawImage(bitmap, 0, 0, size.width, size.height);
      // PNG keeps a transparent background, which a logo usually has.
      const uri = canvas.toDataURL("image/png");
      if (dataUriBytes(uri) <= LOGO_MAX_BYTES) return { logo: uri };
    }
  } finally {
    bitmap.close();
  }
  return { problem: "This image is too detailed to use as a logo. Try a simpler version." };
}
