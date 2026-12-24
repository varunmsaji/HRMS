import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/nav/nav_entries.dart';
import 'package:hrms_mobile/core/theme/app_theme.dart';
import 'package:hrms_mobile/features/attendance/data/attendance_repository.dart';
import 'package:hrms_mobile/features/attendance/domain/attendance_totals.dart';
import 'package:hrms_mobile/features/attendance/domain/attendance_filters.dart';
import 'package:hrms_mobile/features/dashboard/data/dashboard_repository.dart';
import 'package:hrms_mobile/features/dashboard/presentation/dashboard_screen.dart';

import 'support/fake_auth.dart';

/// The company dashboard — web `components/dashboard/dashboard-overview.tsx`.

class _Repo implements DashboardRepository {
  _Repo({this.overview = const {'total': 12, 'present': 8, 'on_leave': 1, 'absent': 1, 'not_checked_in': 2}, this.insights = const {}, this.queues = const {}, this.onboarding = const {}, this.branches = const []});
  final Map<String, dynamic> overview;
  final Map<String, dynamic> insights;
  final Map<String, PendingQueue> queues;
  final Map<String, int> onboarding;
  final List<({String id, String name})> branches;
  final insightScopes = <String>[];
  final insightBranches = <String?>[];
  final overviewBranches = <String?>[];

  @override
  Future<CompanyDashboardSummary> getCompanyDashboard() async => CompanyDashboardSummary.fromJson({
        'setup_progress': {'status': 'COMPLETE', 'steps_completed': 5, 'steps_total': 5},
        'employee_count': 12,
      });

  @override
  Future<CompanyProfileSummary> getCompanyProfile() async => CompanyProfileSummary(id: 'c-1', name: 'Acme', status: 'ACTIVE');

  @override
  Future<AttendanceOverviewSummary> getAttendanceOverview({String? branchId}) async {
    overviewBranches.add(branchId);
    return AttendanceOverviewSummary.fromJson(branchId == null ? overview : {...overview, 'present': 3});
  }

  @override
  Future<List<({String id, String name})>> activeBranches() async => branches;

  @override
  Future<CompanyInsights> getInsights({String leaveScope = 'month', String? branchId}) async {
    insightScopes.add(leaveScope);
    insightBranches.add(branchId);
    return CompanyInsights.fromJson({...insights, if (leaveScope == 'year') 'leave_statistics': {'total_days': 0, 'by_type': []}});
  }

  @override
  Future<int> countPending(String path, Map<String, dynamic> filters) async => onboarding[filters['status']] ?? 0;

  @override
  Future<PendingQueue> pendingQueue(String kind, String path, Map<String, dynamic> filters, {String timeField = 'submitted_at', int size = 5}) async =>
      queues[kind] ?? PendingQueue(total: 0, items: const []);

  @override
  Future<Map<String, String>> employeeNames(Iterable<String> ids) async => {'e-1': 'Asha Rao', 'e-2': 'Ravi K'};

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _FailingRepo extends _Repo {
  @override
  Future<AttendanceOverviewSummary> getAttendanceOverview({String? branchId}) async => throw ApiError(status: 500, code: 'SERVER_ERROR', message: 'boom');

  @override
  Future<CompanyInsights> getInsights({String leaveScope = 'month', String? branchId}) async => throw ApiError(status: 403, code: 'FORBIDDEN', message: 'no');

  @override
  Future<PendingQueue> pendingQueue(String kind, String path, Map<String, dynamic> filters, {String timeField = 'submitted_at', int size = 5}) async => throw ApiError(status: 0, code: 'NETWORK_ERROR', message: 'offline');
}

class _AttendanceRepo implements AttendanceRepository {
  _AttendanceRepo({this.fail = false});
  bool fail;
  final summaryBranches = <String?>[];

