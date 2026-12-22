import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_client.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/api/envelope.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/features/attendance/domain/roster_views.dart';
import 'package:hrms_mobile/features/attendance/presentation/roster/my_roster_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/roster/person_month_view.dart';
import 'package:hrms_mobile/features/attendance/presentation/roster/roster_home_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/roster/roster_swap_requests_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/roster/roster_tokens.dart';
import 'package:hrms_mobile/features/profile/data/employee_repository.dart';

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';

List<Map<String, dynamic>> _shifts() => [
      {'id': 'sh-m', 'name': 'Morning', 'start_time': '06:00:00', 'end_time': '14:00:00', 'min_staff': 2, 'is_night_shift': false},
      {'id': 'sh-e', 'name': 'Evening', 'start_time': '14:00:00', 'end_time': '22:00:00', 'min_staff': 1, 'is_night_shift': false},
      {'id': 'sh-n', 'name': 'Night', 'start_time': '22:00:00', 'end_time': '06:00:00', 'min_staff': 1, 'is_night_shift': true},
    ];

List<Map<String, dynamic>> _employees() => [
      {'id': 'e1', 'employee_code': 'EMP-01', 'first_name': 'Priya', 'last_name': 'Nair', 'status': 'ACTIVE', 'is_active': true, 'version': 1},
      {'id': 'e2', 'employee_code': 'EMP-02', 'first_name': 'Rohan', 'last_name': 'Verma', 'status': 'ACTIVE', 'is_active': true, 'version': 1},
    ];

Map<String, dynamic> _entry({
  required String id,
  required String empId,
  required String date,
  String? shiftId = 'sh-m',
  bool weekOff = false,
  String status = 'DRAFT',
}) =>
    {
      'id': id,
      'employee_id': empId,
      'roster_date': date,
      'shift_id': shiftId,
      'is_week_off_override': weekOff,
      'is_holiday_working_override': false,
      'status': status,
      'version': 1,
    };

Map<String, dynamic> _swap({required String id, String status = 'PENDING'}) => {
      'id': id,
      'reference': 'SW-1',
      'swap_date': '2026-12-21',
      'status': status,
      'reason': 'Personal errand',
      'counterpart_consented': true,
      'coverage_ok': true,
      'requester': {'employee_id': 'e1', 'name': 'Priya Nair', 'code': 'EMP-01', 'department': 'Ops', 'shift_id': 'sh-m', 'shift_name': 'Morning', 'shift_start': '06:00:00', 'shift_end': '14:00:00'},
      'counterpart': {'employee_id': 'e2', 'name': 'Rohan Verma', 'code': 'EMP-02', 'department': 'Ops', 'shift_id': 'sh-e', 'shift_name': 'Evening', 'shift_start': '14:00:00', 'shift_end': '22:00:00'},
      'created_at': '2026-12-20T08:00:00Z',
    };

class _RosterFakeApi extends FakeApiClient {
  _RosterFakeApi({
    required this.entries,
    this.swaps = const [],
    this.failRosters = false,
  }) : super(
          lists: {
            '/shifts': _shifts(),
            '/employees': _employees(),
            '/branches': const [],
            '/departments': const [],
          },
          // Where everyone without ORG.SHIFT.MANAGE reads the shifts from (GET /shifts refuses them).
          objects: {
            '/rosters/weekly-schedule': {'shifts': _shifts()},
          },
          failing: failRosters ? {'/rosters': ApiError(status: 500, code: 'ERR', message: 'Network down')} : const {},
        );

  final List<Map<String, dynamic>> entries;
  final List<Map<String, dynamic>> swaps;
  final bool failRosters;
  final List<String> publishedIds = [];

