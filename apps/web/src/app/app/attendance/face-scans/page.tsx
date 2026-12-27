"use client";

import { useState } from "react";

import { FaceScanLog } from "@/components/attendance/face-scan-log";
import { ErrorState } from "@/components/common/error-state";
import { FormField } from "@/components/common/form-field";
import { PageHeader } from "@/components/common/page-header";
import { EmployeeSelect } from "@/components/employee/employee-select";
import { Button } from "@/components/ui/button";
import { DateInput } from "@/components/ui/date-input";
import { NativeSelect } from "@/components/ui/native-select";
import { rangePresets } from "@/lib/attendance/day-detail";
import { businessToday } from "@/lib/attendance/format";
import { useAuth } from "@/lib/auth/auth-context";
import { usePermissions } from "@/lib/auth/use-permissions";
import { useEmployeeDirectory } from "@/lib/employee/use-employee-directory";

/** Face punches across the company that were refused, and why. For HR; read-only. */
export default function FaceScansPage() {
  const { user } = useAuth();
  const { can } = usePermissions();
  const timezone = user?.company_timezone ?? "Asia/Kolkata";
  const presets = rangePresets(businessToday(timezone));
  const [dateFrom, setDateFrom] = useState(presets[0].from);
  const [dateTo, setDateTo] = useState(presets[0].to);
  const [employeeId, setEmployeeId] = useState("");
  const [outcome, setOutcome] = useState("FAILED");
  const allowed = can("ATTENDANCE.FACE_ENROLLMENT_MANAGE");
  const directory = useEmployeeDirectory({ enabled: allowed });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Face scans"
        description="Face punches that were refused, and what was wrong with each photo. Photos are never kept, only results and scores."
        backHref="/app/attendance"
        backLabel="Attendance"
      />
      {!allowed ? (
        <ErrorState message="You do not have permission to see face scans." />
      ) : (
        <>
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
            <FormField id="face-scans-from" label="From" className="w-44">
              <DateInput value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
            </FormField>
            <FormField id="face-scans-to" label="To" className="w-44">
              <DateInput value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
            </FormField>
            <FormField id="face-scans-employee" label="Employee" className="w-64">
              <EmployeeSelect
                id="face-scans-employee"
                directory={directory}
                value={employeeId}
                onChange={setEmployeeId}
                emptyLabel="All employees"
              />
            </FormField>
            <FormField id="face-scans-outcome" label="Show" className="w-44">
              <NativeSelect value={outcome} onChange={(e) => setOutcome(e.target.value)}>
                <option value="FAILED">Failed scans</option>
                <option value="ALL">All scans</option>
              </NativeSelect>
            </FormField>
          </div>
          <FaceScanLog
            timezone={timezone}
            employeeId={employeeId || undefined}
            dateFrom={dateFrom || undefined}
            dateTo={dateTo || undefined}
            includePassed={outcome === "ALL"}
            showEmployee={!employeeId}
          />
        </>
      )}
    </div>
  );
}
