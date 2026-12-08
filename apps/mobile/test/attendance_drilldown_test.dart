import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/features/attendance/data/attendance_repository.dart';
import 'package:hrms_mobile/features/attendance/domain/attendance_drilldown.dart';
import 'package:hrms_mobile/features/attendance/domain/attendance_filters.dart';
import 'package:hrms_mobile/features/attendance/domain/attendance_insights.dart' show addDaysIso;
import 'package:hrms_mobile/features/attendance/domain/attendance_totals.dart';
import 'package:hrms_mobile/features/attendance/domain/pattern_alerts.dart';
import 'package:hrms_mobile/features/attendance/presentation/attendance_drill_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/attendance_insights_screen.dart';

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';
import 'support/totals_fixture.dart';

const sDay = '44444444-4444-4444-8444-444444444444';
const sNight = '55555555-5555-4555-8555-555555555555';

AttendanceDay late(String id, int? minutes, {String? shift, String emp = 'e1', String date = '2026-11-10', bool isLate = true, String? out = '2026-11-10T12:00:00Z', String? inn = '2026-11-10T04:00:00Z'}) => AttendanceDay(
      id: id,
      employeeId: emp,
      attendanceDate: date,
      attendanceStatus: 'PRESENT',
      actualFirstIn: inn,
      actualLastOut: out,
      lateMinutes: minutes,
      isLocked: false,
      raw: {'id': id, 'is_late': isLate, 'late_minutes': minutes, 'shift_id': shift},
    );

AttendanceDay absent(String id, String date, {String emp = 'e1', String status = 'ABSENT'}) => AttendanceDay(id: id, employeeId: emp, attendanceDate: date, attendanceStatus: status, isLocked: false, raw: {'id': id});

String bandOf(AttendanceDay d) => [for (final b in lateBands) if (inLateBand(d, b.key)) b.key].join(',');

