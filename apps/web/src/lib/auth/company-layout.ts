/** Who gets the company layout (full menu and company dashboard) rather than the personal workday
 * one. `DASHBOARD.COMPANY.VIEW` is the Company Admin's; `EMPLOYEE.CREATE` marks an HR
 * administrator, who used to lose the whole HR menu the moment they had an employee record of their
 * own. A branch manager holds neither and keeps the personal layout. The API applies the same rule
 * to `/dashboards/company`, limited to the HR administrator's branches. */
export function hasCompanyLayout(can: (code: string) => boolean): boolean {
  return can("DASHBOARD.COMPANY.VIEW") || can("EMPLOYEE.CREATE");
}
