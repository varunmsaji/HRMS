"use client";

import { useId, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { DateInput } from "@/components/ui/date-input";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { FormField } from "@/components/common/form-field";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/api/client";
import { describeApiError } from "@/lib/api/errors";
import { formatCompanyDate } from "@/lib/dates/company-date";
import { useCompanyDatePattern } from "@/lib/dates/use-company-date";
import { employeeOptionName, type EmployeeDirectory } from "@/lib/employee/use-employee-directory";
import {
  WORKPLACE_STATUS_LABELS,
  workplacePeriod,
  type BulkAssignResult,
  type WorkplaceStatus,
} from "@/lib/geofence/types";

/** The API accepts this many of each in one bulk request. */
export const MAX_BULK_EMPLOYEES = 200;
export const MAX_BULK_WORKPLACES = 20;

const STATUS_VARIANT = { ACTIVE: "success", UPCOMING: "info", EXPIRED: "secondary" } as const;

export function WorkplaceStatusBadge({ status }: { status: WorkplaceStatus }) {
  return <Badge variant={STATUS_VARIANT[status]}>{WORKPLACE_STATUS_LABELS[status]}</Badge>;
}

export function WorkplacePeriod({ from, to }: { from: string | null; to: string | null }) {
  const pattern = useCompanyDatePattern();
  return <>{workplacePeriod(from, to, (iso) => formatCompanyDate(iso, pattern))}</>;
}

function toggled(values: string[], value: string, on: boolean): string[] {
  return on ? [...values.filter((v) => v !== value), value] : values.filter((v) => v !== value);
}

interface ChecklistProps {
  legend: string;
  options: { id: string; label: string }[];
  selected: string[];
  onChange: (ids: string[]) => void;
  disabled?: boolean;
  empty: string;
}

function Checklist({ legend, options, selected, onChange, disabled, empty }: ChecklistProps) {
  const chosen = new Set(selected);
  return (
    <fieldset className="space-y-1.5" disabled={disabled}>
      <legend className="text-sm font-medium text-foreground">
        {legend}
        {selected.length > 0 ? (
          <span className="font-normal text-foreground-muted"> ({selected.length} selected)</span>
        ) : null}
      </legend>
      {options.length === 0 ? (
        <p className="text-sm text-foreground-muted">{empty}</p>
      ) : (
        <div className="max-h-56 space-y-1 overflow-y-auto rounded-md border border-border p-2">
          {options.map((option) => (
            <label
              key={option.id}
              className="flex cursor-pointer items-center gap-2 rounded px-1 py-1 text-sm text-foreground hover:bg-surface-secondary"
            >
              <Checkbox
                checked={chosen.has(option.id)}
                onChange={(e) => onChange(toggled(selected, option.id, e.target.checked))}
              />
              {option.label}
            </label>
          ))}
        </div>
      )}
    </fieldset>
  );
}

/** Several employees from the paginated directory. Like `EmployeeSelect`, it says when only part of
 * the company is loaded. People picked elsewhere stay visible and removable. */
export function EmployeeChecklist({
  directory,
  selected,
  onChange,
  nameOf,
  disabled,
}: {
  directory: EmployeeDirectory;
  selected: string[];
  onChange: (ids: string[]) => void;
  nameOf: (id: string) => string;
  disabled?: boolean;
}) {
  const [query, setQuery] = useState("");
  const { employees, total, hasMore, loading, loadingMore, error } = directory;
  const known = new Set(employees.map((e) => e.id));
  const q = query.trim().toLowerCase();
  const options = [
    ...selected.filter((id) => !known.has(id)).map((id) => ({ id, label: nameOf(id) })),
    ...employees
      .map((e) => ({ id: e.id, label: employeeOptionName(e) }))
      .filter((o) => !q || o.label.toLowerCase().includes(q)),
  ];
  return (
    <div className="space-y-1.5">
      <Checklist
        legend="Employees"
        options={options}
        selected={selected}
        onChange={onChange}
        disabled={disabled}
        empty={loading ? "Loading employees…" : q ? "No employee matches." : "No employees."}
      />
      <Input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Filter loaded employees…"
        aria-label="Filter loaded employees"
        disabled={disabled}
      />
      {error ? (
        <p role="alert" className="text-xs text-danger">
          Could not load employees.{" "}
          <Button type="button" variant="ghost" size="xs" onClick={directory.retry}>
            Retry
          </Button>
        </p>
      ) : hasMore ? (
        <p className="text-xs text-foreground-muted">
          Showing {employees.length} of {total ?? "many"} employees.{" "}
          <Button
            type="button"
            variant="ghost"
            size="xs"
            onClick={directory.loadMore}
            disabled={loadingMore}
          >
            {loadingMore ? "Loading…" : "Load more"}
          </Button>
        </p>
      ) : null}
    </div>
  );
}

function DatesFields({
  from,
  to,
  onFrom,
  onTo,
  disabled,
}: {
  from: string;
  to: string;
  onFrom: (value: string) => void;
  onTo: (value: string) => void;
  disabled?: boolean;
}) {
  const id = useId();
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
      <FormField id={`${id}-from`} label="Start date (optional)" description="Blank = straight away.">
        <DateInput value={from} onChange={(e) => onFrom(e.target.value)} disabled={disabled} />
      </FormField>
      <FormField id={`${id}-to`} label="Last day (optional)" description="Blank = no end date.">
        <DateInput
          value={to}
          min={from || undefined}
          onChange={(e) => onTo(e.target.value)}
          disabled={disabled}
        />
      </FormField>
    </div>
  );
}

