"use client";

import { useRef, useState, type ChangeEvent } from "react";

import { Button } from "@/components/ui/button";
import { fileToLogo, isUploadedLogo, LOGO_ACCEPT } from "@/lib/company/logo-image";

/** Pick, preview or remove the company logo. The image is saved with the rest of the form. */
export function CompanyLogoField({
  value,
  error,
  onChange,
}: {
  value: string;
  error?: string;
  onChange: (value: string) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [reading, setReading] = useState(false);
  const uploaded = isUploadedLogo(value);
  const message = fileError ?? error;

  async function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // so picking the same file again still counts as a change
    if (!file) return;
    setFileError(null);
    setReading(true);
    const result = await fileToLogo(file);
    setReading(false);
    if ("problem" in result) setFileError(result.problem);
    else onChange(result.logo);
  }

  return (
    <div className="space-y-1.5" role="group" aria-labelledby="logo-label">
      <p id="logo-label" className="text-sm font-medium text-foreground">
        Company logo
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex h-16 w-40 items-center justify-center rounded-md border border-border bg-white p-2">
          {uploaded ? (
            // eslint-disable-next-line @next/next/no-img-element -- inline data: image
            <img src={value} alt="Company logo preview" className="max-h-full max-w-full object-contain" />
          ) : (
            <span className="text-xs text-slate-500">No logo uploaded</span>
          )}
        </div>
        <input
          ref={inputRef}
          type="file"
          accept={LOGO_ACCEPT}
          aria-label="Company logo file"
          className="sr-only"
          tabIndex={-1}
          onChange={(event) => void handleFile(event)}
        />
        <Button
          type="button"
          size="sm"
          variant="outline"
          disabled={reading}
          aria-invalid={Boolean(message)}
          aria-describedby="logo-help"
          onClick={() => inputRef.current?.click()}
        >
          {reading ? "Reading…" : uploaded ? "Replace" : "Upload logo"}
        </Button>
        {value ? (
          <Button
            type="button"
            size="sm"
            variant="ghost"
            disabled={reading}
            onClick={() => {
              setFileError(null);
              onChange("");
            }}
          >
            Remove
          </Button>
        ) : null}
      </div>
      {message ? (
        <p id="logo-help" role="alert" className="text-xs font-medium text-danger">
          {message}
        </p>
      ) : (
        <p id="logo-help" className="text-xs leading-relaxed text-foreground-muted">
          {value && !uploaded
            ? "The saved logo is a web address, which can't be shown here or to new joiners. Upload the image instead."
            : "PNG, JPG or WebP. Shown to new joiners on their onboarding page."}
        </p>
      )}
    </div>
  );
}
