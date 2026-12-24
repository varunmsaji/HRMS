"use client";

import { useState } from "react";

import { CompanyDate } from "@/components/common/company-date";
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
import { businessToday } from "@/lib/attendance/format";
import { useAuth } from "@/lib/auth/auth-context";

export interface DeactivateEmployeeDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** A deactivation already scheduled for this employee, if any (ISO date). */
  scheduledDate?: string | null;
  busy?: boolean;
  /** `effectiveDate` is the ISO date to deactivate from; `null` means now. */
  onConfirm: (effectiveDate: string | null) => void;
}

/** Asks HR/Admin when the deactivation should start. Today deactivates straight away; a later
 * date only schedules it, and the employee keeps working and logging in until then. */
export function DeactivateEmployeeDialog({
  open,
  onOpenChange,
  scheduledDate,
  busy = false,
  onConfirm,
}: DeactivateEmployeeDialogProps) {
  return (
    <Dialog open={open} onOpenChange={(next) => (!busy ? onOpenChange(next) : null)}>
      <DialogContent>
        {/* Mounted only while open, so the date starts fresh (scheduled date or today) each time. */}
        <DeactivateForm
          scheduledDate={scheduledDate}
          busy={busy}
          onCancel={() => onOpenChange(false)}
          onConfirm={onConfirm}
        />
      </DialogContent>
    </Dialog>
  );
}

function DeactivateForm({
  scheduledDate,
  busy,
  onCancel,
  onConfirm,
}: {
  scheduledDate?: string | null;
  busy: boolean;
  onCancel: () => void;
  onConfirm: (effectiveDate: string | null) => void;
}) {
  const { user } = useAuth();
  const today = businessToday(user?.company_timezone ?? "UTC");
  const [date, setDate] = useState(scheduledDate && scheduledDate > today ? scheduledDate : today);

  const later = date > today;
  const invalid = !date || date < today;

  return (
    <>
      <DialogHeader>
        <DialogTitle>Deactivate employee?</DialogTitle>
        <DialogDescription>
          Choose the date the employee is deactivated from. You can reactivate them later.
        </DialogDescription>
      </DialogHeader>

      <div className="space-y-2">
        <label className="block space-y-1 text-sm font-medium text-foreground">
          Deactivate from
          <DateInput
            value={date}
            min={today}
            disallowClear
            onChange={(event) => setDate(event.target.value)}
          />
        </label>
        <p className="text-sm text-foreground-secondary">
          {later ? (
            <>
              Nothing changes until then. On <CompanyDate value={date} /> the employee is
              deactivated automatically and loses access.
            </>
          ) : (
            "The employee is deactivated now and loses access straight away."
          )}
        </p>
      </div>

      <DialogFooter>
        <Button type="button" variant="outline" onClick={onCancel} disabled={busy}>
          Cancel
        </Button>
        <Button
          type="button"
          variant="destructive"
          onClick={() => onConfirm(later ? date : null)}
          disabled={busy || invalid}
        >
          {busy ? "Saving…" : later ? "Schedule deactivation" : "Deactivate now"}
        </Button>
      </DialogFooter>
    </>
  );
}
