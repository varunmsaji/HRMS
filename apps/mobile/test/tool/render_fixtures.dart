// Fake API data for render_all_test.dart. Add a path here when a screen renders empty.
//
// Each record starts from the backend-generated "full" contract fixture (so every field the model
// needs exists) and overrides the fields a screen actually shows with realistic values.
import 'dart:convert';
import 'dart:io';

/// Thursday 17 Dec 2026 is "today" in the renders (the harness does not fake the clock, so screens
/// that print today's date show the machine's date; the fixtures are dated around December 2026).
Map<String, dynamic> mk(String schema, [Map<String, dynamic> over = const {}]) {
  final base = jsonDecode(File('test/fixtures/contract/$schema.full.json').readAsStringSync()) as Map<String, dynamic>;
  return {...base, ...over};
}

String _two(int n) => n.toString().padLeft(2, '0');

Map<String, dynamic> _day(int d, String status, {String? inAt, String? outAt, int worked = 0, bool late = false, int lateMin = 0, String? dayType}) => {
      'id': 'ad-$d',
      'employee_id': 'e-1',
      'attendance_date': '2026-12-${_two(d)}',
      'attendance_status': status,
      'timezone': 'Asia/Kolkata',
      'actual_first_in': inAt == null ? null : '2026-12-${_two(d)}T$inAt:00Z',
      'actual_last_out': outAt == null ? null : '2026-12-${_two(d)}T$outAt:00Z',
      'worked_minutes': worked,
      'is_locked': false,
      'is_late': late,
      'late_minutes': lateMin,
      'calculation_version': 2,
      'calculated_at': '2026-12-${_two(d)}T13:00:00Z',
      'calendar_day_type': dayType,
    };

List<Map<String, dynamic>> _attendanceDays() => [
      for (var d = 1; d <= 17; d++)
        switch (DateTime(2026, 12, d).weekday) {
          DateTime.saturday || DateTime.sunday => _day(d, 'NOT_EXPECTED', dayType: 'WEEKLY_OFF'),
          _ when d == 9 => _day(d, 'ABSENT'),
          _ when d == 15 => _day(d, 'HALF_DAY', inAt: '03:45', outAt: '08:15', worked: 270, late: true, lateMin: 15),
          _ when d == 16 => _day(d, 'PRESENT', inAt: '03:32', outAt: '12:45', worked: 553),
          _ when d == 17 => _day(d, 'INCOMPLETE', inAt: '03:32'),
          _ => _day(d, 'PRESENT', inAt: '03:40', outAt: '12:40', worked: 540),
        },
    ];

Map<String, dynamic> _leave(String id, String type, String status, String from, String to, String days, String reason) => mk('leave.LeaveApplicationRead', {
      'id': id,
      'employee_id': 'e-1',
      'leave_type_id': type == 'Casual Leave' ? 'lt-1' : 'lt-2',
      'status': status,
      'start_date': from,
      'end_date': to,
      'total_days': days,
      'lop_days': '0.00',
      'reason': reason,
      'submitted_at': '2026-12-10T06:00:00Z',
      'approval_stage': 'MANAGER',
      'approval_chain': 'MANAGER',
      'actions': <Object?>[],
      'days': <Object?>[],
      'rejection_reason': null,
      'cancellation_reason': null,
      'cancelled_at': null,
      'reviewed_at': null,
      'reviewer_comment': null,
      'attachment_reference': null,
      'expected_delivery_date': null,
    });

