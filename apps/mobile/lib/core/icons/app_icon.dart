/// Semantic icon names. Screens say what an icon *means*; [AppIconSet] decides which glyph draws it.
///
/// Only `lib/core/icons/` may name a glyph from an icon library (`test/icon_registry_guard_test.dart`
/// keeps the count of direct `Icons.*` references from growing while the rest of the app is migrated).
/// To add an icon: add a value here and one case in `material_set.dart`; the exhaustive `switch` there
/// is a compile error until you do, so a value can never silently draw the wrong glyph.
enum AppIcon {
  // Bottom navigation tabs (Regular when idle, Fill when selected).
  home,
  attendance,
  leave,
  payslips,
  more,

  // Quick links and employee menu destinations.
  approvals,
  myCalendar,
  employees,
  onboarding,
  teamAttendance,
  attendanceCalendar,
  attendanceInsights,
  shiftRosters,
  rosterCalendar,
  shiftSwaps,
  corrections,
  overtime,
  leaveBalances,
  payroll,
  attendancePeriods,
  attendanceChanges,
  faceEnrollment,

  // Settings destinations.
  companyProfile,
  legalEntities,
  branches,
  departments,
  designations,
  grades,
  shifts,
  workCalendars,
  holidayCalendars,
  weeklyOffPatterns,
  geofences,
  attendancePolicies,
  overtimePolicies,
  correctionPolicies,
  leaveTypes,
  leavePolicies,
  leaveYear,
  leaveCombinationRules,
  statutoryMinimums,
  salaryComponents,
  salaryStructures,
  statutoryRates,
  users,
  setup,
  rulesByGroup,
  checkPersonRules,

  // Status glyphs (one per `StatusKind`, so colour is never the only signal).
  statusSuccess,
  statusWarning,
  statusDanger,
  statusInfo,
  statusOnLeave,
  statusHoliday,
  statusWfh,
  statusNeutral,

  // Shared chrome.
  chevronRight,

  // List and picker chrome (Batch 1a).
  selected,
  search,
  pickerExpand,
  filter,
  dateRange,
  add,
  edit,
  accessDenied,
  loadError,
  emptyList,
  noResults,
  folder,

  // Decision centres.
  pendingActions,
  onLeaveToday,
  staffAvailable,
  correctionRate,
  approvedDeclined,
  quote,
  decisionReject,
  decisionApprove,

  // Employee record sections (quick access tiles) and fold-card chrome.
  recordEmployment,
  recordAssignment,
  recordAttendance,
  recordCompensation,
  recordSalary,
  recordStatutory,
  recordBanking,
  recordIdentity,
  recordExperience,
  recordEducation,
  recordDependents,
  recordDocuments,
  expandMore,
  expandLess,

  // Roster and sheet chrome.
  arrowBack,
  chevronLeft,
  close,
  info,
  warning,
  delete,
  nightShift,
  calendarMonth,

  // Employee detail: contact actions, card headings and menu.
  contactCall,
  contactMail,
  contactChat,
  moreActions,
  locked,
  workRole,
  person,
  emergencyContact,
  contactDetails,
  location,
  eventAvailable,
  download,
  offline,
  upload,
  copyLink,
}

/// Standard icon sizes in logical pixels. Use these instead of inline numbers in migrated code.
enum AppIconSize {
  xs(12),
  sm(16),
  // Between sm and md: the leading glyph of tonal/outlined `.icon` buttons.
  smPlus(18),
  md(20),
  lg(24),
  xl(32),
  hero(40);

  const AppIconSize(this.px);
  final double px;
}

/// Visual weight of a glyph. `fill` marks a selected or decided state; `duotone` is for large
/// (>= 32 dp) hero glyphs. A set that lacks a style falls back to [regular], never to another icon.
enum AppIconStyle { regular, fill, duotone }
