"use client";

import { useAuth } from "@/lib/auth/auth-context";
import { hasCompanyLayout } from "@/lib/auth/company-layout";
import { usePermissions } from "@/lib/auth/use-permissions";

/** True for people with an employee record who do not run the company or its HR — they get the
 * personal workday layout (same rule the dashboard page uses to pick its view). */
export function useEmployeeMode(): boolean {
  const { user } = useAuth();
  const { can } = usePermissions();
  return Boolean(user?.employee_id) && !hasCompanyLayout(can);
}
