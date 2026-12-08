"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { apiClient } from "@/lib/api/client";
import { describeApiError, isApiError } from "@/lib/api/errors";
import {
  AUTOMATION_PATH,
  type AutomationRule,
  type AutomationTemplate,
  type DryRunResult,
} from "@/lib/automation/types";

/** Turning an automation on is its own step, with the day's expected reach shown first. */
export function EnableDialog({
  template,
  onClose,
  onEnabled,
  onStale,
}: {
  template: AutomationTemplate;
  onClose: () => void;
  onEnabled: (rule: AutomationRule) => void;
  onStale: () => void;
}) {
  const rule = template.rule;
  const [preview, setPreview] = useState<DryRunResult | null>(null);
  const [previewFailed, setPreviewFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    apiClient
      .post<DryRunResult>(`${AUTOMATION_PATH}/templates/${template.code}/dry-run`, {})
      .then((result) => {
        if (!cancelled) setPreview(result);
      })
      .catch(() => {
        if (!cancelled) setPreviewFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, [template.code]);

  async function enable() {
    if (!rule) return;
    setBusy(true);
    setError(null);
    try {
      onEnabled(
        await apiClient.post<AutomationRule>(`${AUTOMATION_PATH}/rules/${template.code}/enable`, undefined, {
          ifMatch: String(rule.version),
        }),
      );
    } catch (err) {
      if (isApiError(err) && err.code === "VERSION_CONFLICT") {
        setError("Someone else changed this automation. The latest settings have been loaded; please review them.");
        onStale();
      } else {
        setError(describeApiError(err));
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => (!open && !busy ? onClose() : null)}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Turn on “{template.title}”?</DialogTitle>
          <DialogDescription>
            From the next check, people will receive in-app notifications (and a phone notification where they use the
            app). It only sends reminders. It never approves, rejects, confirms or changes anything.
          </DialogDescription>
        </DialogHeader>
        <div className="text-sm text-foreground-secondary" aria-live="polite">
          {preview ? (
            <p>
              Based on today, <strong className="text-foreground">{preview.total}</strong>{" "}
              {preview.total === 1 ? "note" : "notes"} would be sent.
            </p>
          ) : previewFailed ? (
            <p>We could not work out today&apos;s reach, but you can still turn it on.</p>
          ) : (
            <p>Checking today&apos;s reach…</p>
          )}
        </div>
        {error ? (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        ) : null}
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button type="button" onClick={() => void enable()} disabled={busy || !rule}>
            {busy ? "Turning on…" : "Turn on"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
