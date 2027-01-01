import 'package:flutter/widgets.dart';

import '../icons/app_icon.dart';
import '../icons/app_icon_set.dart';

import '../auth/auth_types.dart';
import '../auth/permissions.dart';
import '../auth/surface.dart';

/// One destination in the More menu, and — for admin-only destinations — the permission the
/// route guard enforces for the same path. A single table, so the menu and the guard cannot
/// disagree (redesign spec §3.4–3.5, decision D-08/D-09).
///
/// **Hiding is not security.** The API enforces every permission below; the menu and the guard
/// only stop an employee from landing on screens that can only answer 403. `anyOf` mirrors the
/// permission the screen's own list endpoint checks (verified against the API routers).
/// Whether payroll ships in this release: its menu entries, routes, the employee Salary tab and
/// pay on the employee home. Switched on 2026-11-09 (it was off for the attendance-only release,
/// when payroll deep links landed on the user's landing page). UX only, the API still enforces
/// every payroll permission.
const kPayrollInRelease = true;

/// Whether [route] belongs to payroll (pay runs, salary setup, statutory rates, own payslips).
bool isPayrollRoute(String route) => route == '/app/payroll' || route.startsWith('/app/payroll/') || route == '/app/me/payslips' || route.startsWith('/app/me/payslips/');

class NavEntry {
  const NavEntry(this.label, this.appIcon, this.route, {this.anyOf = const [], this.allOf = const [], this.employeeLabel, this.guarded = true, this.requiresEmployee = false, this.inMenu = true});

  final String label;
  /// What the destination means; the glyph comes from the icon registry.
  final AppIcon appIcon;

  /// The registry's glyph for [appIcon], for widgets that take an [IconData].
  IconData get icon => appIcon.data();

  final String route;

  /// The user needs at least one of these. Empty means anyone signed in.
  final List<String> anyOf;

  /// The user also needs every one of these: the read grants the screen's other API calls
  /// check, so a user who passes [anyOf] is not sent to a screen that can only answer 403.
  final List<String> allOf;

  /// Label for the employee menu when it differs from the administrator's.
  final String? employeeLabel;

  /// Whether the route guard redirects a user lacking [anyOf]. False for the employee destinations
  /// (their screens already answer the API's 403 with the normal error state).
  final bool guarded;

  /// A personal view: hidden from an account with no linked employee record.
  final bool requiresEmployee;

  /// False for a destination reached from another screen (the Shift Rosters views are chosen with
  /// the switcher there) that still needs its route guard: it is not listed in the menu.
  final bool inMenu;

  bool allowedFor(Iterable<String> permissions) =>
      (anyOf.isEmpty || anyOf.any(permissions.contains)) && allOf.every(permissions.contains);
}

class NavGroup {
  const NavGroup(this.label, this.items);
  final String label;
  final List<NavEntry> items;
}

const _teamView = [attendanceViewAll, employeeViewAll];

/// What the attendance calendar reads besides [attendanceViewAll]: the employee list and the days.
const attendanceCalendarReads = [attendanceView, employeeViewAll];

/// The employee destinations (the entire employee menu besides Sign out), with web's employee-menu
/// names (`nav-items.ts` `EMPLOYEE_NAV_ITEMS`).
const employeeNavEntries = [
  NavEntry('Leave Balances', AppIcon.leaveBalances, '/app/leave-balances',
      anyOf: [leaveBalanceView, leaveBalanceViewAll], guarded: false),
  NavEntry('My Calendar', AppIcon.myCalendar, '/app/me/calendar', anyOf: [attendanceView], guarded: false, requiresEmployee: true),
  NavEntry('My Roster', AppIcon.shiftRosters, '/app/my-roster', anyOf: [attendanceView], guarded: false, requiresEmployee: true),
  // GET /attendance/workplaces/me checks ATTENDANCE.PUNCH.
  NavEntry('My Sites', AppIcon.geofences, '/app/my-sites', anyOf: [attendancePunch], guarded: false, requiresEmployee: true),
  NavEntry('Attendance Corrections', AppIcon.corrections, '/app/regularizations', anyOf: [attendanceView], employeeLabel: 'Corrections', guarded: false),
  NavEntry('Overtime', AppIcon.overtime, '/app/overtime', anyOf: [attendanceView], guarded: false),
  NavEntry('Shift Swaps', AppIcon.shiftSwaps, '/app/shift-swaps', anyOf: [attendanceView], guarded: false),
  NavEntry('My Payslips', AppIcon.payslips, '/app/me/payslips', anyOf: [payrollPayslipViewOwn], guarded: false),
];