void main() {
  group('late bands match the web and the API', () {
    test('the bands are the API\'s, in order', () {
      expect([for (final b in lateBands) (b.key, b.label, b.min, b.max)], [
        ('1_15', '1–15 min', 1, 15),
        ('16_30', '16–30 min', 16, 30),
        ('31_60', '31–60 min', 31, 60),
        ('60_plus', 'Over an hour', 61, null),
      ]);
    });

    test('boundaries fall in exactly one band', () {
      final cases = {1: '1_15', 15: '1_15', 16: '16_30', 30: '16_30', 31: '31_60', 60: '31_60', 61: '60_plus', 600: '60_plus'};
      cases.forEach((minutes, band) => expect(bandOf(late('d', minutes)), band, reason: '$minutes min'));
    });

    test('a late day with no minutes counts as one minute, in the first band', () {
      expect(bandOf(late('d', null)), '1_15');
      expect(bandOf(late('d', 0)), '1_15');
    });

    test('a day that is not late, or is still open, is in no band', () {
      expect(bandOf(late('d', 20, isLate: false)), '');
      expect(bandOf(late('d', 20, out: null)), '', reason: 'no check-out: an open day is not judged yet');
      expect(bandOf(late('d', 20, inn: null)), '');
      expect(inLateBand(late('d', 20), 'nope'), isFalse);
    });

    test('lateBandRows lists one band only', () {
      final days = [late('a', 5), late('b', 20), late('c', 20), late('d', 90), late('e', 10, isLate: false)];
      expect(lateBandRows(days, '16_30').map((d) => d.id), ['b', 'c']);
      expect(lateBandRows(days, '31_60'), isEmpty);
    });

    test('the shared parity fixture: every complete late day is in exactly one band', () {
      final fx = jsonDecode(File('../api/tests/fixtures/attendance_metrics_parity.json').readAsStringSync()) as Map<String, dynamic>;
      final days = [for (final d in fx['days'] as List) AttendanceDay.fromJson(d as Map<String, dynamic>)];
      final expectedLate = ((fx['expected'] as Map)['late_day_ids'] as List).cast<String>().toSet();
      final inAnyBand = <String>{};
      for (final d in days) {
        final bands = [for (final b in lateBands) if (inLateBand(d, b.key)) b.key];
        expect(bands.length, lessThanOrEqualTo(1), reason: d.id);
        if (bands.isNotEmpty) inAnyBand.add(d.id);
      }
      expect(inAnyBand, expectedLate.intersection({for (final d in days) if (d.actualFirstIn != null && d.actualLastOut != null) d.id}));
    });
  });

  group('weekday drill', () {
    // 2026-11-09 is a Monday.
    test('Monday is 0 and Sunday is 6, from the calendar date', () {
      expect(weekdayOf(absent('a', '2026-11-09')), 0);
      expect(weekdayOf(absent('a', '2026-11-11')), 2);
      expect(weekdayOf(absent('a', '2026-11-15')), 6);
      expect(weekdayOf(absent('a', '2026-12-31')), 3, reason: 'a year end');
    });

    test('lists only absent days on that weekday', () {
      final days = [
        absent('mon1', '2026-11-09'),
        absent('wed1', '2026-11-11'),
        absent('wed2', '2026-11-18', emp: 'e2'),
        absent('wedleave', '2026-11-11', emp: 'e3', status: 'LEAVE'),
        absent('wedpresent', '2026-11-25', emp: 'e4', status: 'PRESENT'),
      ];
      expect(absentWeekdayRows(days, 2).map((d) => d.id), ['wed1', 'wed2']);
      expect(absentWeekdayRows(days, 0).map((d) => d.id), ['mon1']);
      expect(absentWeekdayRows(days, 5), isEmpty);
    });

    test('rows read newest first, then by name', () {
      final rows = [absent('a', '2026-11-11', emp: 'b'), absent('b', '2026-11-18', emp: 'z'), absent('c', '2026-11-11', emp: 'a')];
      expect(sortDrillRows(rows, (id) => id).map((d) => d.id), ['b', 'c', 'a']);
    });
  });

  group('the totals keep the band key and weekday index', () {
    test('parsed from the summary', () {
      final t = AttendanceTotals.fromJson(totalsJson('2026-10-14', '2026-10-07'));
      expect(t.punctuality.bands.map((b) => b.key), ['1_15', '16_30', '31_60', '60_plus']);
      expect(t.weekdayAbsence[2].index, 2);
    });
  });

  group('insights screen', () {
    Future<_Repo> pump(WidgetTester tester, {bool truncated = false, bool withShifts = false}) async {
      tester.view.physicalSize = const Size(800, 6000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final repo = _Repo(truncated: truncated);
      await tester.pumpWidget(ProviderScope(
        overrides: [
          attendanceRepositoryProvider.overrideWithValue(repo),
          apiClientProvider.overrideWithValue(FakeApiClient(lists: {
            '/employees': [
              {'id': 'e1', 'first_name': 'Asha', 'last_name': 'K', 'employee_code': 'E1', 'status': 'ACTIVE'},
              {'id': 'e2', 'first_name': 'Ravi', 'last_name': 'S', 'employee_code': 'E2', 'status': 'ACTIVE'},
            ],
            '/regularizations': const [],
            '/attendance-periods': const [],
            '/overtime': const [],
            '/shifts': [
              {'id': sDay, 'name': 'Day'},
              {'id': sNight, 'name': 'Night'},
            ],
          })),
          fakeAuth(withShifts ? const [orgShiftManage] : const []),
        ],
        child: const MaterialApp(home: AttendanceInsightsScreen()),
      ));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(Tab, 'Trends'));
      await tester.pumpAndSettle();
      return repo;
    }

    testWidgets('tapping a late band opens that band\'s days, with the range and a way back', (tester) async {
      await pump(tester);
      await tester.ensureVisible(find.byKey(const ValueKey('late_band_16_30')));
      await tester.tap(find.byKey(const ValueKey('late_band_16_30')));
      await tester.pumpAndSettle();
      expect(find.text('Late 16–30 min'), findsOneWidget);
      expect(find.byKey(const ValueKey('drill_range')), findsOneWidget);
      expect(find.byKey(const ValueKey('drill_count')), findsOneWidget);
      expect(find.text('2 days loaded'), findsOneWidget, reason: 'the 20 and 30 minute days, not the 5 or 90');
      expect(find.textContaining('20 min late'), findsOneWidget);
      expect(find.textContaining('30 min late'), findsOneWidget);
      expect(find.textContaining('5 min late'), findsNothing);
      expect(find.byKey(const ValueKey('days-truncated')), findsNothing);

      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(find.text('Attendance insights'), findsOneWidget, reason: 'back returns to the chart');
    });

    testWidgets('a band with nobody in it does not open a list', (tester) async {
      await pump(tester);
      await tester.ensureVisible(find.byKey(const ValueKey('late_band_31_60')));
      await tester.tap(find.byKey(const ValueKey('late_band_31_60')), warnIfMissed: false);
      await tester.pumpAndSettle();
      expect(find.text('Late 31–60 min'), findsNothing);
      expect(find.text('Attendance insights'), findsOneWidget);
    });

    testWidgets('tapping a weekday with absences lists that weekday\'s absent days', (tester) async {
      await pump(tester);
      await tester.ensureVisible(find.byKey(const ValueKey('bar_Wed')));
      await tester.tap(find.byKey(const ValueKey('bar_Wed')));
      await tester.pumpAndSettle();
      expect(find.text('Absent on Wednesdays'), findsOneWidget);
      expect(find.text('2 days loaded'), findsOneWidget, reason: 'two absent Wednesdays; the present one and the Monday are left out');
    });

    testWidgets('a weekday with no absences is not a button', (tester) async {
      await pump(tester);
      expect(find.byKey(const ValueKey('bar_Mon')), findsNothing);
      expect(find.byKey(const ValueKey('bar_Wed')), findsOneWidget);
    });

    testWidgets('the partial-data note shows on the list when the day load was cut short', (tester) async {
      await pump(tester, truncated: true);
      await tester.ensureVisible(find.byKey(const ValueKey('late_band_16_30')));
      await tester.tap(find.byKey(const ValueKey('late_band_16_30')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('days-truncated')), findsOneWidget);
    });

    testWidgets('an active filter narrows the list and is named on it', (tester) async {
      await pump(tester, withShifts: true);
      await tester.tap(find.byKey(const ValueKey('filter_button')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('filter_shift')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Night').last);
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('filter_apply')));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const ValueKey('late_band_16_30')));
      await tester.tap(find.byKey(const ValueKey('late_band_16_30')));
      await tester.pumpAndSettle();
      expect(find.text('1 day loaded'), findsOneWidget, reason: 'only the night-shift day of the two in this band');
      expect(find.textContaining('20 min late'), findsOneWidget);
      expect(find.textContaining('30 min late'), findsNothing);
      expect(find.text('Filtered: Shift: Night'), findsOneWidget);
    });

    testWidgets('a long list pages', (tester) async {
      await pump(tester);
      await tester.ensureVisible(find.byKey(const ValueKey('late_band_16_30')));
      await tester.pumpWidget(MaterialApp(
        home: AttendanceDrillScreen(
          title: 'Late',
          rangeLabel: 'range',
          rows: [for (var i = 0; i < 60; i++) late('p$i', 20, date: '2026-11-${(i % 28 + 1).toString().padLeft(2, '0')}')],
          name: (id) => 'Employee $id',
          detail: (d) => 'x',
        ),
      ));
      expect(find.byKey(const ValueKey('drill_count')), findsOneWidget);
      expect(find.text('60 days loaded'), findsOneWidget);
      expect(find.byType(ListTile), findsNWidgets(25));
      await tester.ensureVisible(find.byKey(const ValueKey('drill_more')));
      await tester.tap(find.byKey(const ValueKey('drill_more')));
      await tester.pumpAndSettle();
      expect(find.text('Show more (10 left)'), findsOneWidget);
    });

    testWidgets('an empty list says so', (tester) async {
      await tester.pumpWidget(MaterialApp(home: AttendanceDrillScreen(title: 'Late', rangeLabel: 'r', rows: const [], name: (id) => id, detail: (d) => '')));
      expect(find.byKey(const ValueKey('drill_empty')), findsOneWidget);
      expect(find.text('No days to list'), findsOneWidget);
    });
  });
}