Map<String, List<Map<String, dynamic>>> renderLists() => {
      '/attendance/face-enrollment/roster': [
        for (final (i, n) in ['Aarav Mehta', 'Sophia Lin'].indexed)
          {
            'employee_id': 'e-${i + 1}',
            'employee_code': 'E-${i + 1}',
            'employee_name': n,
            'enrollment_state': 'PENDING_APPROVAL',
            'has_login': true,
            'window_expires_at': null,
            'tries_used_up': false,
            'submitted_at': '2026-10-0${i + 1}T05:00:00Z',
          },
      ],
      '/employees': [
        for (final (i, n) in [('Aarav', 'Mehta'), ('Rohan', 'Kapoor'), ('Sophia', 'Lin'), ('Marcus', 'Klein')].indexed)
          mk('employee.EmployeeRead', {
            'id': 'e-${i + 1}',
            'employee_code': 'E-${i + 1}',
            'first_name': n.$1,
            'last_name': n.$2,
            'middle_name': null,
            'display_name': '${n.$1} ${n.$2}',
            'status': 'ACTIVE',
            'is_active': true,
          }),
      ],

      '/branches': [
        mk('organisation.BranchRead', {'id': 'b-1', 'code': 'HQ', 'name': 'HQ — Bengaluru', 'city': 'Bengaluru', 'address_line1': '42 Residency Road', 'address_line2': null, 'state_code': 'KA', 'pincode': '560001', 'timezone': 'Asia/Kolkata', 'is_active': true, 'latitude': '12.9716', 'longitude': '77.5946', 'geofence_radius_m': 150}),
        mk('organisation.BranchRead', {'id': 'b-2', 'code': 'DT', 'name': 'Downtown Hub', 'city': 'Bengaluru', 'address_line1': '18 MG Road', 'address_line2': null, 'state_code': 'KA', 'pincode': '560025', 'timezone': 'Asia/Kolkata', 'is_active': true, 'latitude': '12.9750', 'longitude': '77.6050', 'geofence_radius_m': 100}),
      ],
      '/attendance/geofences': [
        {'branch_id': 'b-1', 'name': 'HQ — Bengaluru', 'is_active': true, 'configured': true, 'assigned_employee_count': 12, 'authorized_employee_count': 2, 'latitude': 12.9716, 'longitude': 77.5946, 'radius_m': 150},
        {'branch_id': 'b-2', 'name': 'Downtown Hub', 'is_active': true, 'configured': true, 'assigned_employee_count': 6, 'authorized_employee_count': 0, 'latitude': 12.975, 'longitude': 77.605, 'radius_m': 100},
        {'branch_id': 'b-3', 'name': 'North Gate Annex', 'is_active': false, 'configured': false, 'assigned_employee_count': 0, 'authorized_employee_count': 0, 'latitude': null, 'longitude': null, 'radius_m': null},
      ],
      '/shifts': [
        mk('organisation.ShiftRead', {'id': 's-1', 'code': 'GEN', 'name': 'General', 'start_time': '09:00:00', 'end_time': '18:00:00', 'current_start_time': '09:00:00', 'current_end_time': '18:00:00', 'is_night_shift': false, 'is_cross_midnight': false, 'is_active': true, 'current_shift_type': 'FIXED', 'current_window_start': null, 'current_window_end': null}),
        mk('organisation.ShiftRead', {'id': 's-2', 'code': 'NGT', 'name': 'Night', 'start_time': '22:00:00', 'end_time': '06:00:00', 'current_start_time': '22:00:00', 'current_end_time': '06:00:00', 'is_night_shift': true, 'is_cross_midnight': true, 'is_active': true, 'current_shift_type': 'FIXED', 'current_window_start': null, 'current_window_end': null}),
        mk('organisation.ShiftRead', {'id': 's-3', 'code': 'EVE', 'name': 'Evening', 'start_time': '14:00:00', 'end_time': '23:00:00', 'current_start_time': '14:00:00', 'current_end_time': '23:00:00', 'is_night_shift': false, 'is_cross_midnight': false, 'is_active': true, 'current_shift_type': 'FIXED', 'current_window_start': null, 'current_window_end': null}),
      ],
      '/rosters': [
        for (var d = 14; d <= 20; d++)
          for (final (i, sh) in ['s-1', 's-3', 's-2', 's-1'].indexed)
            mk('attendance.ShiftRosterRead', {'id': 'r-$d-$i', 'employee_id': 'e-${i + 1}', 'roster_date': '2026-12-$d', 'shift_id': sh, 'is_week_off_override': false, 'is_holiday_working_override': false, 'status': 'PUBLISHED', 'version': 1}),
      ],
      '/payroll/pay-runs': [
        mk('payroll.PayRunRead', {'id': 'pr-1', 'month': '2026-12', 'status': 'DRAFT', 'employee_count': 48, 'gross_minor': 456000000, 'deductions_minor': 79600000, 'net_minor': 376400000, 'employer_contributions_minor': 54700000, 'pay_date': '2026-12-31', 'period_start': '2026-12-01', 'period_end': '2026-12-31', 'error_count': 0, 'warning_count': 2, 'variance_flag_count': 3, 'variance_open_count': 1, 'days_in_month': 31}),
        mk('payroll.PayRunRead', {'id': 'pr-2', 'month': '2026-11', 'status': 'PAID', 'employee_count': 47, 'gross_minor': 447000000, 'deductions_minor': 78100000, 'net_minor': 368900000, 'employer_contributions_minor': 53600000, 'pay_date': '2026-11-30', 'period_start': '2026-11-01', 'period_end': '2026-11-30', 'error_count': 0, 'warning_count': 0, 'variance_flag_count': 0, 'variance_open_count': 0, 'days_in_month': 30}),
      ],
      '/legal-entities': [
        {'id': 'le-1', 'name': 'Staff Spectrum Services Pvt Ltd', 'is_active': true, 'version': 1},
      ],
      '/onboarding-cases': [
        for (final (i, n) in [('Jordan', 'Mercer', 'INVITED'), ('Priya', 'Nair', 'IN_PROGRESS'), ('Kabir', 'Shah', 'SUBMITTED'), ('Anita', 'Rao', 'COMPLETED')].indexed)
          mk('onboarding.OnboardingCaseRead', {'id': 'oc-${i + 1}', 'candidate_first_name': n.$1, 'candidate_last_name': n.$2, 'personal_email': '${n.$1.toLowerCase()}@example.com', 'personal_mobile': '+91 90000 0000$i', 'proposed_joining_date': '2027-01-15', 'status': n.$3, 'employee_id': null}),
      ],
      '/users': [
        for (final (i, n) in [('Neha', 'Sharma', 'HR_ADMIN'), ('Aarav', 'Mehta', 'EMPLOYEE'), ('Rohan', 'Kapoor', 'MANAGER')].indexed)
          mk('account_invite.UserSummary', {'user_id': 'u-${i + 1}', 'email': '${n.$1.toLowerCase()}@example.com', 'first_name': n.$1, 'last_name': n.$2, 'status': 'ACTIVE', 'is_primary': i == 0, 'role_codes': [n.$3], 'branch_ids': <String>[]}),
      ],
      '/payroll/statutory-rates': [
        mk('payroll.StatutoryRateRead', {'id': 'sr-1', 'scheme': 'PF', 'state_code': null, 'effective_from': '2026-04-01', 'effective_to': null, 'is_seeded': true, 'verified': true, 'notes': null}),
      ],
      '/attendance-periods': [
        mk('attendance.AttendancePeriodRead', {'id': 'ap-1', 'label': 'December 2026', 'period_start': '2026-12-01', 'period_end': '2026-12-31', 'status': 'OPEN', 'actions': <Object?>[], 'reopen_reason': null, 'closed_at': null, 'reopened_at': null, 'last_validation_status': null, 'last_validated_at': null}),
        mk('attendance.AttendancePeriodRead', {'id': 'ap-2', 'label': 'November 2026', 'period_start': '2026-11-01', 'period_end': '2026-11-30', 'status': 'CLOSED', 'actions': <Object?>[], 'reopen_reason': null, 'reopened_at': null, 'last_validation_status': 'PASSED', 'last_validated_at': '2026-12-01T05:00:00Z'}),
      ],
      '/attendance/days': _attendanceDays(),
      '/attendance/punches': [
        mk('attendance.PunchRead', {'id': 'p-1', 'employee_id': 'e-1', 'direction': 'IN', 'source': 'MOBILE', 'punch_time': '2026-12-17T03:32:00Z', 'geofence': null, 'reference': null, 'supersedes_punch_id': null}),
      ],
      '/leave-types': [
        mk('leave.LeaveTypeRead', {'id': 'lt-1', 'code': 'CL', 'name': 'Casual Leave', 'statutory_category': null}),
        mk('leave.LeaveTypeRead', {'id': 'lt-2', 'code': 'SL', 'name': 'Sick Leave', 'statutory_category': null}),
        mk('leave.LeaveTypeRead', {'id': 'lt-3', 'code': 'EL', 'name': 'Earned Leave', 'statutory_category': null}),
      ],
      '/leave-applications': [
        _leave('l-1', 'Casual Leave', 'SUBMITTED', '2026-12-24', '2026-12-26', '3.00', 'Attending a family wedding out of town.'),
        _leave('l-2', 'Sick Leave', 'APPROVED', '2026-11-18', '2026-11-18', '1.00', 'Fever; doctor advised rest.'),
        _leave('l-3', 'Casual Leave', 'REJECTED', '2026-10-05', '2026-10-06', '2.00', 'Personal errand.'),
      ],
      '/leave-balances': [
        mk('leave.LeaveBalanceRead', {'employee_id': 'e-1', 'leave_type_id': 'lt-1', 'leave_type_code': 'CL', 'leave_type_name': 'Casual Leave', 'balance': '8.00', 'reserved_balance': '3.00'}),
        mk('leave.LeaveBalanceRead', {'employee_id': 'e-1', 'leave_type_id': 'lt-2', 'leave_type_code': 'SL', 'leave_type_name': 'Sick Leave', 'balance': '5.00', 'reserved_balance': '0.00'}),
        mk('leave.LeaveBalanceRead', {'employee_id': 'e-1', 'leave_type_id': 'lt-3', 'leave_type_code': 'EL', 'leave_type_name': 'Earned Leave', 'balance': '12.50', 'reserved_balance': '0.00'}),
      ],
      '/leave-ledger': [
        mk('leave.LeaveLedgerEntryRead', {'employee_id': 'e-1', 'leave_type_id': 'lt-1', 'entry_type': 'ACCRUAL', 'amount': '1.00', 'balance_after': '8.00', 'effective_date': '2026-12-01', 'note': 'Monthly accrual'}),
        mk('leave.LeaveLedgerEntryRead', {'employee_id': 'e-1', 'leave_type_id': 'lt-2', 'entry_type': 'CONSUMPTION', 'amount': '-1.00', 'balance_after': '5.00', 'effective_date': '2026-11-18', 'note': 'Sick leave'}),
      ],
      '/me/payslips': [
        for (final (m, pay, net) in [('2026-11', '2026-11-30', 7842000), ('2026-10', '2026-10-31', 7842000), ('2026-09', '2026-09-30', 7710000)])
          mk('payroll.PayslipSummaryRead', {'pay_run_id': 'run-$m', 'month': m, 'pay_date': pay, 'net_minor': net, 'status': 'FINALISED'}),
      ],
      '/notifications': [
        {'id': 'n-1', 'type': 'LEAVE', 'title': 'Leave approved', 'body': 'Your sick leave on 18 Nov was approved by Neha Sharma.', 'is_read': false, 'created_at': '2026-12-17T04:10:00Z', 'action_url': '/app/leave-applications/l-2', 'action_label': 'View'},
        {'id': 'n-2', 'type': 'PAYROLL', 'title': 'Payslip ready', 'body': 'Your November 2026 payslip is available.', 'is_read': false, 'created_at': '2026-12-01T05:00:00Z', 'action_url': '/app/me/payslips/run-2026-11', 'action_label': 'Open'},
        {'id': 'n-3', 'type': 'ATTENDANCE', 'title': 'Correction request decided', 'body': 'Your regularization for 9 Dec was rejected.', 'is_read': true, 'created_at': '2026-12-11T09:00:00Z', 'action_url': null, 'action_label': null},
      ],
    };

