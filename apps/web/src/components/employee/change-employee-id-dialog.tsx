"use client";

import { useId, useState, type FormEvent } from "react";

import { FormField } from "@/components/common/form-field";
import { Button } from "@/components/ui/button";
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
import type { Employee } from "@/lib/employee/types";

const MAX_LENGTH = 30;
/** Mirrors the API's `EmployeeCode`. */
const VALID_CODE = /^[A-Za-z0-9][A-Za-z0-9 ._/-]*$/;
const INVALID_MESSAGE =
  "Start with a letter or number. You can use letters, numbers, spaces and - _ . /";

interface ChangeEmployeeIdDialogProps {
  employee: Employee;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSaved: (employee: Employee) => void;
}

/** Lets an admin replace an employee's ID, which is also what the employee can sign in with. */
export function ChangeEmployeeIdDialog({ employee, open, onOpenChange, onSaved }: ChangeEmployeeIdDialogProps) {
  const [saving, setSaving] = useState(false);
  return (
    <Dialog open={open} onOpenChange={(next) => (!saving ? onOpenChange(next) : null)}>
      <DialogContent>
        {/* Mounted only while open, so it starts from the current ID each time. */}
        <ChangeEmployeeIdForm
          employee={employee}
          saving={saving}
          setSaving={setSaving}
          onCancel={() => onOpenChange(false)}
          onSaved={onSaved}
        />
      </DialogContent>
    </Dialog>
  );
}

function ChangeEmployeeIdForm({
  employee,
  saving,
  setSaving,
  onCancel,
  onSaved,
}: {
  employee: Employee;
  saving: boolean;
  setSaving: (saving: boolean) => void;
  onCancel: () => void;
  onSaved: (employee: Employee) => void;
}) {
  const fieldId = useId();
  const [value, setValue] = useState(employee.employee_code);
  const [error, setError] = useState<string>();
  const code = value.trim();

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!code) {
      setError("Employee ID is required.");
      return;
    }
    if (!VALID_CODE.test(code)) {
      setError(INVALID_MESSAGE);
      return;
    }
    setSaving(true);
    setError(undefined);
    try {
      const updated = await apiClient.patch<Employee>(
        `/employees/${employee.id}`,
        { employee_code: code },
        { ifMatch: String(employee.version) },
      );
      onSaved(updated);
    } catch (err) {
      if (err instanceof ApiError && err.code === "DUPLICATE_EMPLOYEE_CODE") {
        setError(`${code} is already used by another employee, or was used by a deleted one.`);
      } else if (err instanceof ApiError && err.code === "STALE_RESOURCE") {
        setError("This employee record was changed by someone else. Reload the page and try again.");
      } else if (err instanceof ApiError && err.status === 403) {
        setError("You don't have permission to change this employee's ID.");
      } else if (err instanceof ApiError && err.status === 422) {
        setError(INVALID_MESSAGE);
      } else {
        setError(describeApiError(err));
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={(event) => void handleSubmit(event)} noValidate className="space-y-4">
      <DialogHeader>
        <DialogTitle>Change employee ID</DialogTitle>
        <DialogDescription>
          If this employee signs in with their employee ID, they must use the new one from now on. Signing in
          with email is not affected. Payslips already created keep the old ID.
        </DialogDescription>
      </DialogHeader>
      <FormField id={fieldId} label="Employee ID" required error={error}>
        <Input
          value={value}
          maxLength={MAX_LENGTH}
          autoComplete="off"
          disabled={saving}
          onChange={(event) => {
            setValue(event.target.value);
            setError(undefined);
          }}
        />
      </FormField>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" disabled={saving || code === employee.employee_code}>
          {saving ? "Saving…" : "Change ID"}
        </Button>
      </DialogFooter>
    </form>
  );
}
