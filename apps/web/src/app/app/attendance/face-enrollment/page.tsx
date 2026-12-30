"use client";

import { useState } from "react";

import { FaceEnrollmentRoster } from "@/components/attendance/face-enrollment-roster";
import { ErrorState } from "@/components/common/error-state";
import { FormField } from "@/components/common/form-field";
import { PageHeader } from "@/components/common/page-header";
import { NativeSelect } from "@/components/ui/native-select";
import type { FaceRosterView } from "@/lib/attendance/types";
import { useAuth } from "@/lib/auth/auth-context";
import { usePermissions } from "@/lib/auth/use-permissions";

/** Whose photos wait for approval, who has not enrolled yet, and opening it for several at once. */
export default function FaceEnrollmentPage() {
  const { user } = useAuth();
  const { can } = usePermissions();
  const [view, setView] = useState<FaceRosterView>("PENDING_APPROVAL");

  return (
    <div className="space-y-6">
      <PageHeader
        title="Face enrollment"
        description="Approve the photos employees have sent, and open enrollment for those who have not enrolled."
        backHref="/app/attendance"
        backLabel="Attendance"
      />
      {!can("ATTENDANCE.FACE_ENROLLMENT_MANAGE") ? (
        <ErrorState message="You do not have permission to manage face enrollment." />
      ) : (
        <>
          <FormField id="face-enrollment-view" label="Show" className="w-64">
            <NativeSelect value={view} onChange={(e) => setView(e.target.value as FaceRosterView)}>
              <option value="PENDING_APPROVAL">Waiting for approval</option>
              <option value="NEEDS_OPENING">Waiting for HR to open</option>
              <option value="OPEN">Open, not done yet</option>
            </NativeSelect>
          </FormField>
          {/* Keyed, so a selection never carries over from one list to the other. */}
          <FaceEnrollmentRoster key={view} view={view} timezone={user?.company_timezone ?? "Asia/Kolkata"} />
        </>
      )}
    </div>
  );
}
