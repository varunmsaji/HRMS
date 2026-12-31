"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { describeApiError } from "@/lib/api/errors";
import { platformApi, type EmailLogItem, type EmailResendResult } from "@/lib/platform/api";

/** With these the provider may have taken the message before the attempt was marked as failed. */
const MAYBE_DELIVERED = new Set(["timeout", "network", "provider_error"]);

export function ResendDialog({
  email,
  onClose,
  onDone,
}: {
  email: EmailLogItem;
  onClose: () => void;
  onDone: (result: EmailResendResult) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      onDone(await platformApi.resendEmail(email.id));
    } catch (e) {
      setError(describeApiError(e));
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Send this email again?</DialogTitle>
          <DialogDescription>
            “{email.subject}” will be sent to {email.recipient}. Sending failed on{" "}
            {new Date(email.created_at).toLocaleString()}, so check that it is still useful.
          </DialogDescription>
        </DialogHeader>
        {email.failure_class && MAYBE_DELIVERED.has(email.failure_class) ? (
          <p className="text-sm text-foreground-secondary">
            The failed attempt may have arrived even though it is marked as failed. If so, they will get
            this email twice.
          </p>
        ) : null}
        {error ? (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        ) : null}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button disabled={busy} onClick={() => void submit()}>
            {busy ? "Sending…" : "Send again"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