function datesError(from: string, to: string): string | null {
  return from && to && to < from ? "The last day must be on or after the start date." : null;
}

/** Gives every chosen employee every chosen workplace. `children` is the employee picker; the
 * profile card has none, as its employee is fixed. */
export function AssignWorkplacesForm({
  employeeIds,
  workplaces,
  onSaved,
  children,
}: {
  employeeIds: string[];
  workplaces: { id: string; label: string }[];
  onSaved: (result: BulkAssignResult) => void;
  children?: React.ReactNode;
}) {
  const [branchIds, setBranchIds] = useState<string[]>([]);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    const problem =
      employeeIds.length === 0
        ? "Choose at least one employee."
        : branchIds.length === 0
          ? "Choose at least one workplace."
          : employeeIds.length > MAX_BULK_EMPLOYEES
            ? `Choose at most ${MAX_BULK_EMPLOYEES} employees at a time.`
            : branchIds.length > MAX_BULK_WORKPLACES
              ? `Choose at most ${MAX_BULK_WORKPLACES} workplaces at a time.`
              : datesError(from, to);
    setError(problem);
    if (problem) return;
    setSaving(true);
    try {
      const result = await apiClient.post<BulkAssignResult>(
        "/attendance/workplace-authorizations/bulk",
        {
          employee_ids: employeeIds,
          branch_ids: branchIds,
          effective_from: from || null,
          effective_to: to || null,
        },
      );
      setBranchIds([]);
      setFrom("");
      setTo("");
      onSaved(result);
    } catch (err) {
      setError(describeApiError(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className={children ? "grid grid-cols-1 gap-4 md:grid-cols-2" : undefined}>
        {children}
        <Checklist
          legend="Workplaces"
          options={workplaces}
          selected={branchIds}
          onChange={setBranchIds}
          disabled={saving}
          empty="No other active workplace with coordinates and a radius."
        />
      </div>
      <DatesFields from={from} to={to} onFrom={setFrom} onTo={setTo} disabled={saving} />
      {error ? (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      ) : null}
      <Button type="button" onClick={() => void save()} disabled={saving}>
        {saving ? "Saving…" : "Assign workplaces"}
      </Button>
    </div>
  );
}

export interface DatedWorkplace {
  authorizationId: string;
  title: string;
  from: string | null;
  to: string | null;
}

/** Changes the dates of one extra workplace. Mount it with a `key` per authorisation. */
export function WorkplaceDatesDialog({
  workplace,
  onClose,
  onSaved,
}: {
  workplace: DatedWorkplace;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [from, setFrom] = useState(workplace.from ?? "");
  const [to, setTo] = useState(workplace.to ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    const problem = datesError(from, to);
    setError(problem);
    if (problem) return;
    setSaving(true);
    try {
      await apiClient.patch(
        `/attendance/workplace-authorizations/${workplace.authorizationId}`,
        { effective_from: from || null, effective_to: to || null },
      );
      onSaved();
    } catch (err) {
      setError(describeApiError(err));
      setSaving(false);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => (!open && !saving ? onClose() : undefined)}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Change dates</DialogTitle>
          <DialogDescription>{workplace.title}</DialogDescription>
        </DialogHeader>
        <DatesFields from={from} to={to} onFrom={setFrom} onTo={setTo} disabled={saving} />
        {error ? (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        ) : null}
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="button" onClick={() => void save()} disabled={saving}>
            {saving ? "Saving…" : "Save dates"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