/// Mirrors `apps/web/src/components/layout/nav-items.ts`'s `NAV_ITEMS` (the items not already in
/// the bottom nav). Order is the existing hub order.
const navQuickLinks = NavGroup('Quick links', [
  // Every request this user may decide, in one place (MOB-UX-001). Each queue still checks its own
  // approve permission, so holding any one of these is enough to open the screen.
  NavEntry('Approvals', AppIcon.approvals, '/app/approvals',
      anyOf: [leaveApplicationApprove, attendanceRegularizationApprove, attendanceOvertimeApprove, onboardingReview]),
  NavEntry('My Calendar', AppIcon.myCalendar, '/app/me/calendar', anyOf: [attendanceView], guarded: false, requiresEmployee: true),
  NavEntry('My Roster', AppIcon.shiftRosters, '/app/my-roster', anyOf: [attendanceView], guarded: false, requiresEmployee: true),
  // GET /attendance/workplaces/me checks ATTENDANCE.PUNCH.
  NavEntry('My Sites', AppIcon.geofences, '/app/my-sites', anyOf: [attendancePunch], guarded: false, requiresEmployee: true),
  NavEntry('Employees', AppIcon.employees, '/app/employees', anyOf: [employeeViewAll]),
  NavEntry('Onboarding', AppIcon.onboarding, '/app/onboarding', anyOf: [onboardingView, onboardingCreate, onboardingReview, onboardingActivate]),
  NavEntry('Team Attendance', AppIcon.teamAttendance, '/app/team-attendance', anyOf: _teamView),
  NavEntry('Attendance Changes', AppIcon.attendanceChanges, '/app/attendance/changes', anyOf: [attendanceViewAll, attendancePunchOnBehalf], allOf: [attendanceView]),
  NavEntry('Face Enrollment', AppIcon.faceEnrollment, '/app/attendance/face-enrollment', anyOf: [attendanceFaceEnrollmentManage]),
  // Also reads /employees (EMPLOYEE.VIEW_ALL) and /attendance/days (ATTENDANCE.VIEW).
  NavEntry('Attendance Calendar', AppIcon.attendanceCalendar, '/app/attendance/calendar', anyOf: [attendanceViewAll], allOf: attendanceCalendarReads),
  NavEntry('Attendance Insights', AppIcon.attendanceInsights, '/app/attendance-insights', anyOf: _teamView),
  // Roster reads (/rosters, /rosters/weekly-schedule) check ATTENDANCE.VIEW, not ROSTER_MANAGE.
  // One entry, as on web: it opens on the roster planner, and the other views (Week, Month, Day,
  // List) are chosen from its view menu or the switcher on each of those screens. Those routes stay in the table, out of
  // the menu, so the route guard still covers them.
  NavEntry('Shift Rosters', AppIcon.shiftRosters, '/app/schedule', anyOf: [attendanceRosterManage, ..._teamView], allOf: [attendanceView]),
  NavEntry('Shift Rosters list', AppIcon.shiftRosters, '/app/rosters', anyOf: [attendanceRosterManage, ..._teamView], allOf: [attendanceView], inMenu: false),
  NavEntry('Roster Calendar', AppIcon.rosterCalendar, '/app/roster-calendar', anyOf: [attendanceRosterManage, ..._teamView], allOf: [attendanceView], inMenu: false),
  NavEntry('Shift Swaps', AppIcon.shiftSwaps, '/app/shift-swaps', anyOf: [attendanceView], guarded: false),
  NavEntry('Attendance Corrections', AppIcon.corrections, '/app/regularizations', anyOf: [attendanceView], guarded: false),
  NavEntry('Overtime', AppIcon.overtime, '/app/overtime', anyOf: [attendanceView], guarded: false),
  NavEntry('Leave Balances', AppIcon.leaveBalances, '/app/leave-balances', anyOf: [leaveBalanceView, leaveBalanceViewAll], guarded: false),
  NavEntry('Payroll', AppIcon.payroll, '/app/payroll/pay-runs', anyOf: [payrollRunView, payrollRunProcess]),
  // Under Payroll on web, next to the pay runs it feeds; also listed under Settings > Closing the month.
  NavEntry('Attendance Periods', AppIcon.attendancePeriods, '/app/attendance-periods', anyOf: [attendanceLock, attendanceUnlock, ..._teamView]),
  NavEntry('My Payslips', AppIcon.payslips, '/app/me/payslips', anyOf: [payrollPayslipViewOwn], guarded: false),
]);

