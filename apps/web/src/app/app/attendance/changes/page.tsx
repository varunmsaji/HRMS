"use client";

import { useState } from "react";

import { PunchChangeLog } from "@/components/attendance/punch-change-log";
import { FormField } from "@/components/common/form-field";
import { PageHeader } from "@/components/common/page-header";
import { EmployeeSelect } from "@/components/employee/employee-select";
import { Button } from "@/components/ui/button";
import { DateInput } from "@/components/ui/date-input";
import { rangePresets } from "@/lib/attendance/day-detail";
import { businessToday } from "@/lib/attendance/format";
import { useAuth } from "@/lib/auth/auth-context";
import { usePermissions } from "@/lib/auth/use-permissions";
import { useEmployeeDirectory } from "@/lib/employee/use-employee-directory";

/** Who changed which punch, when and why — every punch added, corrected or dismissed by hand.
 * Read-only. The API limits it to the viewer's attendance scope: an employee sees changes to their
 * own days, a manager their team's, HR everyone's. The date range is the date of the punch that
 * was changed, not of the change. */
export default function AttendanceChangeLogPage() {
  const { user } = useAuth();
  const { can } = usePermissions();
  const timezone = user?.company_timezone ?? "Asia/Kolkata";
  const today = businessToday(timezone);
  const presets = rangePresets(today);
  const [dateFrom, setDateFrom] = useState(presets[1].from);
  const [dateTo, setDateTo] = useState(presets[1].to);
  const [employeeId, setEmployeeId] = useState("");
  // Only people who can look beyond their own record have anyone to choose between.
  const canPickEmployee = can("ATTENDANCE.VIEW_ALL") || can("ATTENDANCE.PUNCH_ON_BEHALF");
  const directory = useEmployeeDirectory({ enabled: canPickEmployee });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Attendance change log"
        description="Every punch added, corrected or dismissed by hand: who did it, when, and the reason they gave."
        backHref="/app/attendance"
        backLabel="Attendance"
      />
      <div className="flex flex-wrap items-end gap-3">
        <div role="group" aria-label="Quick ranges" className="flex gap-1 self-end">
          {presets.map((p) => (
            <Button
              key={p.key}
              type="button"
              size="sm"
              variant={dateFrom === p.from && dateTo === p.to ? "default" : "outline"}
              onClick={() => {
                setDateFrom(p.from);
                setDateTo(p.to);
              }}
            >
              {p.label}
            </Button>
          ))}
        </div>
        <FormField id="change-log-from" label="Punch date from" className="w-44">
          <DateInput value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
        </FormField>
        <FormField id="change-log-to" label="to" className="w-44">
          <DateInput value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
        </FormField>
        {canPickEmployee ? (
          <FormField id="change-log-employee" label="Employee" className="w-64">
            <EmployeeSelect
              id="change-log-employee"
              directory={directory}
              value={employeeId}
              onChange={setEmployeeId}
              emptyLabel="All employees"
            />
          </FormField>
        ) : null}
      </div>
      <PunchChangeLog
        timezone={timezone}
        employeeId={employeeId || undefined}
        dateFrom={dateFrom || undefined}
        dateTo={dateTo || undefined}
        showEmployee={!employeeId}
      />
    </div>
  );
}