  @override
  Future<AttendanceTotals> attendanceSummary({required String dateFrom, required String dateTo, AttendanceFilters? filters}) async {
    summaryBranches.add(filters?.branchId);
    if (fail) throw ApiError(status: 500, code: 'SERVER_ERROR', message: 'boom');
    return AttendanceTotals.fromJson({
      'date_from': dateFrom,
      'date_to': dateTo,
      'focus_date': dateTo,
      'compare_date': dateFrom,
      'daily': [
        {'date': dateFrom, 'expected': 10, 'present': 9, 'rate': 90.0},
        {'date': dateTo, 'expected': 10, 'present': 8, 'rate': 80.0},
      ],
      'focus': <String, dynamic>{},
      'punctuality': <String, dynamic>{},
      'by_department': [
        {'id': 'd-1', 'name': 'Engineering', 'headcount': 7},
        {'id': 'd-2', 'name': 'Support', 'headcount': 3},
      ],
    });
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Future<_Repo> _pump(WidgetTester tester, List<String> permissions, [_Repo? r, AttendanceRepository? attendance]) async {
  final repo = r ?? _Repo();
  tester.view.physicalSize = const Size(400, 3000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    overrides: [dashboardRepositoryProvider.overrideWithValue(repo), fakeAuth(permissions), if (attendance != null) attendanceRepositoryProvider.overrideWithValue(attendance)],
    child: MaterialApp(theme: AppTheme.light, home: const DashboardScreen()),
  ));
  await tester.pumpAndSettle();
  return repo;
}

void main() {
  test('a half day is its own figure and the chart still adds up to the total', () {
    final o = AttendanceOverviewSummary.fromJson({'total': 10, 'present': 4, 'half_day': 2, 'on_leave': 1, 'absent': 1, 'remote_work': 0, 'on_duty': 0});
    expect(o.halfDay, 2);
    expect(o.present, 4);
    // Present, half day, leave and absent are named; the other two fall in "Others".
    expect(o.others, 2);
    expect(o.nobodyRecorded, isFalse);
  });

  group('weekly attendance and department headcount', () {
    testWidgets('shown with the daily rates and each department', (tester) async {
      await _pump(tester, const [dashboardCompanyView, attendanceView, attendanceViewAll], null, _AttendanceRepo());
      expect(find.text('Weekly Attendance'), findsOneWidget);
      expect(find.text('90%'), findsOneWidget);
      expect(find.text('80%'), findsOneWidget);
      expect(find.text('Headcount by Department'), findsOneWidget);
      expect(find.text('Engineering'), findsOneWidget);
      expect(find.text('7'), findsWidgets);
    });

    testWidgets('left out when the summary cannot be read', (tester) async {
      await _pump(tester, const [dashboardCompanyView, attendanceView, attendanceViewAll], null, _AttendanceRepo(fail: true));
      expect(find.text('Weekly Attendance'), findsNothing);
      expect(find.text('Headcount by Department'), findsNothing);
    });

    testWidgets('follows the selected branch', (tester) async {
      // The summary filter only takes a UUID, as real branch ids are.
      const pune = '00000000-0000-0000-0000-0000000000b2';
      final attendance = _AttendanceRepo();
      await _pump(tester, const [dashboardCompanyView, attendanceView, attendanceViewAll], _Repo(branches: const [(id: 'b-1', name: 'Kochi'), (id: pune, name: 'Pune')]), attendance);
      expect(attendance.summaryBranches, [null]);

      await tester.tap(find.byKey(const Key('dashboard-branch')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Pune').last);
      await tester.pumpAndSettle();

      expect(attendance.summaryBranches, [null, pune]);
    });

    testWidgets('read again on pull to refresh, and dropped if that read fails', (tester) async {
      final attendance = _AttendanceRepo();
      await _pump(tester, const [dashboardCompanyView, attendanceView, attendanceViewAll], null, attendance);
      expect(attendance.summaryBranches, hasLength(1));

      attendance.fail = true;
      await tester.widget<RefreshIndicator>(find.byType(RefreshIndicator)).onRefresh();
      await tester.pumpAndSettle();

      expect(attendance.summaryBranches, hasLength(2));
      expect(find.text('Weekly Attendance'), findsNothing);
    });

    testWidgets('left out without ATTENDANCE.VIEW_ALL', (tester) async {
      await _pump(tester, const [dashboardCompanyView, attendanceView], null, _AttendanceRepo());
      expect(find.text('Weekly Attendance'), findsNothing);
    });
  });

  group('branch picker', () {
    testWidgets('hidden with one branch or none, as on web', (tester) async {
      await _pump(tester, const [dashboardCompanyView, attendanceView], _Repo(branches: const [(id: 'b-1', name: 'Kochi')]));
      expect(find.byKey(const Key('dashboard-branch')), findsNothing);
    });

    testWidgets('narrows the attendance overview and insights to one branch', (tester) async {
      final repo = await _pump(
        tester,
        const [dashboardCompanyView, attendanceView],
        _Repo(branches: const [(id: 'b-1', name: 'Kochi'), (id: 'b-2', name: 'Pune')]),
      );
      expect(find.text('All branches'), findsOneWidget);
      expect(repo.overviewBranches, [null]);
      expect(repo.insightBranches, [null]);

      await tester.tap(find.byKey(const Key('dashboard-branch')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Pune').last);
      await tester.pumpAndSettle();

      expect(repo.overviewBranches, [null, 'b-2']);
      expect(repo.insightBranches, [null, 'b-2']);
      expect(find.text('3'), findsWidgets, reason: "Pune's present count replaces the company's");
    });
  });

  group('shortcut tiles', () {
    testWidgets('offer only what the viewer can open, as the menu does', (tester) async {
      await _pump(tester, const [dashboardCompanyView, employeeViewAll]);
      expect(find.text('Employees'), findsOneWidget);
      expect(find.text('Company'), findsNothing);
      expect(find.text('Rosters'), findsNothing);
    });

    testWidgets('no tiles at all when none can be opened', (tester) async {
      await _pump(tester, const [dashboardCompanyView]);
      for (final label in ['Employees', 'Onboarding', 'Attendance', 'Balances', 'Rosters', 'Corrections', 'Company']) {
        expect(find.text(label), findsNothing, reason: label);
      }
    });
  });

  group('figures', () {
    testWidgets("headline tiles carry web's comparisons and notes", (tester) async {
      await _pump(
        tester,
        const [dashboardCompanyView, attendanceView],
        _Repo(
          overview: const {'total': 20, 'present': 12, 'on_leave': 2, 'absent': 1, 'expected_employees': 18, 'late': 3, 'half_day_leave': 1},
          insights: const {'kpi_comparison': {'headcount_prev_month_end': 16, 'yesterday': '2026-11-08', 'yesterday_present': 10, 'yesterday_on_leave': 4}},
        ),
      );
      expect(find.text('Total Employees'), findsOneWidget); // tile labels
      expect(find.text('20'), findsWidgets); // the tile, and the chart's total
      expect(find.text('+25% vs last month · 18 expected to work today'), findsOneWidget);
      expect(find.text('+20% vs yesterday · 3 late arrivals'), findsOneWidget);
      expect(find.text('-50% vs yesterday · 1 half-day'), findsOneWidget);
    });

    testWidgets("the attendance chart uses web's buckets", (tester) async {
      await _pump(tester, const [dashboardCompanyView, attendanceView], _Repo(overview: const {'total': 10, 'present': 4, 'on_leave': 1, 'absent': 1, 'remote_work': 2, 'on_duty': 1}));
      expect(find.text('Attendance Overview'), findsOneWidget);
      for (final label in ['WFH', 'On duty', 'Others']) {
        expect(find.textContaining(label), findsWidgets, reason: label);
      }
    });

    testWidgets('nobody checked in yet: a note, not an empty ring', (tester) async {
      await _pump(tester, const [dashboardCompanyView, attendanceView], _Repo(overview: const {'total': 10, 'expected_employees': 9}));
      expect(find.text('No check-ins recorded yet'), findsOneWidget);
      expect(find.text('10 employees · 9 expected to work today'), findsOneWidget);
    });

    testWidgets('pending approvals count onboarding and list the newest requests with names', (tester) async {
      await _pump(
        tester,
        const [dashboardCompanyView, leaveApplicationApprove, onboardingReview, onboardingView],
        _Repo(
          queues: {
            'leave': PendingQueue(total: 3, items: [
              PendingItem(kind: 'leave', id: 'l-1', employeeId: 'e-1', at: '2026-11-08T05:00:00Z'),
              PendingItem(kind: 'leave', id: 'l-2', employeeId: 'e-2', at: '2026-11-09T05:00:00Z'),
            ]),
          },
          onboarding: const {'SUBMITTED': 2, 'INVITED': 1},
        ),
      );
      expect(find.text('Waiting for you'), findsOneWidget);
      // 3 leave + 2 awaiting HR review; the case waiting on the candidate is not HR's decision.
      expect(find.text('5 need your decision'), findsOneWidget);
      expect(find.text('Onboarding'), findsWidgets, reason: 'a chip per waiting queue');
      expect(find.textContaining('Leave · Ravi K'), findsOneWidget);
      expect(find.textContaining('Leave · Asha Rao'), findsOneWidget);
      expect(tester.getTopLeft(find.text('Waiting for you')).dy, greaterThan(tester.getTopLeft(find.text('Total Employees')).dy), reason: 'Stitch order: the headline tiles, then what needs a decision');
      expect(find.textContaining('Ravi K'), findsOneWidget);
      expect(find.textContaining('Asha Rao'), findsOneWidget);
      // Newest first.
      expect(tester.getTopLeft(find.textContaining('Ravi K')).dy, lessThan(tester.getTopLeft(find.textContaining('Asha Rao')).dy));
    });

    testWidgets('onboarding is not counted without both onboarding permissions', (tester) async {
      await _pump(
        tester,
        const [dashboardCompanyView, leaveApplicationApprove, onboardingReview],
        _Repo(queues: {'leave': PendingQueue(total: 3, items: const [])}, onboarding: const {'SUBMITTED': 2}),
      );
      expect(find.text('3 need your decision'), findsOneWidget);
      expect(find.text('Open the Approvals inbox to see them.'), findsOneWidget);
    });

    testWidgets('a block that fails to load says so with a retry; a refused one is left out', (tester) async {
      await _pump(tester, const [dashboardCompanyView, attendanceView, leaveApplicationApprove], _FailingRepo());
      expect(find.text('Attendance Overview'), findsOneWidget);
      expect(find.text('Waiting for you'), findsOneWidget);
      expect(find.text('Couldn\'t load this.'), findsNWidgets(2));
      expect(find.text('Leave Statistics'), findsNothing, reason: 'a 403 is "not for you", not a failure');
    });

    testWidgets('leave statistics switch between this month and this year', (tester) async {
      final repo = await _pump(
        tester,
        const [dashboardCompanyView],
        _Repo(insights: const {
          'leave_statistics': {
            'period_start': '2026-11-01',
            'period_end': '2026-11-30',
            'total_days': 4,
            'by_type': [{'leave_type_id': 't-1', 'name': 'Casual Leave', 'days': 4}],
          },
        }),
      );
      expect(find.text('Leave Statistics'), findsOneWidget);
      expect(find.text('01 Nov 2026 – 30 Nov 2026'), findsOneWidget);
      expect(find.textContaining('Casual'), findsWidgets);
      await tester.tap(find.text('This Year'));
      await tester.pumpAndSettle();
      expect(repo.insightScopes.last, 'year');
      expect(find.text('No approved leave in this period.'), findsOneWidget);
    });
  });

  test('menuAllows follows the menu entry, and payroll stays hidden while paused', () {
    expect(menuAllows('/app/employees', const [employeeViewAll]), isTrue);
    expect(menuAllows('/app/employees', const [attendanceView]), isFalse);
    expect(menuAllows('/app/payroll/pay-runs', const [payrollRunView], payroll: false), isFalse);
    expect(menuAllows('/app/payroll/pay-runs', const [payrollRunView], payroll: true), isTrue);
    expect(menuAllows('/app/not-in-the-menu', const []), isTrue);
  });
}
