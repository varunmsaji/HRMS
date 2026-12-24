"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { FormField } from "@/components/common/form-field";
import { useToast } from "@/components/common/toast";
import type {
  PolicyBase,
  PolicyKindConfig,
  PolicyVersionBase,
} from "@/components/policy/policy-kind-config";
import { Button } from "@/components/ui/button";
import { DateInput } from "@/components/ui/date-input";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { apiClient } from "@/lib/api/client";
import { describeApiError } from "@/lib/api/errors";
import { addDays } from "@/lib/attendance/dashboard";

/** Confirms the recommended first policy: shows what it does, lets the user pick the start date,
 * then creates, publishes and assigns it company-wide in one request. Nothing is saved until the
 * user confirms, and the server records it like any other publish. Mount only while open. */
export function QuickSetupDialog<
  P extends PolicyBase,
  V extends PolicyVersionBase,
  F extends { effectiveFrom: string },
  E extends object,
  C,
>({
  config,
  today,
  onCancel,
}: {
  config: PolicyKindConfig<P, V, F, E, C>;
  today: string;
  onCancel: () => void;
}) {
  const router = useRouter();
  const { toast } = useToast();
  const quick = config.quickSetup;
  const template = config.templates.find((t) => t.key === quick?.templateKey);
  const [effectiveFrom, setEffectiveFrom] = useState(
    addDays(today, -(quick?.startDaysBeforeToday ?? 0)),
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!quick || !template) return null;

  async function confirm() {
    if (!quick || !template) return;
    if (!effectiveFrom) {
      setError("Rules start on is required.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const data = await apiClient.post<{ policy: P }>(`${config.path}/setup`, {
        name: template.defaultName,
        rules: config.toPayload({ ...template.values, effectiveFrom }),
        publish: true,
        publish_reason: "Recommended setup",
        assign: { scope_type: "COMPANY", scope_id: null, expected_version: null },
      });
      toast({ title: "Policy published", variant: "success" });
      router.push(`/app${config.path}/${data.policy.id}`);
    } catch (err) {
      setError(`Nothing was saved. ${describeApiError(err)}`);
      setSaving(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => (!open && !saving ? onCancel() : null)}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{quick.buttonLabel}</DialogTitle>
          <DialogDescription>
            This publishes &ldquo;{template.defaultName}&rdquo; and applies it to the whole
            company. Published rules can&apos;t be edited, but you can publish new ones any time.
          </DialogDescription>
        </DialogHeader>
        <ul className="list-disc space-y-1 pl-5 text-sm text-foreground-secondary">
          {quick.summary.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
        <FormField
          id="quick-setup-effective-from"
          label="Rules start on"
          required
          description="Corrections for days before this date won't match this policy."
        >
          <DateInput value={effectiveFrom} onChange={(e) => setEffectiveFrom(e.target.value)} />
        </FormField>
        {effectiveFrom && effectiveFrom < today ? (
          <p className="text-sm text-warning">This starts in the past.</p>
        ) : null}
        <p className="text-sm text-foreground-secondary">
          Want to change something first? Cancel and use &ldquo;Add Policy&rdquo; to start from the
          Recommended template and edit it.
        </p>
        {error ? <p className="text-sm text-danger">{error}</p> : null}
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onCancel} disabled={saving}>
            Cancel
          </Button>
          <Button type="button" onClick={() => void confirm()} disabled={saving}>
            {saving ? "Publishing…" : "Publish for the whole company"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