  @override
  Future<ListEnvelope<T>> getList<T>(
    String path, {
    PageQuery? query,
    Map<String, dynamic>? filters,
    bool authenticated = true,
    required T Function(dynamic) parseItem,
  }) async {
    if (failRosters && path == '/rosters') {
      throw ApiError(status: 500, code: 'ERR', message: 'Network down');
    }
    if (path == '/rosters') {
      return ListEnvelope(
        data: [for (final e in entries) parseItem(e)],
        meta: ResponseMeta(requestId: 'test'),
        pagination: PaginationMeta(page: 1, perPage: 100, total: entries.length, totalPages: 1),
      );
    }
    if (path == '/rosters/swap-requests') {
      return ListEnvelope(
        data: [for (final s in swaps) parseItem(s)],
        meta: ResponseMeta(requestId: 'test'),
        pagination: PaginationMeta(page: 1, perPage: 100, total: swaps.length, totalPages: 1),
      );
    }
    return super.getList(path, query: query, filters: filters, authenticated: authenticated, parseItem: parseItem);
  }

  @override
  Future<T> post<T>(
    String path, {
    dynamic body,
    Map<String, String>? headers,
    String? ifMatch,
    bool authenticated = true,
    required T Function(dynamic) parse,
  }) async {
    if (path.startsWith('/rosters/') && path.endsWith('/publish')) {
      final id = path.split('/')[2];
      publishedIds.add(id);
      for (final e in entries) {
        if (e['id'] == id) e['status'] = 'PUBLISHED';
      }
      return parse(entries.firstWhere((e) => e['id'] == id));
    }
    if (path.startsWith('/rosters/swap-requests/') && path.endsWith('/approve')) {
      final id = path.split('/')[3];
      for (final s in swaps) {
        if (s['id'] == id) s['status'] = 'APPROVED';
      }
      return parse(swaps.firstWhere((s) => s['id'] == id));
    }
    if (path.startsWith('/rosters/swap-requests/') && path.endsWith('/decline')) {
      final id = path.split('/')[3];
      for (final s in swaps) {
        if (s['id'] == id) s['status'] = 'DECLINED';
      }
      return parse(swaps.firstWhere((s) => s['id'] == id));
    }
    if (path == '/rosters') {
      final map = body as Map<String, dynamic>;
      final created = {
        'id': 'new-${entries.length + 1}',
        'employee_id': map['employee_id'],
        'roster_date': map['roster_date'],
        'shift_id': map['shift_id'],
        'is_week_off_override': map['is_week_off_override'] ?? false,
        'is_holiday_working_override': map['is_holiday_working_override'] ?? false,
        'status': 'DRAFT',
        'version': 1,
      };
      entries.add(created);
      return parse(created);
    }
    return super.post(path, body: body, headers: headers, ifMatch: ifMatch, authenticated: authenticated, parse: parse);
  }
}

