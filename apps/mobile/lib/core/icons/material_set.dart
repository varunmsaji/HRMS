import 'package:flutter/material.dart';

import 'app_icon.dart';
import 'app_icon_set.dart';

/// Material-backed [AppIconSet] and the only file that names `Icons.*`. Every glyph is a `const`
/// literal in a `switch`, so Flutter's icon tree-shaker keeps working (no lookup by string or
/// computed code point). The switch is exhaustive: a new [AppIcon] without a case does not compile.
///
/// Material has no duotone: [AppIconStyle.duotone] draws the regular glyph. Icons with no selected
/// look draw the same glyph for [AppIconStyle.fill].
class MaterialIconSet implements AppIconSet {
  const MaterialIconSet();

  @override
  IconData resolve(AppIcon icon, AppIconStyle style) {
    final fill = style == AppIconStyle.fill;
    return switch (icon) {
      AppIcon.home => fill ? Icons.home_rounded : Icons.home_outlined,
      AppIcon.attendance => fill ? Icons.schedule_rounded : Icons.schedule_outlined,
      AppIcon.leave => fill ? Icons.event_available_rounded : Icons.event_available_outlined,
      AppIcon.payslips => fill ? Icons.receipt_long_rounded : Icons.receipt_long_outlined,
      AppIcon.more => Icons.more_horiz_rounded,

      AppIcon.approvals => Icons.inbox_outlined,
      AppIcon.myCalendar => Icons.calendar_month_outlined,
      AppIcon.employees => Icons.people_outline,
      AppIcon.onboarding => Icons.person_add_alt,
      AppIcon.teamAttendance => Icons.groups_outlined,
      AppIcon.attendanceCalendar => Icons.calendar_view_month_outlined,
      AppIcon.attendanceInsights => Icons.insights_outlined,
      // Was Icons.event_available, the Leave tab's glyph.
      AppIcon.shiftRosters => Icons.calendar_view_week_outlined,
      AppIcon.rosterCalendar => Icons.event_note_outlined,
      AppIcon.shiftSwaps => Icons.swap_horiz_rounded,
      AppIcon.corrections => Icons.edit_note,
      AppIcon.overtime => Icons.alarm_on_outlined,
      AppIcon.attendanceChanges => Icons.history,
      AppIcon.faceEnrollment => Icons.face_retouching_natural,
      AppIcon.leaveBalances => Icons.account_balance_wallet_outlined,
      AppIcon.payroll => Icons.payments_outlined,
      AppIcon.attendancePeriods => Icons.lock_clock_outlined,

      AppIcon.companyProfile => Icons.apartment_outlined,
      AppIcon.legalEntities => Icons.gavel_outlined,
      AppIcon.branches => Icons.business_outlined,
      AppIcon.departments => Icons.account_tree_outlined,
      AppIcon.designations => Icons.work_outline,
      AppIcon.grades => Icons.layers_outlined,
      // Was Icons.schedule_outlined, the Attendance tab's glyph.
      AppIcon.shifts => Icons.work_history_outlined,
      AppIcon.workCalendars => Icons.date_range_outlined,
      // Was Icons.calendar_month_outlined, My Calendar's glyph.
      AppIcon.holidayCalendars => Icons.celebration_outlined,
      AppIcon.weeklyOffPatterns => Icons.event_busy_outlined,
      AppIcon.geofences => Icons.location_on_outlined,
      AppIcon.attendancePolicies => Icons.assignment_outlined,
      AppIcon.overtimePolicies => Icons.timer_outlined,
      AppIcon.correctionPolicies => Icons.history_edu_outlined,
      AppIcon.leaveTypes => Icons.sell_outlined,
      AppIcon.leavePolicies => Icons.assignment_turned_in_outlined,
      AppIcon.leaveYear => Icons.event_repeat_outlined,
      AppIcon.leaveCombinationRules => Icons.merge_type_outlined,
      AppIcon.statutoryMinimums => Icons.balance_outlined,
      AppIcon.salaryComponents => Icons.attach_money_outlined,
      AppIcon.salaryStructures => Icons.view_list_outlined,
      AppIcon.statutoryRates => Icons.account_balance_outlined,
      AppIcon.users => Icons.manage_accounts_outlined,
      AppIcon.setup => Icons.checklist_outlined,
      AppIcon.rulesByGroup => Icons.link_outlined,
      AppIcon.checkPersonRules => Icons.search_outlined,

      AppIcon.statusSuccess => Icons.check_rounded,
      AppIcon.statusWarning => Icons.schedule_rounded,
      AppIcon.statusDanger => Icons.close_rounded,
      AppIcon.statusInfo => Icons.work_outline_rounded,
      AppIcon.statusOnLeave => Icons.event_busy_outlined,
      AppIcon.statusHoliday => Icons.circle,
      AppIcon.statusWfh => Icons.home_outlined,
      // Was Icons.circle, shared with Holiday.
      AppIcon.statusNeutral => Icons.remove_rounded,

      AppIcon.chevronRight => Icons.chevron_right_rounded,

      // Same glyph as statusSuccess / approvals in two places, kept separate on purpose: a picker
      // tick and an empty-list illustration are not a status or a destination.
      AppIcon.selected => Icons.check_rounded,
      AppIcon.search => Icons.search_rounded,
      AppIcon.pickerExpand => Icons.unfold_more_rounded,
      AppIcon.filter => Icons.tune_rounded,
      AppIcon.dateRange => Icons.date_range_rounded,
      AppIcon.add => Icons.add_rounded,
      AppIcon.pendingActions => Icons.pending_actions_rounded,
      AppIcon.onLeaveToday => Icons.event_busy_rounded,
      AppIcon.staffAvailable => Icons.groups_rounded,
      AppIcon.correctionRate => Icons.edit_calendar_rounded,
      AppIcon.approvedDeclined => Icons.fact_check_rounded,
      AppIcon.quote => Icons.format_quote_rounded,
      AppIcon.decisionReject => Icons.close_rounded,
      AppIcon.decisionApprove => Icons.check_rounded,
      AppIcon.edit => Icons.edit_outlined,
      AppIcon.accessDenied => Icons.lock_outline_rounded,
      AppIcon.loadError => Icons.cloud_off_rounded,
      AppIcon.emptyList => Icons.inbox_outlined,
      AppIcon.noResults => Icons.search_off_rounded,
      AppIcon.folder => Icons.folder_outlined,
      AppIcon.recordEmployment => Icons.badge_outlined,
      AppIcon.recordAssignment => Icons.swap_horiz_rounded,
      AppIcon.recordAttendance => Icons.calendar_month_outlined,
      AppIcon.recordCompensation => Icons.payments_outlined,
      AppIcon.recordSalary => Icons.account_balance_wallet_outlined,
      AppIcon.recordStatutory => Icons.verified_user_outlined,
      AppIcon.recordBanking => Icons.account_balance_outlined,
      AppIcon.recordIdentity => Icons.perm_identity_rounded,
      AppIcon.recordExperience => Icons.work_history_outlined,
      AppIcon.recordEducation => Icons.school_outlined,
      AppIcon.recordDependents => Icons.family_restroom_outlined,
      AppIcon.recordDocuments => Icons.folder_open_outlined,
      AppIcon.expandMore => Icons.keyboard_arrow_down_rounded,
      AppIcon.expandLess => Icons.keyboard_arrow_up_rounded,
      AppIcon.arrowBack => Icons.arrow_back_rounded,
      AppIcon.chevronLeft => Icons.chevron_left_rounded,
      AppIcon.close => Icons.close_rounded,
      AppIcon.info => Icons.info_outline_rounded,
      AppIcon.warning => Icons.warning_amber_rounded,
      AppIcon.delete => Icons.delete_outline_rounded,
      AppIcon.nightShift => Icons.dark_mode_rounded,
      AppIcon.calendarMonth => Icons.calendar_month_outlined,
      AppIcon.contactCall => Icons.call_outlined,
      AppIcon.contactMail => Icons.mail_outline_rounded,
      AppIcon.contactChat => Icons.chat_outlined,
      AppIcon.moreActions => Icons.more_vert_rounded,
      AppIcon.locked => Icons.lock_outline_rounded,
      AppIcon.workRole => Icons.work_outline_rounded,
      AppIcon.person => Icons.person_outline_rounded,
      AppIcon.emergencyContact => Icons.emergency_outlined,
      AppIcon.contactDetails => Icons.contact_phone_outlined,
      AppIcon.location => Icons.location_on_outlined,
      AppIcon.eventAvailable => Icons.event_available_outlined,
      AppIcon.download => Icons.file_download_outlined,
      AppIcon.offline => Icons.wifi_off_rounded,
      AppIcon.upload => Icons.upload_file_outlined,
      AppIcon.copyLink => Icons.content_copy_rounded,
    };
  }
}