Map<String, Map<String, dynamic>> renderObjects() => {
      '/companies/current': mk('organisation.CompanyProfileRead', {'id': 'c-1', 'name': 'Staff Spectrum Services', 'legal_name': 'Staff Spectrum Services Pvt Ltd', 'status': 'ACTIVE', 'timezone': 'Asia/Kolkata', 'currency': 'INR', 'country_code': 'IN'}),
      '/dashboards/company': {'setup_progress': {'status': 'COMPLETE', 'steps_completed': 8, 'steps_total': 8}, 'subscription': {'plan_code': 'PRO', 'status': 'ACTIVE', 'trial_ends_at': null}, 'branch_count': 2, 'department_count': 5, 'employee_count': 48},
      '/attendance/summary': {'date_from': '2026-12-12', 'date_to': '2026-12-18', 'focus_date': '2026-12-18', 'compare_date': '2026-12-11', 'daily': [{'date': '2026-12-12', 'expected': 46, 'present': 43, 'rate': 94.0},{'date': '2026-12-13', 'expected': 46, 'present': 42, 'rate': 91.0},{'date': '2026-12-14', 'expected': 46, 'present': 40, 'rate': 88.0},{'date': '2026-12-15', 'expected': 46, 'present': 43, 'rate': 93.0},{'date': '2026-12-16', 'expected': 46, 'present': 39, 'rate': 85.0},{'date': '2026-12-17', 'expected': 46, 'present': 28, 'rate': 60.0},{'date': '2026-12-18', 'expected': 46, 'present': 41, 'rate': 90.0}], 'focus': <String, dynamic>{}, 'punctuality': <String, dynamic>{}, 'by_department': [{'id': 'd1', 'name': 'Engineering', 'headcount': 18}, {'id': 'd2', 'name': 'Operations', 'headcount': 12}, {'id': 'd3', 'name': 'Sales', 'headcount': 9}, {'id': 'd4', 'name': 'Support', 'headcount': 6}, {'id': 'd5', 'name': 'HR & Admin', 'headcount': 3}]},
      '/dashboards/company/attendance-overview': {'total': 48, 'present': 33, 'half_day': 2, 'on_leave': 4, 'absent': 3, 'remote_work': 3, 'on_duty': 1, 'expected_employees': 46, 'late': 5, 'half_day_leave': 1},
      '/dashboards/company/insights': {
        'kpi_comparison': {'headcount_prev_month_end': 46, 'yesterday_present': 35, 'yesterday_on_leave': 3},
        'leave_statistics': {'period_start': '2026-12-01', 'period_end': '2026-12-31', 'total_days': 42, 'by_type': [{'name': 'Casual Leave', 'days': 18}, {'name': 'Sick Leave', 'days': 9}, {'name': 'Earned Leave', 'days': 15}]},
        'recent_activities': [
          {'title': 'Leave approved', 'subject': 'Aarav Mehta', 'detail': 'Casual Leave, 24–26 Dec', 'occurred_at': '2026-12-17T05:00:00Z'},
          {'title': 'New joiner', 'subject': 'Jordan Mercer', 'detail': 'Senior Product Designer', 'occurred_at': '2026-12-16T09:00:00Z'},
        ],
      },
      '/employees/directory/summary': {'total': 48, 'active': 45, 'on_probation': 5, 'on_notice': 2, 'department_count': 5, 'department_names': ['Engineering', 'Operations', 'Support', 'Sales', 'Product']},
      '/employees/directory/rows': {'rows': [for (final (i, d) in [('Engineering', 'Senior Engineer'), ('Operations', 'Ops Lead'), ('Support', 'Support Agent'), ('Operations', 'Security Lead')].indexed) {'employee_id': 'e-${i + 1}', 'designation': d.$2, 'department': d.$1, 'branch': 'HQ — Bengaluru', 'manager_name': 'Neha Sharma', 'shift_name': 'General', 'department_id': 'd-$i', 'branch_id': 'b-1'}]},
      '/leave-year-setting': mk('leave.LeaveYearSettingRead', {'leave_year_type': 'FINANCIAL_YEAR', 'start_month': 4, 'start_day': 1}),
      '/leave-applications/decision-center': _leaveDecision(),
      '/regularizations/decision-center': _regDecision(),

      '/notifications/unread-count': {'unread_count': 2},
      '/employee-work-profile/me': {
        'shift': {'name': 'General Shift', 'start_time': '09:00:00', 'end_time': '18:00:00', 'timezone': 'Asia/Kolkata'},
        'work_location': {'name': 'HQ — Bengaluru', 'address_line1': '42 Residency Road', 'city': 'Bengaluru'},
        'designation': 'Senior Engineer',
        'department': 'Engineering',
      },
      '/employees/e-1': mk('employee.EmployeeRead', {
        'id': 'e-1',
        'employee_code': 'E-1',
        'first_name': 'Aarav',
        'last_name': 'Mehta',
        'middle_name': null,
        'display_name': 'Aarav Mehta',
        'status': 'ACTIVE',
        'gender': 'MALE',
        'marital_status': 'SINGLE',
        'blood_group': 'B+',
        'nationality': 'Indian',
        'personal_email': 'aarav.mehta@example.com',
        'personal_mobile': '+91 98450 12345',
        'date_of_birth': '1993-04-12',
        'employment_joining_date': '2022-06-01',
        'employment_last_working_day': null,
        'scheduled_deactivation_date': null,
        'photo_url': null,
        'present_city': 'Bengaluru',
        'present_state_code': 'KA',
        'present_pincode': '560001',
        'present_address_line1': '12 Lake View Road',
        'present_address_line2': null,
        'custom_fields': <String, dynamic>{},
      }),
      '/me/payslips/run-1': mk('payroll.PayslipRead', {
        'company_name': 'Staff Spectrum Services',
        'legal_entity_name': 'Staff Spectrum Services Pvt Ltd',
        'legal_entity_address': 'Bengaluru, Karnataka',
        'employee_name': 'Aarav Mehta',
        'employee_code': 'E-1',
        'designation': 'Senior Engineer',
        'department': 'Engineering',
        'month': '2026-11',
        'status': 'FINALISED',
        'pay_date': '2026-11-30',
        'period_start': '2026-11-01',
        'period_end': '2026-11-30',
        'days_in_month': 30,
        'paid_days': '30',
        'lop_days': '0',
        'gross_minor': 9500000,
        'deductions_minor': 1658000,
        'net_minor': 7842000,
        'net_in_words': 'Rupees Seventy-Eight Thousand Four Hundred Twenty Only',
        'earnings': [
          {'amount_minor': 4750000, 'component_code': 'BASIC', 'component_name': 'Basic', 'full_monthly_minor': 4750000, 'note': null},
          {'amount_minor': 1900000, 'component_code': 'HRA', 'component_name': 'House Rent Allowance', 'full_monthly_minor': 1900000, 'note': null},
          {'amount_minor': 2850000, 'component_code': 'SPL', 'component_name': 'Special Allowance', 'full_monthly_minor': 2850000, 'note': null},
        ],
        'deductions': [
          {'amount_minor': 570000, 'component_code': 'PF', 'component_name': 'Provident Fund', 'full_monthly_minor': 570000, 'note': null},
          {'amount_minor': 20000, 'component_code': 'PT', 'component_name': 'Professional Tax', 'full_monthly_minor': 20000, 'note': null},
          {'amount_minor': 1068000, 'component_code': 'TDS', 'component_name': 'Income Tax (TDS)', 'full_monthly_minor': 1068000, 'note': null},
        ],
        'employer_contributions': <Object?>[],
        'leave_balances': [
          {'balance': '8.00', 'code': 'CL', 'name': 'Casual Leave'},
          {'balance': '5.00', 'code': 'SL', 'name': 'Sick Leave'},
        ],
      }),
      '/leave-applications/l-1': _leave('l-1', 'Casual Leave', 'SUBMITTED', '2026-12-24', '2026-12-26', '3.00', 'Attending a family wedding out of town.'),
      '/employee-calendar/me': _employeeCalendar(),
    };

