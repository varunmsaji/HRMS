import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/api/server_reachability.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/core/theme/app_theme.dart';
import 'package:hrms_mobile/features/approvals/presentation/approvals_screen.dart' show pendingApprovalsCountProvider;
import 'package:hrms_mobile/features/attendance/data/attendance_repository.dart';
import 'package:hrms_mobile/features/attendance/domain/punch_location.dart';
import 'package:hrms_mobile/features/home/presentation/employee_home_screen.dart';
import 'package:hrms_mobile/features/home/state/home_providers.dart' show homeLeaveProvider;

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';
import 'support/test_themes.dart';

// Phase 1, items 1, 2 and 4: a failed Home read says so and retries alone; the connection notice
// reflects real request outcomes; the profile avatar opens the existing profile route.

class _Repo implements AttendanceRepository {
  @override
  Future<FaceEnrollmentStatus> getMyFaceEnrollment() async => FaceEnrollmentStatus();
  @override
  Future<GeofencePolicyMe> getMyGeofencePolicy() async => GeofencePolicyMe.disabled;
  @override
  Future<List<Punch>> listPunches({required String employeeId, required String dateFrom, required String dateTo}) async => [];
  @override
  Future<List<AttendanceDay>> listAttendanceDays({String? employeeId, required String dateFrom, required String dateTo, String? attendanceStatus}) async => [];
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

final _down = ApiError(status: 500, code: 'X', message: 'down');
const _perms = [attendancePunch, attendanceView, leaveBalanceView, employeeView];
final _leaveApp = {'id': 'a-1', 'employee_id': 'e-1', 'leave_type_id': 'lt-1', 'start_date': '2026-11-02', 'end_date': '2026-11-03', 'total_days': '2', 'status': 'SUBMITTED', 'version': 1};

FakeApiClient _api(Map<String, Object> failing, {bool withLeave = true}) => FakeApiClient(
      objects: {
        '/employees/e-1': {'id': 'e-1', 'employee_code': 'EMP-007', 'first_name': 'Asha', 'last_name': 'Rao', 'status': 'ACTIVE', 'is_active': true, 'version': 1},
        '/employee-work-profile/me': {'shift': {'name': 'General', 'start_time': '09:30:00', 'end_time': '18:30:00', 'timezone': 'Asia/Kolkata'}},
      },
      lists: {
        '/leave-balances': [
          {'employee_id': 'e-1', 'leave_type_id': 'lt-1', 'leave_type_code': 'CL', 'leave_type_name': 'Casual leave', 'balance': '8.5', 'reserved_balance': '1'},
        ],
        '/leave-applications': withLeave ? [_leaveApp] : const [],
        '/leave-types': [
          {'id': 'lt-1', 'name': 'Casual leave', 'is_active': true},
        ],
        '/regularizations': [
          {'id': 'r-1', 'employee_id': 'e-1', 'request_type': 'MISSING_PUNCH', 'attendance_date': '2026-11-04', 'request_status': 'SUBMITTED'},
        ],
      },
      failing: failing,
    );

int _reads(FakeApiClient api, String path) => api.listCalls.where((c) => c.path == path).length;

Future<GoRouter> _pump(WidgetTester tester, FakeApiClient api, {List<String> permissions = _perms, String? employeeId = 'e-1', double width = 390, double textScale = 1.0, List<Override> overrides = const []}) async {
  tester.view.physicalSize = Size(width, 2400) * 3;
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  final router = GoRouter(routes: [
    GoRoute(path: '/', builder: (_, __) => const EmployeeHomeScreen()),
    GoRoute(path: '/app/me', builder: (_, __) => const Scaffold(body: Text('PROFILE SCREEN'))),
    GoRoute(path: '/app/notifications', builder: (_, __) => const Scaffold(body: Text('NOTIFICATIONS'))),
  ]);
  await tester.pumpWidget(ProviderScope(
    overrides: [fakeAuth(permissions, employeeId: employeeId), attendanceRepositoryProvider.overrideWithValue(_Repo()), apiClientProvider.overrideWithValue(api), ...overrides],
    child: MaterialApp.router(
      theme: AppTheme.employee,
      routerConfig: router,
      builder: (context, child) => MediaQuery(data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear(textScale)), child: child!),
    ),
  ));
  await tester.pumpAndSettle();
  return router;
}

