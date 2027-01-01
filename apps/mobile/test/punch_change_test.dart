import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_client.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/api/envelope.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/format.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/core/theme/app_theme.dart';
import 'package:hrms_mobile/features/attendance/data/attendance_repository.dart';
import 'package:hrms_mobile/features/attendance/domain/punch_change.dart';
import 'package:hrms_mobile/features/attendance/presentation/attendance_changes_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/attendance_day_detail_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/punch_change_form.dart';
import 'package:timezone/data/latest.dart' as tzdata;

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';

/// Changing a wrong punch, adding a missing one from a day, and the attendance change log.

const _zone = 'Asia/Kolkata';

Punch _punch(String id, String direction, String time, {String? supersedes}) =>
    Punch(id: id, employeeId: 'e-1', punchTime: time, direction: direction, source: 'WEB', supersedesPunchId: supersedes);

// 09:00 IN and 13:00 IN, 18:00 OUT (IST) on 1 October.
final _morning = _punch('p-am', 'IN', '2026-10-01T03:30:00Z');
final _noon = _punch('p-pm', 'IN', '2026-10-01T07:30:00Z');
final _out = _punch('p-out', 'OUT', '2026-10-01T12:30:00Z');
final _punches = [_morning, _noon, _out];

Map<String, dynamic> _dayJson({bool locked = false, List<String> ids = const ['p-out']}) => {
      'id': 'd-1',
      'employee_id': 'e-1',
      'attendance_date': '2026-10-01',
      'attendance_status': 'PRESENT',
      'timezone': _zone,
      'actual_first_in': '2026-10-01T03:30:00Z',
      'actual_last_out': '2026-10-01T12:30:00Z',
      'worked_minutes': 510,
      'is_locked': locked,
      'computation_snapshot': {
        'inputs': {'punch_ids': ids},
      },
    };

class _Repo implements AttendanceRepository {
  _Repo(this.day, this.punches);
  final Map<String, dynamic> day;
  final List<Punch> punches;

  @override
  Future<AttendanceDay> getAttendanceDay(String id) async => AttendanceDay.fromJson(day);

  @override
  Future<List<LeaveDayProjection>> listLeaveProjections({required String employeeId, required String dateFrom, required String dateTo}) async => const [];

  @override
  Future<List<Punch>> listPunches({required String employeeId, required String dateFrom, required String dateTo}) async => punches;

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Future<PunchChangeOutcome> _submit(FakeApiClient api, {Punch? punch, String time = '2026-10-01T18:45', bool canApprove = true}) => submitPunchChange(
      api,
      day: AttendanceDay.fromJson(_dayJson()),
      punch: punch ?? _out,
      dayPunches: _punches,
      zone: _zone,
      canApprove: canApprove,
      payload: {'punch_time': time, 'reason': 'Forgot to punch out'},
    );

FakeApiClient _api({String status = 'SUBMITTED', String? stage = 'HR', Map<String, Object> failing = const {}}) => FakeApiClient(
      objects: {
        '/regularizations': {'id': 'r-1', 'version': 1, 'status': status, 'approval_stage': stage},
        '/regularizations/r-1/approve': {'id': 'r-1', 'version': 2, 'status': 'APPROVED', 'approval_stage': null},
      },
      failing: failing,
    );

/// A change log with two pages; [hold] keeps the second page back until completed.
class _PagedApi extends FakeApiClient {
  Completer<void>? hold;

  @override
  Future<ListEnvelope<T>> getList<T>(String path, {required T Function(dynamic) parseItem, PageQuery? query, Map<String, dynamic>? filters, bool authenticated = true}) async {
    final page = query!.page!;
    listCalls.add((path: path, filters: filters));
    if (page == 2 && hold != null) await hold!.future;
    final row = {'id': 'c-$page', 'kind': 'ADDED', 'employee_id': 'e-1', 'employee_name': 'Person $page', 'direction': 'IN', 'punch_time': '2026-10-01T03:30:00Z', 'source': 'ADMIN', 'changed_at': '2026-10-02T05:00:00Z'};
    return ListEnvelope(data: [parseItem(row)], pagination: PaginationMeta(page: page, perPage: 25, total: 26, totalPages: 2), meta: ResponseMeta(requestId: 'r'));
  }
}

/// A change is added after page 1 was read, so page 2 starts with page 1's last entry.
class _ShiftedApi extends FakeApiClient {
  int reads = 0;

