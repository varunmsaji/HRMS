import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_client.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/api/envelope.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/nav/nav_entries.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/core/theme/app_theme.dart';
import 'package:hrms_mobile/features/attendance/domain/face_roster.dart';
import 'package:hrms_mobile/features/attendance/presentation/face_enrollment_admin_card.dart';
import 'package:hrms_mobile/features/attendance/presentation/face_enrollment_roster_screen.dart';

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';

const _roster = '/attendance/face-enrollment/roster';
const _windows = '/attendance/face-enrollment/windows';

Map<String, dynamic> _person(int n, {String state = 'NOT_ENROLLED', bool login = true, String? expires, bool usedUp = false, String? submitted}) => {
      'employee_id': 'e-$n',
      'employee_code': 'E-$n',
      'employee_name': 'Person $n',
      'enrollment_state': state,
      'has_login': login,
      'window_expires_at': expires,
      'tries_used_up': usedUp,
      'submitted_at': submitted,
    };

/// Serves each view its own rows, a page at a time, and can hold back one view's answer.
class _Api extends FakeApiClient {
  _Api(this.views, {super.objects, super.failing});

  final Map<String, List<Map<String, dynamic>>> views;
  final asked = <(String, int)>[];
  final holds = <String, Completer<void>>{};

  @override
  Future<ListEnvelope<T>> getList<T>(String path, {required T Function(dynamic) parseItem, PageQuery? query, Map<String, dynamic>? filters, bool authenticated = true}) async {
    if (path != _roster || failing.containsKey(path)) return super.getList(path, parseItem: parseItem, query: query, filters: filters);
    final view = filters!['view'] as String;
    final page = query!.page!, size = query.perPage!;
    asked.add((view, page));
    await holds[view]?.future;
    final rows = views[view] ?? const [];
    return ListEnvelope(
      data: rows.skip((page - 1) * size).take(size).map(parseItem).toList(),
      pagination: PaginationMeta(page: page, perPage: size, total: rows.length, totalPages: (rows.length / size).ceil()),
      meta: ResponseMeta(requestId: 'r'),
    );
  }
}

Future<void> _pump(WidgetTester tester, FakeApiClient api, {Size size = const Size(400, 1600)}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    overrides: [apiClientProvider.overrideWithValue(api), fakeAuth(const [attendanceFaceEnrollmentManage])],
    child: MaterialApp(theme: AppTheme.employee, home: const FaceEnrollmentRosterScreen()),
  ));
  await tester.pumpAndSettle();
}

Future<void> _show(WidgetTester tester, FaceRosterView view) async {
  await tester.tap(find.widgetWithText(ChoiceChip, view.label));
  await tester.pumpAndSettle();
}