/// Mirrors `SETTINGS_NAV_GROUPS` in full: web's Settings sections in setup order, area by area
/// (Company & structure, Attendance, Leave, Payroll, Access & setup), then the shared
/// "Who follows what" screens.
const navSettingsGroups = [
  NavGroup('Company', [
    NavEntry('Company Profile', AppIcon.companyProfile, '/app/company', anyOf: [orgCompanyManage]),
    NavEntry('Legal Entities', AppIcon.legalEntities, '/app/legal-entities', anyOf: [orgLegalEntityManage]),
    NavEntry('Branches', AppIcon.branches, '/app/branches', anyOf: [orgBranchManage]),
  ]),
  NavGroup('People structure', [
    NavEntry('Departments', AppIcon.departments, '/app/departments', anyOf: [orgDepartmentManage]),
    NavEntry('Designations', AppIcon.designations, '/app/designations', anyOf: [orgDesignationManage]),
    NavEntry('Grades', AppIcon.grades, '/app/grades', anyOf: [orgGradeManage]),
  ]),
  NavGroup('When people work', [
    NavEntry('Shifts', AppIcon.shifts, '/app/shifts', anyOf: [orgShiftManage]),
    NavEntry('Work Calendars', AppIcon.workCalendars, '/app/work-calendars', anyOf: [orgCalendarManage]),
    NavEntry('Holiday Calendars', AppIcon.holidayCalendars, '/app/holiday-calendars', anyOf: [orgHolidayManage]),
    NavEntry('Weekly-Off Patterns', AppIcon.weeklyOffPatterns, '/app/weekly-off-patterns', anyOf: [orgCalendarManage]),
  ]),
  NavGroup('Where people punch', [
    NavEntry('Workplace Geofences', AppIcon.geofences, '/app/attendance-geofences', anyOf: [attendanceWorkplaceAssign, attendanceViewAll]),
  ]),
  NavGroup('Attendance rules', [
    NavEntry('Attendance Policies', AppIcon.attendancePolicies, '/app/attendance-policies', anyOf: [attendancePolicyManage]),
    NavEntry('Overtime Policies', AppIcon.overtimePolicies, '/app/overtime-policies', anyOf: [attendancePolicyManage]),
    NavEntry('Correction Policies', AppIcon.correctionPolicies, '/app/regularization-policies', anyOf: [attendancePolicyManage]),
  ]),
  NavGroup('Closing the month', [
    NavEntry('Attendance Periods', AppIcon.attendancePeriods, '/app/attendance-periods', anyOf: [attendanceLock, attendanceUnlock, ..._teamView]),
  ]),
  NavGroup('Leave types and rules', [
    NavEntry('Leave Types', AppIcon.leaveTypes, '/app/leave-types', anyOf: [leaveTypeManage]),
    NavEntry('Leave Policies', AppIcon.leavePolicies, '/app/leave-policies', anyOf: [leavePolicyManage]),
    NavEntry('Leave Year', AppIcon.leaveYear, '/app/leave-year-setting', anyOf: [leaveYearSettingManage]),
    NavEntry('Leave Combination Rules', AppIcon.leaveCombinationRules, '/app/leave-combination-rules', anyOf: [leaveCombinationRuleManage]),
    NavEntry('Statutory Minimums', AppIcon.statutoryMinimums, '/app/statutory-leave-minimums', anyOf: [leaveStatutoryMinimumManage]),
  ]),
  NavGroup('Pay setup', [
    NavEntry('Salary Components', AppIcon.salaryComponents, '/app/payroll/salary-components', anyOf: [payrollSetupManage]),
    NavEntry('Salary Structures', AppIcon.salaryStructures, '/app/payroll/salary-structures', anyOf: [payrollSetupManage]),
    NavEntry('Statutory Rates', AppIcon.statutoryRates, '/app/payroll/statutory-rates', anyOf: [payrollStatutoryManage]),
  ]),
  NavGroup('Access & setup', [
    NavEntry('Users', AppIcon.users, '/app/users', anyOf: [settingsUserManage, settingsRoleManage]),
    NavEntry('Setup', AppIcon.setup, '/app/setup', anyOf: [orgCompanyManage]),
  ]),
  NavGroup('Who follows what', [
    NavEntry('Rules by Group', AppIcon.rulesByGroup, '/app/policy-assignments', anyOf: [orgCalendarManage, attendancePolicyManage]),
    NavEntry("Check a Person's Rules", AppIcon.checkPersonRules, '/app/policy-resolution', anyOf: [orgCalendarManage, attendancePolicyManage]),
  ]),
];