Map<String, dynamic> _employeeCalendar() {
  Map<String, dynamic> day(String date, String? type, {String? holiday, List<Map<String, dynamic>> leave = const []}) =>
      {'date': date, 'configured': true, 'day_type': type, 'holiday_name': holiday, 'is_holiday_named': holiday != null, 'weekly_off_fraction': type == 'WEEKLY_OFF' ? '1.00' : null, 'leave': leave};
  final dates = <String>[];
  for (var d = DateTime.utc(2026, 11, 30); !d.isAfter(DateTime.utc(2027, 1, 10)); d = d.add(const Duration(days: 1))) {
    dates.add('${d.year}-${_two(d.month)}-${_two(d.day)}');
  }
  return {
    'from_date': dates.first,
    'to_date': dates.last,
    'configuration': 'COMPLETE',
    'leave_included': true,
    'days': [
      for (final date in dates)
        switch (date) {
          '2026-12-25' => day(date, 'HOLIDAY', holiday: 'Christmas'),
          '2026-12-24' => day(date, 'WORKING', leave: [{'status': 'PENDING', 'fraction': '1.00'}]),
          _ => day(date, DateTime.parse('${date}T00:00:00Z').weekday >= DateTime.saturday ? 'WEEKLY_OFF' : 'WORKING'),
        },
    ],
  };
}