Future<void> _pumpScreen(WidgetTester tester, _RosterFakeApi api, Widget child, {List<String> perms = const [attendanceView, attendanceRosterManage], String? empId = 'e1'}) async {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [apiClientProvider.overrideWithValue(api), fakeAuth(perms, employeeId: empId)],
      child: MaterialApp(home: child),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  test('date formatting matches Stitch format', () {
    expect(formatRosterDay('2026-12-21'), 'Mon 21 Dec');
    expect(formatRosterWeekRange('2026-12-21'), '21–27 Dec 2026');
  });

  testWidgets('Schedule renders full shift names, badges, and publishes all drafts', (tester) async {
    final today = isoDate(DateTime.now().toUtc());
    final api = _RosterFakeApi(
      entries: [_entry(id: 'r1', empId: 'e1', date: today, shiftId: 'sh-m', status: 'DRAFT')],
      swaps: [_swap(id: 'sw-1')],
    );
    await _pumpScreen(tester, api, const RosterHomeScreen());

    expect(find.text('Morning 06:00–14:00'), findsOneWidget);
    expect(find.text('Evening 14:00–22:00'), findsOneWidget);
    expect(find.text('Night 22:00–06:00'), findsOneWidget);
    expect(find.text('1 draft'), findsOneWidget);
    expect(find.text('Publish all'), findsOneWidget);

    await tester.tap(find.text('Publish all'));
    await tester.pumpAndSettle();
    expect(find.text('Publish 1 draft?'), findsOneWidget);

    await tester.tap(find.text('Publish 1 draft'));
    await tester.pumpAndSettle();
    expect(api.publishedIds, ['r1']);
    expect(find.text('Live'), findsOneWidget);
    expect(find.text('Publish all'), findsNothing);
  });

  testWidgets('Coverage tab shows percentage and Fill shift opens Add to Roster', (tester) async {
    final today = isoDate(DateTime.now().toUtc());
    final api = _RosterFakeApi(entries: [_entry(id: 'r1', empId: 'e1', date: today, shiftId: 'sh-m', status: 'PUBLISHED')]);
    await _pumpScreen(tester, api, const RosterHomeScreen());

    await tester.tap(find.text('Coverage'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Shifts fully staffed this week'), findsOneWidget);
    expect(find.text('NEEDS ATTENTION'), findsOneWidget);

    await tester.tap(find.text('Fill shift').first);
    await tester.pumpAndSettle();
    expect(find.text('Add to roster'), findsOneWidget);
    expect(find.text('Who is this for?'), findsOneWidget);
  });

  testWidgets('Error state renders Retry', (tester) async {
    final errApi = _RosterFakeApi(entries: [], failRosters: true);
    await _pumpScreen(tester, errApi, const RosterHomeScreen());
    expect(find.text("Couldn't load roster"), findsOneWidget);
    expect(find.text('Retry'), findsOneWidget);
  });

  testWidgets('Empty state renders Add to roster', (tester) async {
    final emptyApi = _RosterFakeApi(entries: []);
    await _pumpScreen(tester, emptyApi, const RosterHomeScreen());
    expect(find.text('No shifts planned this week'), findsOneWidget);
    expect(find.text('Add to roster'), findsAtLeastNWidgets(1));
  });

  testWidgets('My Roster hides Draft entries and shows only Live entries', (tester) async {
    final today = isoDate(DateTime.now().toUtc());
    final api = _RosterFakeApi(entries: [
      _entry(id: 'r-draft', empId: 'e1', date: today, shiftId: 'sh-m', status: 'DRAFT'),
      _entry(id: 'r-live', empId: 'e1', date: addDaysIso(today, 1), shiftId: 'sh-e', status: 'PUBLISHED'),
    ]);
    await _pumpScreen(tester, api, const MyRosterScreen(), perms: const [attendanceView]);
    expect(find.text('Draft'), findsNothing);
    expect(find.textContaining('No roster entry for today'), findsOneWidget);
    expect(find.text('Evening 14:00–22:00'), findsOneWidget);
  });

  testWidgets('Swap Requests screen approves pending swap and moves it to History', (tester) async {
    final api = _RosterFakeApi(entries: [], swaps: [_swap(id: 'sw-1')]);
    await _pumpScreen(tester, api, const RosterSwapRequestsScreen());
    expect(find.text('Priya Nair'), findsOneWidget);
    expect(find.text('Rohan Verma'), findsOneWidget);

    await tester.tap(find.text('Approve'));
    await tester.pumpAndSettle();
    expect(find.text('No pending swap requests.'), findsOneWidget);

    await tester.tap(find.text('History'));
    await tester.pumpAndSettle();
    expect(find.text('Approved'), findsOneWidget);
  });

  testWidgets('Person Month View shows summary counts and selected day detail', (tester) async {
    final today = DateTime.now().toUtc();
    final api = _RosterFakeApi(entries: [_entry(id: 'r1', empId: 'e1', date: isoDate(today), shiftId: 'sh-m', status: 'DRAFT')]);
    final emp = Employee.fromJson(_employees().first);
    final shifts = [for (final s in _shifts()) RosterShift.fromJson(s)];
    await _pumpScreen(tester, api, PersonMonthView(employee: emp, shifts: shifts, initialMonth: today));
    expect(find.text('Shifts'), findsOneWidget);
    expect(find.text('Week offs'), findsOneWidget);
    expect(find.text('Drafts'), findsOneWidget);
    expect(find.text('Edit'), findsOneWidget);
  });
}