void main() {
  test('says why each person is on the list', () {
    String label(Map<String, dynamic> json) => faceRosterSituation(FaceRosterEntry.fromJson(json), 'Asia/Kolkata').label;
    expect(label(_person(1, state: 'PENDING_APPROVAL', submitted: '2026-12-30T05:00:00Z')), 'Waiting for approval');
    expect(label(_person(1, state: 'ENROLLMENT_AVAILABLE', expires: '2026-12-30T05:00:00Z')), 'Open');
    expect(label(_person(1, login: false, usedUp: true)), 'No login yet');
    expect(label(_person(1, usedUp: true, expires: '2026-12-30T05:00:00Z')), 'No tries left');
    expect(label(_person(1, state: 'REJECTED', expires: '2026-12-30T05:00:00Z')), 'Expired');
    expect(label(_person(1, state: 'REJECTED')), 'Rejected');
    expect(label(_person(1, state: 'REVOKED')), 'Revoked');
    expect(label(_person(1)), 'Not opened');
  });

  test('the menu entry and the route guard follow the face enrollment permission', () {
    const route = '/app/attendance/face-enrollment';
    bool listed(List<String> permissions) => visibleNavGroups(permissions).any((g) => g.items.any((e) => e.route == route));
    expect(listed(const [attendanceFaceEnrollmentManage]), isTrue);
    expect(listed(const [attendanceView, attendanceViewAll]), isFalse);
    expect(isGuardedRoute(route), isTrue);
  });

  testWidgets('opens on the photos to approve; reviewing one opens the card and refreshes the list', (tester) async {
    final api = _Api({
      'PENDING_APPROVAL': [_person(1, state: 'PENDING_APPROVAL', submitted: '2026-12-30T05:00:00Z')],
    }, objects: {
      '/attendance/face-profiles/e-1/enrollment': {'profile': null, 'open_window': null},
    });
    await _pump(tester, api);
    expect(api.asked, [('PENDING_APPROVAL', 1)]);
    expect(find.text('Photos sent 30 Dec 2026, 10:30 am IST'), findsOneWidget);
    expect(find.byType(Checkbox), findsNothing);

    await tester.tap(find.text('Review photos'));
    await tester.pumpAndSettle();
    expect(tester.widget<FaceEnrollmentAdminCard>(find.byType(FaceEnrollmentAdminCard)).employeeId, 'e-1');

    api.views['PENDING_APPROVAL'] = const []; // approved meanwhile
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Person 1'), findsNothing);
    expect(find.text(FaceRosterView.pendingApproval.emptyTitle), findsOneWidget);
  });

  testWidgets('a late answer from the previous list is dropped', (tester) async {
    final api = _Api({
      'OPEN': [_person(1, state: 'ENROLLMENT_AVAILABLE', expires: '2026-12-31T05:00:00Z')],
      'NEEDS_OPENING': [_person(2)],
    });
    await _pump(tester, api);
    final hold = api.holds['OPEN'] = Completer<void>();
    await tester.tap(find.widgetWithText(ChoiceChip, FaceRosterView.open.label));
    await tester.pump();
    await _show(tester, FaceRosterView.needsOpening);
    hold.complete();
    await tester.pumpAndSettle();
    expect(find.text('Person 2'), findsOneWidget);
    expect(find.text('Person 1'), findsNothing);
  });

  testWidgets('opens it for everyone with a login, and names who was refused', (tester) async {
    final api = _Api({
      'NEEDS_OPENING': [_person(1), _person(2), _person(3, login: false)],
    }, objects: {
      _windows: {
        'opened': 1,
        'results': [
          {'employee_id': 'e-1', 'opened': true, 'code': null, 'message': null, 'notification_status': 'FAILED'},
          {'employee_id': 'e-2', 'opened': false, 'code': 'X', 'message': 'Already enrolled.', 'notification_status': null},
        ],
      },
    });
    await _pump(tester, api);
    await _show(tester, FaceRosterView.needsOpening);
    expect(tester.widget<Checkbox>(find.byType(Checkbox).last).onChanged, isNull, reason: 'no login, so not selectable');

    await tester.tap(find.text('Select everyone on this page'));
    await tester.pump();
    await tester.tap(find.text('Open enrollment for 2'));
    await tester.pumpAndSettle();
    expect(api.calls.single.path, _windows);
    expect(api.calls.single.body, {'employee_ids': ['e-1', 'e-2']});
    expect(find.text('Person 2: Already enrolled.'), findsOneWidget);
    expect(find.textContaining('opened for 1 person. 1 of them could not be emailed'), findsOneWidget);
    expect(find.text('Open enrollment'), findsOneWidget, reason: 'nothing is left selected');
  });

  testWidgets('a failed bulk open says so and keeps the selection', (tester) async {
    final api = _Api({'NEEDS_OPENING': [_person(1)]}, failing: {_windows: ApiError(status: 500, code: 'INTERNAL_ERROR', message: 'Server problem')});
    await _pump(tester, api);
    await _show(tester, FaceRosterView.needsOpening);
    await tester.tap(find.byType(Checkbox).last);
    await tester.pump();
    await tester.tap(find.text('Open enrollment for 1'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Could not open face enrollment.'), findsOneWidget);
    expect(find.text('Open enrollment for 1'), findsOneWidget);
  });

  testWidgets('changing page clears the selection, and an emptied last page steps back', (tester) async {
    final api = _Api({'NEEDS_OPENING': [for (var i = 1; i <= 51; i++) _person(i)]});
    await _pump(tester, api, size: const Size(400, 9000));
    await _show(tester, FaceRosterView.needsOpening);
    await tester.tap(find.text('Select everyone on this page'));
    await tester.pump();
    expect(find.text('Open enrollment for 50'), findsOneWidget);
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    expect(find.text('Person 51'), findsOneWidget);
    expect(find.text('Open enrollment'), findsOneWidget);

    api.views['NEEDS_OPENING']!.removeLast();
    api.asked.clear();
    await tester.fling(find.text('Person 51'), const Offset(0, 3000), 5000);
    await tester.pumpAndSettle();
    expect(api.asked, [('NEEDS_OPENING', 2), ('NEEDS_OPENING', 1)]);
    expect(find.text('Person 1'), findsOneWidget);
  });

  testWidgets('without permission on the server it says no access', (tester) async {
    await _pump(tester, _Api(const {}, failing: {_roster: ApiError(status: 403, code: 'FORBIDDEN', message: 'No')}));
    expect(find.text('No access'), findsOneWidget);
    expect(find.text('Try again'), findsNothing);
  });

  testWidgets('fits a narrow phone at large text', (tester) async {
    // Real letter widths: the test font is about twice as wide.
    await tester.runAsync(() async {
      for (final (family, file) in [('IBMPlexSans_regular', 'Regular'), ('IBMPlexSans_500', 'Medium'), ('IBMPlexSans_600', 'SemiBold'), ('IBMPlexSans_700', 'Bold')]) {
        await (FontLoader(family)..addFont(File('test/fonts/IBMPlexSans-$file.ttf').readAsBytes().then((b) => ByteData.view(b.buffer)))).load();
      }
    });
    tester.platformDispatcher.textScaleFactorTestValue = 1.6;
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await _pump(tester, _Api({'NEEDS_OPENING': [_person(1), _person(2, login: false)]}), size: const Size(360, 1600));
    await _show(tester, FaceRosterView.needsOpening);
    expect(tester.takeException(), isNull);
    expect(find.text('No login yet'), findsOneWidget);
  });
}