Map<String, dynamic> _leaveDecision() => {
      'summary': {'pending_count': 3, 'oldest_pending_at': '2026-12-14T06:00:00Z', 'on_leave_today': 4, 'on_leave_today_by_type': [['Casual Leave', 2], ['Sick Leave', 2]], 'active_staff': 48, 'available_pct': 91.7, 'upcoming_starts_7d': 5, 'peak_day': '2026-12-24', 'peak_day_away': 7},
      'counts': {'pending': 3, 'approved': 31, 'declined': 4},
      'items': [
        for (final (i, n) in [('Aarav Mehta', 'Casual Leave'), ('Priya Kapoor', 'Sick Leave'), ('Rohan Sharma', 'Earned Leave')].indexed)
          {'id': 'l-${i + 1}', 'employee_id': 'e-${i + 2}', 'employee_name': n.$1, 'employee_code': 'E-${i + 2}', 'designation': 'Engineer', 'department': 'Platform', 'leave_type': n.$2, 'start_date': '2026-12-${18 + i * 4}', 'end_date': '2026-12-${20 + i * 5}', 'total_days': '${3 + i}.00', 'lop_days': '0.00', 'reason': 'Family function out of town.', 'status': 'SUBMITTED', 'submitted_at': '2026-12-15T06:00:00Z', 'current_balance': '${8 - i}.00', 'post_approval_balance': '${5 - i}.00', 'department_size': 8, 'colleagues_away': [{'name': 'Asha Rao'}]},
      ],
    };