class _Repo implements AttendanceRepository {
  _Repo({this.truncated = false});
  final bool truncated;

  /// Days spread over the window the screen asks for: the late days on its last day, two absent
  /// Wednesdays and an absent Monday, and a present Wednesday.
  @override
  Future<DaysCoverage> listAttendanceDaysCovered({String? employeeId, required String dateFrom, required String dateTo, String? attendanceStatus}) async {
    String lastOn(int weekday, {int back = 0}) {
      var d = DateTime.parse('${dateTo}T00:00:00Z');
      while (d.weekday != weekday) {
        d = d.subtract(const Duration(days: 1));
      }
      return addDaysIso(_iso(d), -7 * back);
    }

    final wed = lastOn(DateTime.wednesday);
    final wedBefore = lastOn(DateTime.wednesday, back: 1);
    final mon = lastOn(DateTime.monday);
    final days = [
      late('late5', 5, emp: 'e1', date: dateTo),
      late('late20', 20, shift: sNight, emp: 'e1', date: addDaysIso(dateTo, -1)),
      late('late30', 30, shift: sDay, emp: 'e2', date: addDaysIso(dateTo, -2)),
      late('late90', 90, emp: 'e2', date: addDaysIso(dateTo, -3)),
      absent('absWed1', wed),
      absent('absWed2', wedBefore, emp: 'e2'),
      absent('absMon', mon, emp: 'e2'),
    ];
    return DaysCoverage(days: days, total: truncated ? days.length + 500 : days.length, truncated: truncated);
  }

  static String _iso(DateTime d) => '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

  @override
  Future<AttendanceTotals> attendanceSummary({required String dateFrom, required String dateTo, AttendanceFilters? filters}) async {
    final json = totalsJson(dateTo, dateFrom);
    final p = json['punctuality'] as Map<String, dynamic>;
    p['late'] = 4;
    p['bands'] = [
      {'key': '1_15', 'label': '1–15 min', 'count': 1},
      {'key': '16_30', 'label': '16–30 min', 'count': 2},
      {'key': '31_60', 'label': '31–60 min', 'count': 0},
      {'key': '60_plus', 'label': 'Over an hour', 'count': 1},
    ];
    return AttendanceTotals.fromJson(json);
  }

  @override
  Future<PatternAlerts> patternAlerts({String? asOf, AttendanceFilters? filters}) async => PatternAlerts.fromJson({
        'as_of': asOf ?? '2026-10-14',
        'thresholds': {'window_days': 30, 'weekday_window_days': 56, 'late_days': 5, 'absent_days': 4, 'incomplete_days': 3, 'weekday_absences': 3},
        'alerts': [],
      });

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}
