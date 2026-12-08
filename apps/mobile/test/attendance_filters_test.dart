import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_client.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/export/file_share.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/features/attendance/data/attendance_repository.dart';
import 'package:hrms_mobile/features/attendance/domain/attendance_export.dart';
import 'package:hrms_mobile/features/attendance/domain/attendance_filters.dart';
import 'package:hrms_mobile/features/attendance/domain/attendance_totals.dart';
import 'package:hrms_mobile/features/attendance/domain/pattern_alerts.dart';
import 'package:hrms_mobile/features/attendance/presentation/attendance_insights_screen.dart';
import 'package:hrms_mobile/features/employees/domain/employee_directory.dart';
import 'package:hrms_mobile/features/profile/data/employee_repository.dart';
import 'package:hrms_mobile/features/profile/presentation/profile_screen.dart' show employeeRepositoryProvider;

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';
import 'support/totals_fixture.dart';

const dOps = '11111111-1111-4111-8111-111111111111';
const dSales = '22222222-2222-4222-8222-222222222222';
const bHq = '33333333-3333-4333-8333-333333333333';
const sDay = '44444444-4444-4444-8444-444444444444';
const sNight = '55555555-5555-4555-8555-555555555555';

AttendanceDay _day(String id, String emp, {String? shift, String date = '2026-10-14', String status = 'PRESENT'}) => AttendanceDay(
      id: id,
      employeeId: emp,
      attendanceDate: date,
      attendanceStatus: status,
      isLocked: false,
      raw: {'id': id, 'employee_id': emp, 'shift_id': shift},
    );