void main() {
  setUpAll(primeThemes);
  setUp(ServerReachabilityTracker.instance.reset);

  group('a failed read is shown as failed, never as empty', () {
    testWidgets('all reads succeed: data, no error cards', (tester) async {
      await _pump(tester, _api({}));
      expect(find.text('Pending for you'), findsOneWidget);
      expect(find.textContaining("Couldn't load"), findsNothing);
    });

    testWidgets('empty (not failed): no card and no error', (tester) async {
      final api = FakeApiClient(objects: _api({}).objects, lists: {'/leave-balances': const [], '/leave-applications': const [], '/regularizations': const [], '/leave-types': const []});
      await _pump(tester, api);
      expect(find.text('Pending for you'), findsNothing);
      expect(find.textContaining("Couldn't load"), findsNothing);
    });

    testWidgets('leave failing: says so, still shows corrections, and invents no count', (tester) async {
      await _pump(tester, _api({'/leave-applications': _down}));
      expect(find.text("Couldn't load your leave requests."), findsOneWidget);
      expect(find.text('Attendance regularization'), findsOneWidget, reason: 'the other read is not hidden');
      expect(find.text('Leave request'), findsNothing);
      expect(find.text("Couldn't load your attendance corrections."), findsNothing);
    });

    testWidgets('corrections failing: says so, still shows leave', (tester) async {
      await _pump(tester, _api({'/regularizations': _down}));
      expect(find.text("Couldn't load your attendance corrections."), findsOneWidget);
      expect(find.text('Leave request'), findsOneWidget);
    });

    testWidgets('both failing at once: two messages, each with its own retry, nothing else lost', (tester) async {
      await _pump(tester, _api({'/leave-applications': _down, '/regularizations': _down}));
      expect(find.text("Couldn't load your leave requests."), findsOneWidget);
      expect(find.text("Couldn't load your attendance corrections."), findsOneWidget);
      expect(find.text('Retry'), findsNWidgets(2));
      expect(find.text('Pending for you'), findsNothing);
      expect(find.text('Mark Attendance'), findsOneWidget, reason: 'the punch card is independent');
    });

    testWidgets('Retry re-reads only the failed resource, and a success clears the message', (tester) async {
      final failing = <String, Object>{'/leave-applications': _down};
      final api = _api(failing);
      await _pump(tester, api);
      final leaveBefore = _reads(api, '/leave-applications'), correctionsBefore = _reads(api, '/regularizations'), balancesBefore = _reads(api, '/leave-balances');
      failing.remove('/leave-applications');
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();
      expect(_reads(api, '/leave-applications'), leaveBefore + 1);
      expect(_reads(api, '/regularizations'), correctionsBefore, reason: 'other cards are not reloaded');
      expect(_reads(api, '/leave-balances'), balancesBefore);
      expect(find.text("Couldn't load your leave requests."), findsNothing);
      expect(find.text('Leave request'), findsOneWidget);
    });

    testWidgets('Retry that fails again keeps the message', (tester) async {
      final api = _api({'/leave-applications': _down});
      await _pump(tester, api);
      final before = _reads(api, '/leave-applications');
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();
      expect(_reads(api, '/leave-applications'), before + 1);
      expect(find.text("Couldn't load your leave requests."), findsOneWidget);
    });

    testWidgets('a refresh that fails over loaded data keeps the data and says it is stale; Retry recovers', (tester) async {
      final failing = <String, Object>{};
      final api = _api(failing);
      await _pump(tester, api);
      expect(find.text('Leave request'), findsOneWidget);
      // Pull-to-refresh style: invalidate while the server now answers 500 (an HTTP error, not "no response").
      failing['/leave-applications'] = _down;
      final container = ProviderScope.containerOf(tester.element(find.byType(EmployeeHomeScreen)));
      container.invalidate(homeLeaveProvider('e-1'));
      await tester.pumpAndSettle();
      expect(find.text('Leave request'), findsOneWidget, reason: 'the earlier data is kept');
      expect(find.text("Couldn't refresh. Showing earlier data."), findsOneWidget);
      expect(find.text("Couldn't load your leave requests."), findsNothing, reason: 'this is stale data, not a failed first load');
      failing.remove('/leave-applications');
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();
      expect(find.text("Couldn't refresh. Showing earlier data."), findsNothing);
      expect(find.text('Leave request'), findsOneWidget);
    });

    testWidgets('a failed approvals count is not "nothing waiting"', (tester) async {
      var calls = 0;
      await _pump(tester, _api({}), permissions: [..._perms, leaveApplicationApprove], overrides: [
        pendingApprovalsCountProvider.overrideWith((ref) async {
          calls++;
          if (calls == 1) throw _down;
          return 3;
        }),
      ]);
      expect(find.text("Couldn't load your approvals."), findsOneWidget);
      expect(find.textContaining('waiting for your decision'), findsNothing);
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();
      expect(find.text('3 requests are waiting for your decision'), findsOneWidget);
      expect(find.text("Couldn't load your approvals."), findsNothing);
    });

    for (final w in [320.0, 360.0, 412.0]) {
      for (final scale in [1.0, 1.3, 2.0]) {
        testWidgets('error cards fit at ${w.toInt()}dp, text x$scale, with a 48dp Retry', (tester) async {
          await _pump(tester, _api({'/leave-applications': _down, '/regularizations': _down}), width: w, textScale: scale);
          expect(tester.takeException(), isNull);
          for (final r in tester.widgetList(find.widgetWithText(TextButton, 'Retry'))) {
            final size = tester.getSize(find.byWidget(r));
            expect(size.height, greaterThanOrEqualTo(48));
            expect(size.width, greaterThanOrEqualTo(48));
          }
        });
      }
    }
  });

  group('connection notice reflects real request outcomes', () {
    testWidgets('no notice before anything is known, or while the server answers', (tester) async {
      await _pump(tester, _api({}));
      expect(find.text("Can't reach the server"), findsNothing);
      ServerReachabilityTracker.instance.recordResponse(success: false); // an error response
      await tester.pump();
      expect(find.text("Can't reach the server"), findsNothing);
    });

    testWidgets('no response: notice appears; with no known success it claims no last-updated time', (tester) async {
      await _pump(tester, _api({}));
      ServerReachabilityTracker.instance.reset();
      ServerReachabilityTracker.instance.recordNoResponse();
      await tester.pump();
      expect(find.text("Can't reach the server"), findsOneWidget);
      expect(find.textContaining('Last updated'), findsNothing);
    });

    testWidgets('with a real earlier success, last updated is shown in the company zone', (tester) async {
      await _pump(tester, _api({}));
      // 04:45 UTC is 10:15 in Asia/Kolkata.
      ServerReachabilityTracker.instance.recordResponse(success: true, now: DateTime.utc(2026, 12, 20, 4, 45));
      ServerReachabilityTracker.instance.recordNoResponse();
      await tester.pump();
      expect(find.textContaining('Last updated 10:15 am'), findsOneWidget);
    });

    testWidgets('Retry re-reads Home and the notice goes once the server answers again', (tester) async {
      final api = _api({});
      await _pump(tester, api);
      ServerReachabilityTracker.instance.recordNoResponse();
      await tester.pump();
      final before = _reads(api, '/leave-applications');
      await tester.tap(find.text('Retry'));
      ServerReachabilityTracker.instance.recordResponse(success: true);
      await tester.pumpAndSettle();
      expect(_reads(api, '/leave-applications'), before + 1);
      expect(find.text("Can't reach the server"), findsNothing);
    });
  });

  group('profile access from the Home header', () {
    testWidgets('a visible, labelled, 48dp profile button opens the existing profile route', (tester) async {
      final router = await _pump(tester, _api({}));
      final button = find.byTooltip('Your profile');
      expect(button, findsOneWidget);
      expect(find.text('A'), findsOneWidget, reason: 'initial of the employee\'s first name');
      final target = tester.getSize(find.descendant(of: button, matching: find.byType(InkResponse)));
      expect(target.width, greaterThanOrEqualTo(48));
      expect(target.height, greaterThanOrEqualTo(48));
      final node = tester.getSemantics(find.bySemanticsLabel('Your profile'));
      expect(node.label, 'Your profile');
      expect(node.hasFlag(SemanticsFlag.isButton), isTrue);
      expect(node.getSemanticsData().hasAction(SemanticsAction.tap), isTrue);
      await tester.tap(button);
      await tester.pumpAndSettle();
      expect(find.text('PROFILE SCREEN'), findsOneWidget);
      // Opened with push, like Settings does: Back returns to Home.
      router.pop();
      await tester.pumpAndSettle();
      expect(find.text('PROFILE SCREEN'), findsNothing);
      expect(find.byTooltip('Your profile'), findsOneWidget);
    });

    testWidgets('an account with no employee record still reaches its profile screen', (tester) async {
      final router = await _pump(tester, _api({}), employeeId: null);
      expect(find.text('No employee record is linked to your account.'), findsOneWidget);
      await tester.tap(find.byTooltip('Your profile'));
      await tester.pumpAndSettle();
      expect(find.text('PROFILE SCREEN'), findsOneWidget);
      router.pop();
    });

    testWidgets('an approver (manager/employer permissions) gets the same button, and nothing else about it changes', (tester) async {
      await _pump(tester, _api({}), permissions: [..._perms, leaveApplicationApprove]);
      expect(find.byTooltip('Your profile'), findsOneWidget);
    });

    testWidgets('without permission to read the name it shows "Me", not an invented initial', (tester) async {
      await _pump(tester, _api({}), permissions: [attendancePunch, attendanceView]);
      expect(find.text('Me'), findsOneWidget);
      expect(find.byTooltip('Your profile'), findsOneWidget);
    });
  });
}