Map<String, dynamic> _regDecision() => {
      'summary': {'pending_count': 3, 'oldest_pending_at': '2026-12-15T06:00:00Z', 'window_regularized_days': 6, 'window_expected_days': 240, 'window_rate_pct': 2.5},
      'counts': {'pending': 3, 'approved': 18, 'declined': 2},
      'items': [
        for (final (i, n) in [('Aarav Mehta', 'Biometric scanner offline at North Gate'), ('Riya Kapoor', 'Client workshop; forgot mobile punch'), ('Siddharth Patel', 'Badge replacement in progress')].indexed)
          {'id': 'r-${i + 1}', 'employee_id': 'e-${i + 2}', 'employee_name': n.$1, 'employee_code': 'E-${i + 2}', 'designation': 'Engineer', 'department': 'Platform', 'attendance_date': '2026-12-1${5 - i}', 'timezone': 'Asia/Kolkata', 'shift_name': 'General', 'request_type': 'MISSING_PUNCH', 'status': 'SUBMITTED', 'approval_stage': 'MANAGER', 'submitted_at': '2026-12-16T06:00:00Z', 'reason': n.$2, 'recorded_first_in': '2026-12-1${5 - i}T03:45:00Z', 'recorded_last_out': null, 'recorded_worked_minutes': null, 'recorded_late_minutes': 15, 'recorded_status': 'INCOMPLETE', 'requested_punches': [{'direction': 'OUT', 'time': '2026-12-1${5 - i}T12:30:00Z'}], 'requested_span_minutes': 525},
      ],
    };