List<NavEntry> _visible(List<NavEntry> items, Iterable<String> permissions, bool payroll, {bool hasEmployee = true}) =>
    [for (final e in items) if (e.inMenu && e.allowedFor(permissions) && (payroll || !isPayrollRoute(e.route)) && (hasEmployee || !e.requiresEmployee)) e];

/// The administrator/manager menu filtered to what [permissions] allow; groups with no visible
/// entry are dropped.
List<NavGroup> visibleNavGroups(Iterable<String> permissions, {bool payroll = kPayrollInRelease, bool hasEmployee = true}) => [
      for (final g in [navQuickLinks, ...navSettingsGroups])
        if (_visible(g.items, permissions, payroll, hasEmployee: hasEmployee).isNotEmpty) NavGroup(g.label, _visible(g.items, permissions, payroll, hasEmployee: hasEmployee)),
    ];

/// Whether [route] is in the administrator menu for [permissions] — for shortcuts elsewhere (the
/// dashboard tiles), so they never offer a screen the menu hides. A route not in the menu table is
/// open to anyone signed in.
bool menuAllows(String route, Iterable<String> permissions, {bool payroll = kPayrollInRelease}) {
  final entries = [for (final g in [navQuickLinks, ...navSettingsGroups]) for (final e in g.items) if (e.route == route) e];
  if (!payroll && isPayrollRoute(route)) return false;
  return entries.isEmpty || entries.any((e) => e.allowedFor(permissions));
}

/// The employee menu: the destinations the user may open, with employee wording.
List<NavEntry> visibleEmployeeEntries(Iterable<String> permissions, {bool payroll = kPayrollInRelease}) => _visible(employeeNavEntries, permissions, payroll);

/// Route → entry, for every guarded destination (built from the same entries).
final Map<String, NavEntry> _guardTable = {
  for (final g in [navQuickLinks, ...navSettingsGroups])
    for (final e in g.items)
      if (e.guarded) e.route: e,
};

/// One employee's own page (`/app/employees/<id>`), reached from a notification.
final _oneEmployee = RegExp(r'^/app/employees/[^/]+$');

/// Where to send [user] instead of [location], or null to let them through. Applies only to the
/// administrator destinations in the menu table; tabs, `/app/more`, and the employee screens are
/// never redirected. UX only: the API answers 403 regardless.
String? guardRedirect(String location, UserProfile? user, {required String landing, bool payroll = kPayrollInRelease}) {
  if (user == null) return null;
  if (!payroll && isPayrollRoute(location)) return landing;
  // Reading one employee needs EMPLOYEE.VIEW only: a reporting manager has no employee list but may
  // open the people who report to them.
  if (_oneEmployee.hasMatch(location) && user.permissions.contains(employeeView)) return null;
  for (final entry in _guardTable.entries) {
    if (location == entry.key || location.startsWith('${entry.key}/')) {
      return entry.value.allowedFor(user.permissions) ? null : landing;
    }
  }
  return null;
}

/// Convenience used by the router.
bool isGuardedRoute(String location) => _guardTable.keys.any((r) => location == r || location.startsWith('$r/'));

/// For tests and docs: whether the user sees the employee menu rather than the full one.
bool showsEmployeeMenu(UserProfile? user) => usesEmployeeSurface(user);