  @override
  Future<ListEnvelope<T>> getList<T>(String path, {required T Function(dynamic) parseItem, PageQuery? query, Map<String, dynamic>? filters, bool authenticated = true}) async {
    reads++;
    final names = switch (reads) { 1 => ['A'], 2 => ['A', 'B'], _ => ['New', 'A'] };
    Map<String, dynamic> row(String n) => {'id': 'c-$n', 'kind': 'ADDED', 'employee_id': 'e-1', 'employee_name': 'Person $n', 'direction': 'IN', 'punch_time': '2026-10-01T03:30:00Z', 'source': 'ADMIN', 'changed_at': '2026-10-02T05:00:00Z'};
    return ListEnvelope(data: [for (final n in names) parseItem(row(n))], pagination: PaginationMeta(page: query!.page!, perPage: 25, total: reads == 1 ? 2 : 3, totalPages: 2), meta: ResponseMeta(requestId: 'r'));
  }
}

void main() {
  setUpAll(tzdata.initializeTimeZones);

  group('which punch a change replaces', () {
    test('a time nearest the chosen punch is accepted', () {
      expect(wouldReplace(_noon, '2026-10-01T07:00:00Z', _punches), isTrue);
    });
    test('a time nearer another punch of the same direction is refused', () {
      expect(wouldReplace(_noon, '2026-10-01T04:00:00Z', _punches), isFalse);
    });
    test('a punch already replaced no longer counts', () {
      final fixed = _punch('p-new', 'IN', '2026-10-01T08:00:00Z', supersedes: 'p-am');
      expect(wouldReplace(fixed, '2026-10-01T03:30:00Z', [_morning, fixed]), isTrue);
    });
  });

  group('sending a change', () {
    test('raises the correction with only the changed punch, then approves the HR stage', () async {
      final api = _api();
      expect(await _submit(api), PunchChangeOutcome.changed);
      expect(api.calls.map((c) => c.path), ['/regularizations', '/regularizations/r-1/approve']);
      expect(api.calls.first.body, {
        'employee_id': 'e-1',
        'attendance_date': '2026-10-01',
        'request_type': 'WRONG_PUNCH',
        'reason': 'Forgot to punch out',
        'requested_punches': [
          {'direction': 'OUT', 'requested_time': '2026-10-01T13:15:00.000Z'},
        ],
      });
      expect(api.calls.last.ifMatch, '1');
    });
    test('an overnight punch-out keeps its own date', () async {
      final api = _api();
      await _submit(api, time: '2026-10-02T02:00');
      expect((api.calls.first.body as Map)['requested_punches'], [
        {'direction': 'OUT', 'requested_time': '2026-10-01T20:30:00.000Z'},
      ]);
    });
    test('an automatic approval needs no second call', () async {
      final api = _api(status: 'APPROVED', stage: null);
      expect(await _submit(api), PunchChangeOutcome.changed);
      expect(api.calls, hasLength(1));
    });
    test('a manager stage is left to the manager', () async {
      final api = _api(stage: 'MANAGER');
      expect(await _submit(api), PunchChangeOutcome.sentForApproval);
      expect(api.calls, hasLength(1));
    });
    test('without the approve permission it waits', () async {
      final api = _api();
      expect(await _submit(api, canApprove: false), PunchChangeOutcome.sentForApproval);
      expect(api.calls, hasLength(1));
    });
    test('a refused approval reports the request as waiting', () async {
      final api = _api(failing: {'/regularizations/r-1/approve': ApiError(status: 403, code: 'X', message: 'no')});
      expect(await _submit(api), PunchChangeOutcome.approvalFailed);
    });
    test('nothing is sent for an unchanged or ambiguous time', () async {
      final api = _api();
      await expectLater(_submit(api, time: '2026-10-01T18:00'), throwsA(isA<ApiError>()));
      await expectLater(_submit(api, punch: _noon, time: '2026-10-01T09:10'), throwsA(isA<ApiError>()));
      expect(api.calls, isEmpty);
    });
  });

  group('on an attendance day', () {
    Future<void> pump(WidgetTester tester, {List<String> permissions = const [attendanceView, attendancePunchOnBehalf, attendanceRegularizationRequestOnBehalf], String employeeId = 'hr-1', bool locked = false, List<Map<String, dynamic>> requests = const []}) async {
      tester.view.physicalSize = const Size(400, 2400);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(ProviderScope(
        overrides: [
          attendanceRepositoryProvider.overrideWithValue(_Repo(_dayJson(locked: locked, ids: const ['p-am', 'p-out']), [_morning, _out])),
          apiClientProvider.overrideWithValue(FakeApiClient(lists: {'/regularizations': requests})),
          fakeAuth(permissions, employeeId: employeeId),
        ],
        child: MaterialApp(theme: AppTheme.employee, home: const AttendanceDayDetailScreen(dayId: 'd-1')),
      ));
      await tester.pumpAndSettle();
    }

    final add = find.byKey(const Key('day-add-punch'));
    final change = find.byKey(const Key('change-punch-p-out'));

    testWidgets('HR can add a punch and change a recorded one', (tester) async {
      await pump(tester);
      expect(add, findsOneWidget);
      expect(change, findsOneWidget);
      await tester.tap(change);
      await tester.pumpAndSettle();
      expect(find.text('Change punch-out'), findsOneWidget);
    });
    testWidgets('changing a time from the screen sends it, says so and reloads', (tester) async {
      tester.view.physicalSize = const Size(400, 2400);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final api = _api();
      await tester.pumpWidget(ProviderScope(
        overrides: [
          attendanceRepositoryProvider.overrideWithValue(_Repo(_dayJson(ids: const ['p-am', 'p-out']), [_morning, _out])),
          apiClientProvider.overrideWithValue(api),
          fakeAuth(const [attendanceView, attendanceRegularizationRequestOnBehalf, attendanceRegularizationApprove], employeeId: 'hr-1'),
        ],
        child: MaterialApp(theme: AppTheme.employee, home: const AttendanceDayDetailScreen(dayId: 'd-1')),
      ));
      await tester.pumpAndSettle();
      final reads = api.listCalls.length;
      await tester.tap(change);
      await tester.pumpAndSettle();
      await tester.tap(find.textContaining('18:00'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      await tester.tap(find.byIcon(Icons.keyboard_outlined));
      await tester.pumpAndSettle();
      await tester.enterText(find.descendant(of: find.byType(TimePickerDialog), matching: find.byType(TextField)).last, '45');
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).at(1), 'Stayed late');
      await tester.tap(find.widgetWithText(FilledButton, 'Change punch'));
      await tester.pumpAndSettle();
      expect(api.calls.map((c) => c.path), ['/regularizations', '/regularizations/r-1/approve']);
      expect((api.calls.first.body as Map)['reason'], 'Stayed late');
      expect(find.text('Punch changed.'), findsOneWidget);
      expect(api.listCalls.length, greaterThan(reads));
    });
    testWidgets('a missing punch-out starts on OUT at the shift end of that day', (tester) async {
      tester.view.physicalSize = const Size(400, 2400);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final day = _dayJson(ids: const ['p-am'])
        ..remove('actual_last_out')
        ..['scheduled_end'] = '2026-10-01T12:30:00Z';
      await tester.pumpWidget(ProviderScope(
        overrides: [
          attendanceRepositoryProvider.overrideWithValue(_Repo(day, [_morning])),
          apiClientProvider.overrideWithValue(FakeApiClient()),
          fakeAuth(const [attendanceView, attendancePunchOnBehalf], employeeId: 'hr-1'),
        ],
        child: MaterialApp(theme: AppTheme.employee, home: const AttendanceDayDetailScreen(dayId: 'd-1')),
      ));
      await tester.pumpAndSettle();
      await tester.tap(add);
      await tester.pumpAndSettle();
      expect(find.text('Record punch'), findsOneWidget);
      // The app adds the year to dates outside the current one, so the expected text follows it too.
      expect(find.textContaining('${formatDayDate('2026-10-01')} · 18:00'), findsOneWidget);
      expect(find.text('Out'), findsOneWidget);
    });
    testWidgets('not on your own day', (tester) async {
      await pump(tester, employeeId: 'e-1');
      expect(add, findsNothing);
      expect(change, findsNothing);
    });
    testWidgets('not on a locked day', (tester) async {
      await pump(tester, locked: true);
      expect(add, findsNothing);
      expect(change, findsNothing);
    });
    testWidgets('no change while a correction is open', (tester) async {
      await pump(tester, requests: [
        {'id': 'r-9', 'employee_id': 'e-1', 'attendance_date': '2026-10-01', 'request_type': 'WRONG_PUNCH', 'status': 'SUBMITTED'},
      ]);
      expect(change, findsNothing);
    });
    testWidgets('an employee viewer gets neither', (tester) async {
      await pump(tester, permissions: const [attendanceView]);
      expect(add, findsNothing);
      expect(change, findsNothing);
    });
  });

  group('change log', () {
    Future<FakeApiClient> pump(WidgetTester tester, List<Map<String, dynamic>> rows) async {
      tester.view.physicalSize = const Size(400, 1600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final api = FakeApiClient(lists: {'/attendance/punch-changes': rows});
      await tester.pumpWidget(ProviderScope(
        overrides: [apiClientProvider.overrideWithValue(api), fakeAuth(const [attendanceView, attendanceViewAll])],
        child: MaterialApp(theme: AppTheme.employee, home: AttendanceChangesScreen(now: DateTime.utc(2026, 10, 15, 6))),
      ));
      await tester.pumpAndSettle();
      return api;
    }

    testWidgets('shows who changed what and why, for this month', (tester) async {
      final api = await pump(tester, [
        {
          'id': 'c-1',
          'kind': 'REPLACED',
          'employee_id': 'e-1',
          'employee_name': 'Asha Rao',
          'direction': 'OUT',
          'punch_time': '2026-10-01T13:15:00Z',
          'replaced_punch_time': '2026-10-01T12:30:00Z',
          'source': 'REGULARIZATION',
          'reason': 'Stayed late',
          'requested_by_name': 'Meera',
          'changed_by_name': 'Ravi',
          'changed_at': '2026-10-02T05:00:00Z',
        },
      ]);
      expect(api.listCalls.single.filters, {'date_from': '2026-10-01', 'date_to': '2026-10-15'});
      expect(find.text('Punch corrected'), findsOneWidget);
      expect(find.text('Asha Rao'), findsOneWidget);
      expect(find.textContaining('Ravi corrected a punch-out from'), findsOneWidget);
      expect(find.text('Requested by Meera, approved by Ravi'), findsOneWidget);
      expect(find.text('Reason: Stayed late'), findsOneWidget);
    });
    testWidgets('load more appends, and a late page from an old range is dropped', (tester) async {
      tester.view.physicalSize = const Size(400, 1600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final api = _PagedApi();
      await tester.pumpWidget(ProviderScope(
        overrides: [apiClientProvider.overrideWithValue(api), fakeAuth(const [attendanceView])],
        child: MaterialApp(theme: AppTheme.employee, home: AttendanceChangesScreen(now: DateTime.utc(2026, 10, 15, 6))),
      ));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Load more'));
      await tester.pumpAndSettle();
      expect(find.text('Person 1'), findsOneWidget);
      expect(find.text('Person 2'), findsOneWidget);

      await tester.tap(find.text('Last month'));
      await tester.pumpAndSettle();
      final hold = api.hold = Completer<void>();
      await tester.tap(find.text('Load more'));
      await tester.pump();
      await tester.tap(find.text('This month'));
      await tester.pumpAndSettle();
      hold.complete();
      await tester.pumpAndSettle();
      expect(find.text('Person 2'), findsNothing);
    });
    testWidgets('an entry pushed onto the next page is not repeated, and the new one can be loaded', (tester) async {
      tester.view.physicalSize = const Size(400, 1600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final api = _ShiftedApi();
      await tester.pumpWidget(ProviderScope(
        overrides: [apiClientProvider.overrideWithValue(api), fakeAuth(const [attendanceView])],
        child: MaterialApp(theme: AppTheme.employee, home: AttendanceChangesScreen(now: DateTime.utc(2026, 10, 15, 6))),
      ));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Load more'));
      await tester.pumpAndSettle();
      expect(find.text('Person A'), findsOneWidget);
      expect(find.text('Person B'), findsOneWidget);
      expect(find.text('Load more'), findsNothing);

      await tester.tap(find.text('Show newer changes'));
      await tester.pumpAndSettle();
      expect(find.text('Person New'), findsOneWidget);
    });
    testWidgets('a new range asks again', (tester) async {
      final api = await pump(tester, const []);
      expect(find.text('No manual changes'), findsOneWidget);
      await tester.tap(find.text('Last month'));
      await tester.pumpAndSettle();
      expect(api.listCalls.last.filters, {'date_from': '2026-09-01', 'date_to': '2026-09-30'});
    });
  });
}
