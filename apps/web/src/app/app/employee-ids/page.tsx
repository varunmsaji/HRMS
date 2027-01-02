"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ErrorState } from "@/components/common/error-state";
import { FormField } from "@/components/common/form-field";
import { LoadingState } from "@/components/common/loading-state";
import { PageHeader } from "@/components/common/page-header";
import { useToast } from "@/components/common/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/api/client";
import { ApiError, describeApiError } from "@/lib/api/errors";
import { usePermissions } from "@/lib/auth/use-permissions";
import {
  EMPLOYEE_ID_NUMBER_MAX_LENGTH,
  EMPLOYEE_ID_PREFIX_MAX_LENGTH,
  validateIdFormat,
  type EmployeeIdSequence,
} from "@/lib/employee/id-sequence";

const PREVIEW_DELAY_MS = 300;

export default function EmployeeIdsPage() {
  const { toast } = useToast();
  const { can } = usePermissions();
  const canManage = can("ORG.COMPANY.MANAGE");

  const [saved, setSaved] = useState<EmployeeIdSequence | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);
  const [prefix, setPrefix] = useState("");
  const [nextNumber, setNextNumber] = useState("");
  const [fetched, setFetched] = useState<{
    query: string;
    sequence?: EmployeeIdSequence;
    error?: string;
  } | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [saving, setSaving] = useState(false);

  const show = useCallback((sequence: EmployeeIdSequence) => {
    setSaved(sequence);
    setPrefix(sequence.prefix);
    setNextNumber(sequence.next_number);
  }, []);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      show(await apiClient.get<EmployeeIdSequence>("/employees/id-sequence"));
    } catch (err) {
      setLoadError(err);
    }
  }, [show]);

  useEffect(() => {
    void load();
  }, [load]);

  const errors = validateIdFormat(prefix, nextNumber);
  const valid = !errors.prefix && !errors.nextNumber;
  const changed = saved !== null && (prefix !== saved.prefix || nextNumber !== saved.next_number);

  const query = new URLSearchParams({ prefix, next_number: nextNumber }).toString();

  useEffect(() => {
    if (!changed || !valid) return;
    let cancelled = false;
    const timer = setTimeout(() => {
      apiClient
        .get<EmployeeIdSequence>(`/employees/id-sequence/preview?${query}`)
        .then((sequence) => {
          if (!cancelled) setFetched({ query, sequence });
        })
        .catch((err) => {
          if (!cancelled) setFetched({ query, error: describeApiError(err) });
        });
    }, PREVIEW_DELAY_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [changed, valid, query]);

  // Only the answer for what is in the boxes now counts, never one for an earlier keystroke.
  const answer = fetched?.query === query ? fetched : null;
  const preview = !valid ? null : changed ? (answer?.sequence ?? null) : saved;

  async function handleSave() {
    setSaving(true);
    try {
      const updated = await apiClient.put<EmployeeIdSequence>("/employees/id-sequence", {
        prefix,
        next_number: nextNumber,
      });
      show(updated);
      toast({
        title: "Employee ID format saved",
        description: `The next employee will get ${updated.next_codes[0]}.`,
        variant: "success",
      });
    } catch (err) {
      toast({ title: "Could not save the format", description: describeApiError(err), variant: "danger" });
    } finally {
      setSaving(false);
      setConfirming(false);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (changed && preview) setConfirming(true);
  }

  return (
    <div className="space-y-6">
      <PageHeader
        backHref="/app/settings/organisation"
        backLabel="Company & structure"
        title="Employee IDs"
        description="How new employees are numbered. IDs people already have don't change."
      />
      <Card>
        <CardContent className="pt-6">
          {loadError ? (
            <ErrorState
              message={
                loadError instanceof ApiError && loadError.status === 403
                  ? "You do not have permission to view this setting."
                  : describeApiError(loadError)
              }
              onRetry={() => void load()}
            />
          ) : !saved ? (
            <LoadingState label="Loading employee ID format…" />
          ) : (
            <form onSubmit={handleSubmit} noValidate className="space-y-5">
              <div className="grid grid-cols-1 gap-4 sm:max-w-xl sm:grid-cols-2">
                <FormField
                  id="id-prefix"
                  label="Prefix"
                  error={errors.prefix}
                  description="What every ID starts with, such as SS-. Can be empty."
                >
                  <Input
                    value={prefix}
                    maxLength={EMPLOYEE_ID_PREFIX_MAX_LENGTH}
                    autoComplete="off"
                    disabled={!canManage || saving}
                    onChange={(e) => setPrefix(e.target.value)}
                  />
                </FormField>
                <FormField
                  id="id-next-number"
                  label="Next number"
                  required
                  error={errors.nextNumber}
                  description="Leading zeros are kept, such as 0101."
                >
                  <Input
                    value={nextNumber}
                    maxLength={EMPLOYEE_ID_NUMBER_MAX_LENGTH}
                    inputMode="numeric"
                    autoComplete="off"
                    disabled={!canManage || saving}
                    onChange={(e) => setNextNumber(e.target.value)}
                  />
                </FormField>
              </div>

              <div aria-live="polite">
                <p className="text-sm font-medium text-foreground">Next employees</p>
                <p className="mt-1 min-h-5 text-sm text-foreground-secondary">
                  {preview?.next_codes.join(", ") ??
                    (valid ? (answer?.error ?? "Checking…") : "Fix the format above.")}
                </p>
                {preview && preview.next_number !== nextNumber ? (
                  <p className="mt-1 text-xs text-foreground-muted">IDs that are already in use are skipped.</p>
                ) : null}
              </div>

              {canManage ? (
                <Button type="submit" disabled={!changed || !preview || saving}>
                  Save
                </Button>
              ) : (
                <p className="text-sm text-foreground-muted">Only a company admin can change this.</p>
              )}
            </form>
          )}
        </CardContent>
      </Card>

      <Dialog open={confirming} onOpenChange={(open) => (!saving ? setConfirming(open) : null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Change how employees are numbered?</DialogTitle>
            <DialogDescription>
              The next employee will get {preview?.next_codes[0]} instead of {saved?.next_codes[0]}, and
              everyone added after them will follow on from it. IDs people already have don&apos;t change.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setConfirming(false)} disabled={saving}>
              Cancel
            </Button>
            <Button type="button" onClick={() => void handleSave()} disabled={saving}>
              {saving ? "Saving…" : "Change format"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