void main() {
  group('AttendanceFilters query (the one place the parameters are built)', () {
    test('nothing set sends nothing', () {
      expect(AttendanceFilters.none.toQuery(), isEmpty);
      expect(AttendanceFilters.none.isActive, isFalse);
    });

    test('each filter on its own uses the API parameter name', () {
      expect(AttendanceFilters(departmentId: dOps).toQuery(), {'department_id': dOps});
      expect(AttendanceFilters(branchId: bHq).toQuery(), {'branch_id': bHq});
      expect(AttendanceFilters(shiftId: sNight).toQuery(), {'shift_id': sNight});
      expect(AttendanceFilters(employeeStatus: 'ACTIVE').toQuery(), {'employee_status': 'ACTIVE'});
    });

    test('filters combine', () {
      final f = AttendanceFilters(departmentId: dOps, branchId: bHq, shiftId: sDay, employeeStatus: 'PROBATION');
      expect(f.count, 4);
      expect(f.toQuery(), {'department_id': dOps, 'branch_id': bHq, 'shift_id': sDay, 'employee_status': 'PROBATION'});
    });

    test('clearing one keeps the others, and reset clears all', () {
      final f = AttendanceFilters(departmentId: dOps, shiftId: sDay, employeeStatus: 'ACTIVE');
      final cleared = f.copyWith(shiftId: null);
      expect(cleared.toQuery(), {'department_id': dOps, 'employee_status': 'ACTIVE'});
      expect(f.copyWith(employeeStatus: 'PROBATION').toQuery()['department_id'], dOps, reason: 'setting one leaves the rest');
      expect(AttendanceFilters.none.toQuery(), isEmpty);
    });

    test('unassigned is sent as the literal the API takes, for department and branch', () {
      final f = AttendanceFilters(departmentId: 'unassigned', branchId: 'unassigned');
      expect(f.toQuery(), {'department_id': 'unassigned', 'branch_id': 'unassigned'});
    });

    test('a department or branch that is neither an id nor unassigned is dropped, not sent', () {
      expect(AttendanceFilters(departmentId: 'ops', branchId: "1; drop").toQuery(), isEmpty);
      expect(AttendanceFilters(shiftId: '  ', employeeStatus: '').toQuery(), isEmpty);
    });
  });

  group('export requests carry the date range and every active filter', () {
    final all = AttendanceFilters(departmentId: dOps, branchId: 'unassigned', shiftId: sNight, employeeStatus: 'ACTIVE');

    test('muster', () {
      final uri = Uri.parse(musterExportPath('2026-10-01', '2026-10-14', 'xlsx', filters: all));
      expect(uri.path, '/attendance/export/muster');
      expect(uri.queryParameters, {'date_from': '2026-10-01', 'date_to': '2026-10-14', 'format': 'xlsx', 'department_id': dOps, 'branch_id': 'unassigned', 'shift_id': sNight, 'employee_status': 'ACTIVE'});
    });

    test('every server report', () {
      for (final report in serverReports.values) {
        final uri = Uri.parse(reportExportPath(report, '2026-10-01', '2026-10-14', 'csv', filters: all));
        expect(uri.path, '/attendance/reports/$report/export');
        expect(uri.queryParameters, {'date_from': '2026-10-01', 'date_to': '2026-10-14', 'format': 'csv', 'department_id': dOps, 'branch_id': 'unassigned', 'shift_id': sNight, 'employee_status': 'ACTIVE'});
      }
    });

    test('no filters, or empty filters, give exactly the old request', () {
      expect(musterExportPath('2026-10-01', '2026-10-14', 'csv'), '/attendance/export/muster?date_from=2026-10-01&date_to=2026-10-14&format=csv');
      expect(musterExportPath('2026-10-01', '2026-10-14', 'csv', filters: AttendanceFilters.none), '/attendance/export/muster?date_from=2026-10-01&date_to=2026-10-14&format=csv');
      expect(reportExportPath('daily', '2026-10-01', '2026-10-14', 'pdf', filters: AttendanceFilters.none), '/attendance/reports/daily/export?date_from=2026-10-01&date_to=2026-10-14&format=pdf');
    });
  });

  group('person lists (web applyPopulationFilters)', () {
    final days = [_day('a', 'e1', shift: sDay), _day('b', 'e2', shift: sNight), _day('c', 'e3', shift: sNight)];
    final status = <String, String?>{'e1': 'ACTIVE', 'e2': 'ACTIVE', 'e3': 'PROBATION'};
    final groups = <String, GroupIds>{
      'e1': (departmentId: dOps, branchId: bHq),
      'e2': (departmentId: dSales, branchId: bHq),
      'e3': (departmentId: null, branchId: null),
    };
    List<String> ids(AttendanceFilters f, {Map<String, GroupIds>? g}) => [for (final d in applyPopulationFilters(days, f, statusById: status, groups: g ?? groups)) d.id];

    test('no filters keep everyone', () => expect(ids(AttendanceFilters.none), ['a', 'b', 'c']));
    test('shift matches the day\'s own shift', () => expect(ids(AttendanceFilters(shiftId: sNight)), ['b', 'c']));
    test('employment status matches the employee', () => expect(ids(AttendanceFilters(employeeStatus: 'PROBATION')), ['c']));
    test('department matches the current assignment', () => expect(ids(AttendanceFilters(departmentId: dSales)), ['b']));
    test('unassigned matches people with no department or branch', () {
      expect(ids(AttendanceFilters(departmentId: 'unassigned')), ['c']);
      expect(ids(AttendanceFilters(branchId: 'unassigned')), ['c']);
    });
    test('filters combine with AND', () {
      expect(ids(AttendanceFilters(shiftId: sNight, employeeStatus: 'ACTIVE')), ['b']);
      expect(ids(AttendanceFilters(shiftId: sDay, departmentId: dSales)), isEmpty);
    });
    test('without the directory, department and branch leave the list alone rather than guess', () {
      expect(ids(AttendanceFilters(departmentId: dOps), g: const {}).length, 0, reason: 'a loaded but empty directory means unassigned for all');
      expect([for (final d in applyPopulationFilters(days, AttendanceFilters(departmentId: dOps), statusById: status)) d.id], ['a', 'b', 'c']);
    });
    test('an employee missing from the status list is out when a status is chosen', () {
      expect([for (final d in applyPopulationFilters(days, AttendanceFilters(employeeStatus: 'ACTIVE'), statusById: const {'e1': 'ACTIVE'})) d.id], ['a']);
    });
  });

  group('choices', () {
    test('departments: directory plus breakdown, A–Z, Unassigned last; nothing when only Unassigned', () {
      final options = groupFilterOptions(
        directory: [(id: dSales, name: 'Sales'), (id: null, name: null)],
        breakdown: [(id: dOps, name: 'Ops')],
      );
      expect(options.map((o) => o.name), ['Ops', 'Sales', 'Unassigned']);
      expect(options.last.key, 'unassigned');
      expect(groupFilterOptions(directory: [(id: null, name: null)], breakdown: const []), isEmpty);
    });
    test('statuses come from the employees loaded, never a fixed list', () {
      expect(employeeStatusOptions(['PROBATION', 'ACTIVE', null, 'ACTIVE']), ['ACTIVE', 'PROBATION']);
      expect(employeeStatusLabel('ON_NOTICE'), 'On notice');
    });
  });

  group('insights screen', () {
    late _Repo repo;
    late FakeApiClient api;

    Future<void> pump(WidgetTester tester, {_Repo? withRepo}) async {
      tester.view.physicalSize = const Size(800, 6000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      repo = withRepo ?? _Repo();
      api = FakeApiClient(lists: {
        '/employees': [
          {'id': 'e1', 'first_name': 'Asha', 'last_name': 'K', 'employee_code': 'E1', 'status': 'ACTIVE'},
          {'id': 'e2', 'first_name': 'Ravi', 'last_name': 'S', 'employee_code': 'E2', 'status': 'PROBATION'},
        ],
        '/shifts': [
          {'id': sDay, 'name': 'Day'},
          {'id': sNight, 'name': 'Night'},
        ],
        '/regularizations': const [],
        '/attendance-periods': const [],
        '/overtime': const [],
      });
      await tester.pumpWidget(ProviderScope(
        overrides: [
          attendanceRepositoryProvider.overrideWithValue(repo),
          employeeRepositoryProvider.overrideWithValue(_Employees()),
          apiClientProvider.overrideWithValue(api),
          fileSharerProvider.overrideWithValue((name, bytes, mime) async {}),
          fakeAuth(const [employeeViewAll, orgShiftManage]),
        ],
        child: const MaterialApp(home: AttendanceInsightsScreen()),
      ));
      await tester.pumpAndSettle();
    }

    Future<void> openSheet(WidgetTester tester) async {
      await tester.tap(find.byKey(const ValueKey('filter_button')));
      await tester.pumpAndSettle();
    }

    Future<void> choose(WidgetTester tester, String field, String option) async {
      await tester.tap(find.byKey(ValueKey('filter_$field')));
      await tester.pumpAndSettle();
      await tester.tap(find.text(option).last);
      await tester.pumpAndSettle();
    }

    Future<void> apply(WidgetTester tester) async {
      await tester.tap(find.byKey(const ValueKey('filter_apply')));
      await tester.pumpAndSettle();
    }

    testWidgets('the first load sends no filters', (tester) async {
      await pump(tester);
      expect(repo.summaryFilters.single.isActive, isFalse);
      expect(repo.patternFilters.single.isActive, isFalse);
      expect(find.byKey(const ValueKey('filter_clear_all')), findsNothing);
    });

    testWidgets('applying sends every filter to the summary and the pattern alerts, and shows chips', (tester) async {
      await pump(tester);
      await openSheet(tester);
      await choose(tester, 'shift', 'Night');
      await choose(tester, 'department', 'Unassigned');
      await choose(tester, 'status', 'Probation');
      await apply(tester);

      final expected = AttendanceFilters(shiftId: sNight, departmentId: 'unassigned', employeeStatus: 'PROBATION');
      expect(repo.summaryFilters.last, expected);
      expect(repo.patternFilters.last, expected);
      expect(repo.summaryFilters.last.toQuery(), {'shift_id': sNight, 'department_id': 'unassigned', 'employee_status': 'PROBATION'});
      expect(find.text('Shift: Night'), findsOneWidget);
      expect(find.text('Department: Unassigned'), findsOneWidget);
      expect(find.text('Employment: Probation'), findsOneWidget);
    });

    testWidgets('removing one chip keeps the others; Clear all removes every filter', (tester) async {
      await pump(tester);
      await openSheet(tester);
      await choose(tester, 'shift', 'Night');
      await choose(tester, 'status', 'Active');
      await apply(tester);

      await tester.tap(find.descendant(of: find.widgetWithText(InputChip, 'Shift: Night'), matching: find.byType(Icon)));
      await tester.pumpAndSettle();
      expect(repo.summaryFilters.last, AttendanceFilters(employeeStatus: 'ACTIVE'));
      expect(find.text('Shift: Night'), findsNothing);
      expect(find.text('Employment: Active'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('filter_clear_all')));
      await tester.pumpAndSettle();
      expect(repo.summaryFilters.last.isActive, isFalse);
      expect(repo.patternFilters.last.isActive, isFalse);
      expect(find.byKey(const ValueKey('filter_clear_all')), findsNothing);
    });

    testWidgets('Reset in the sheet clears every choice before Apply', (tester) async {
      await pump(tester);
      await openSheet(tester);
      await choose(tester, 'shift', 'Day');
      await apply(tester);
      await openSheet(tester);
      await tester.tap(find.byKey(const ValueKey('filter_reset')));
      await tester.pumpAndSettle();
      await apply(tester);
      expect(repo.summaryFilters.last.isActive, isFalse);
    });

    testWidgets('a failed apply keeps the previous filters and figures and says so', (tester) async {
      await pump(tester);
      await openSheet(tester);
      await choose(tester, 'shift', 'Night');
      await apply(tester);
      expect(find.text('Shift: Night'), findsOneWidget);

      repo.failNext = true;
      await openSheet(tester);
      await choose(tester, 'shift', 'Day');
      await apply(tester);
      expect(find.byKey(const ValueKey('filter_error')), findsOneWidget, reason: 'the sheet stays open with the reason');
      expect(find.textContaining("Couldn't apply the filters"), findsOneWidget);
      await tester.tap(find.text('Cancel'));
      await tester.pumpAndSettle();
      expect(find.text('Shift: Night'), findsOneWidget, reason: 'the old filter is still the one shown');
      expect(find.text('Shift: Day'), findsNothing);
      expect(repo.summaryFilters.last, AttendanceFilters(shiftId: sNight).copyWith(), reason: 'the failed one was asked for but never taken');
    });

    testWidgets('the date range is still sent with the filters when it changes', (tester) async {
      await pump(tester);
      await openSheet(tester);
      await choose(tester, 'shift', 'Night');
      await apply(tester);
      await tester.tap(find.widgetWithText(ChoiceChip, 'This week'));
      await tester.pumpAndSettle();
      expect(repo.summaryFilters.last, AttendanceFilters(shiftId: sNight), reason: 'the reload keeps the filters');
    });

    testWidgets('an export carries the active filters and says so in the dialog', (tester) async {
      await pump(tester);
      await openSheet(tester);
      await choose(tester, 'shift', 'Night');
      await choose(tester, 'department', 'Unassigned');
      await apply(tester);
      await tester.tap(find.widgetWithText(Tab, 'Reports'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Export period'));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('export_filters_note')), findsOneWidget);
      await tester.tap(find.text('Export'));
      await tester.pumpAndSettle();
      final uri = Uri.parse(repo.requested.single);
      expect(uri.path, '/attendance/reports/daily/export');
      expect(uri.queryParameters['shift_id'], sNight);
      expect(uri.queryParameters['department_id'], 'unassigned');
      expect(uri.queryParameters.containsKey('date_from'), isTrue);
      expect(uri.queryParameters.containsKey('date_to'), isTrue);
      expect(uri.queryParameters.containsKey('branch_id'), isFalse);
    });

    testWidgets('an export with no filters is the request it always was', (tester) async {
      await pump(tester);
      await tester.tap(find.widgetWithText(Tab, 'Reports'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Export period'));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('export_filters_note')), findsNothing);
      await tester.tap(find.text('Export'));
      await tester.pumpAndSettle();
      expect(Uri.parse(repo.requested.single).queryParameters.keys.toSet(), {'date_from', 'date_to', 'format'});
    });

    testWidgets('an empty population says nothing matches', (tester) async {
      await pump(tester, withRepo: _Repo(emptyWhenFiltered: true));
      await openSheet(tester);
      await choose(tester, 'shift', 'Night');
      await apply(tester);
      expect(find.byKey(const ValueKey('filters_no_match')), findsOneWidget);
    });

    testWidgets('a caller who cannot list shifts or employees is not offered those filters', (tester) async {
      tester.view.physicalSize = const Size(800, 6000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final r = _Repo();
      await tester.pumpWidget(ProviderScope(
        overrides: [
          attendanceRepositoryProvider.overrideWithValue(r),
          employeeRepositoryProvider.overrideWithValue(_Employees()),
          apiClientProvider.overrideWithValue(FakeApiClient(lists: const {}, failing: {'/employees': ApiError(status: 403, code: 'FORBIDDEN', message: 'no')})),
          fakeAuth(const []),
        ],
        child: const MaterialApp(home: AttendanceInsightsScreen()),
      ));
      await tester.pumpAndSettle();
      await openSheet(tester);
      expect(find.byKey(const ValueKey('filter_shift')), findsNothing);
      expect(find.byKey(const ValueKey('filter_status')), findsNothing);
    });
  });
}

class _Employees implements EmployeeRepository {
  @override
  Future<Map<String, DirectoryRow>> directoryRows(List<String> ids) async => {
        'e1': const DirectoryRow(employeeId: 'e1', department: 'Ops', departmentId: dOps, branch: 'HQ', branchId: bHq),
        'e2': const DirectoryRow(employeeId: 'e2'),
      };

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _Repo implements AttendanceRepository {
  _Repo({this.emptyWhenFiltered = false});
  final bool emptyWhenFiltered;
  final summaryFilters = <AttendanceFilters>[];
  final patternFilters = <AttendanceFilters>[];
  final requested = <String>[];
  bool failNext = false;

  @override
  Future<DownloadedFile> downloadExport(String path) async {
    requested.add(path);
    return DownloadedFile(bytes: [1], filename: null);
  }

  @override
  Future<DaysCoverage> listAttendanceDaysCovered({String? employeeId, required String dateFrom, required String dateTo, String? attendanceStatus}) async =>
      DaysCoverage(days: [_day('a', 'e1', shift: sDay), _day('b', 'e2', shift: sNight)], total: 2, truncated: false);

  @override
  Future<AttendanceTotals> attendanceSummary({required String dateFrom, required String dateTo, AttendanceFilters? filters}) async {
    if (failNext) {
      failNext = false;
      throw ApiError(status: 500, code: 'SERVER', message: 'boom');
    }
    summaryFilters.add(filters ?? AttendanceFilters.none);
    final json = totalsJson(dateTo, dateFrom);
    json['by_department'] = [
      {'id': dOps, 'name': 'Ops', 'headcount': 1, 'expected': 1, 'present': 1, 'absent': 0, 'leave': 0, 'late': 0, 'rate': 100.0},
      {'id': dSales, 'name': 'Sales', 'headcount': 1, 'expected': 1, 'present': 1, 'absent': 0, 'leave': 0, 'late': 0, 'rate': 100.0},
    ];
    if (emptyWhenFiltered && (filters?.isActive ?? false)) {
      (json['focus'] as Map<String, dynamic>)['total_employees'] = 0;
    }
    return AttendanceTotals.fromJson(json);
  }

  @override
  Future<PatternAlerts> patternAlerts({String? asOf, AttendanceFilters? filters}) async {
    patternFilters.add(filters ?? AttendanceFilters.none);
    return PatternAlerts.fromJson({
      'as_of': asOf ?? '2026-10-14',
      'thresholds': {'window_days': 30, 'weekday_window_days': 56, 'late_days': 5, 'absent_days': 4, 'incomplete_days': 3, 'weekday_absences': 3},
      'alerts': [],
    });
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}
