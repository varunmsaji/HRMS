import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/core/router/app_router.dart';
import 'package:hrms_mobile/features/attendance/domain/roster_views.dart';
import 'package:hrms_mobile/features/attendance/presentation/roster/my_roster_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/roster/roster_home_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/roster/roster_swap_requests_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/rosters_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/shift_swaps_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/weekly_schedule_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/workforce_roster_screen.dart';
import 'package:hrms_mobile/features/auth/state/auth_controller.dart';

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';

// The roster permissions the API seeds for each role (organisation/service.py).
const _employee = [attendancePunch, attendanceView];
const _branchManager = [..._employee, attendanceRegularizationApprove, leaveApplicationApprove, employeeViewAll];
const _hrAdmin = [..._branchManager, attendanceViewAll];
const _companyAdmin = [dashboardCompanyView, ..._hrAdmin, attendanceRosterManage, orgShiftManage];

/// `GET /shifts` answers as the API does: 403 without ORG.SHIFT.MANAGE.
FakeApiClient _api(List<String> permissions) {
  final today = isoToday();
  const shift = {'id': 'sh-m', 'name': 'Morning', 'start_time': '06:00:00', 'end_time': '14:00:00', 'min_staff': 1, 'is_night_shift': false};
  return FakeApiClient(
    lists: {
      '/shifts': [shift],
      '/employees': [
        {'id': 'e1', 'employee_code': 'EMP-01', 'first_name': 'Priya', 'last_name': 'Nair', 'status': 'ACTIVE', 'is_active': true, 'version': 1},
      ],
      '/rosters': [
        for (final d in [today, addDaysIso(today, 1)])
          {'id': 'r-$d', 'employee_id': 'e1', 'roster_date': d, 'shift_id': 'sh-m', 'is_week_off_override': false, 'is_holiday_working_override': false, 'status': 'PUBLISHED', 'version': 1},
      ],
    },
    objects: {
      '/rosters/weekly-schedule': {
        'week_start': mondayOfIso(today),
        'week_end': addDaysIso(mondayOfIso(today), 6),
        'days': [for (var i = 0; i < 7; i++) addDaysIso(mondayOfIso(today), i)],
        'shifts': [shift],
        'totals': <String, dynamic>{},
      },
    },
    failing: {
      if (!permissions.contains(orgShiftManage)) '/shifts': ApiError(status: 403, code: 'FORBIDDEN', message: 'Not allowed'),
      if (!permissions.contains(employeeViewAll)) '/employees': ApiError(status: 403, code: 'FORBIDDEN', message: 'Not allowed'),
    },
  );
}

/// The company day (fakeAuth's timezone is Asia/Kolkata, UTC+5:30).
String isoToday() => DateTime.now().toUtc().add(const Duration(hours: 5, minutes: 30)).toIso8601String().substring(0, 10);

/// Opens [location] in the app's real router, guard included.
Future<GoRouter> _open(WidgetTester tester, List<String> permissions, String location) async {
  tester.view.physicalSize = const Size(390, 844);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final container = ProviderContainer(overrides: [apiClientProvider.overrideWithValue(_api(permissions)), fakeAuth(permissions, employeeId: 'e1')]);
  addTearDown(container.dispose);
  final router = container.read(appRouterProvider)..go(location);
  await tester.pumpWidget(UncontrolledProviderScope(container: container, child: MaterialApp.router(routerConfig: router)));
  await tester.pumpAndSettle();
  return router;
}

void main() {
  for (final role in {'branch manager': _branchManager, 'HR administrator': _hrAdmin, 'company administrator': _companyAdmin}.entries) {
    testWidgets('${role.key}: Shift Rosters opens the planner with the team in it', (tester) async {
      await _open(tester, role.value, '/app/schedule');
      expect(find.byType(RosterHomeScreen), findsOneWidget);
      expect(find.byType(MyRosterScreen), findsNothing);
      expect(find.text("Couldn't load roster"), findsNothing);
      expect(find.text('Morning 06:00–14:00'), findsOneWidget);
      expect(find.text('Add to roster'), role.value.contains(attendanceRosterManage) ? findsOneWidget : findsNothing);
    });
  }

  testWidgets('a team viewer who cannot list employees gets the read-only week, not an error', (tester) async {
    await _open(tester, const [attendanceView, attendanceRosterManage], '/app/schedule');
    expect(find.byType(WeeklyScheduleScreen), findsOneWidget);
    expect(find.byType(RosterHomeScreen), findsNothing);
  });

  testWidgets('employee: My roster loads with the shift name, though they may not read the shift list', (tester) async {
    await _open(tester, _employee, '/app/my-roster');
    expect(find.byType(MyRosterScreen), findsOneWidget);
    expect(find.text('Morning 06:00–14:00'), findsNWidgets(2), reason: 'today and tomorrow');
  });

  testWidgets('employee: the team planner stays closed', (tester) async {
    final router = await _open(tester, _employee, '/app/my-roster');
    expect(appRedirect(ProviderScope.containerOf(tester.element(find.byType(MyRosterScreen))).read(authControllerProvider), '/app/schedule'), '/app/home');
    expect(router.state.matchedLocation, '/app/my-roster');
  });

  testWidgets('the view menu opens Week, and Coverage there comes back to the Coverage tab', (tester) async {
    await _open(tester, _companyAdmin, '/app/schedule');
    await tester.tap(find.byTooltip('Other roster views'));
    await tester.pumpAndSettle();
    for (final label in ['Week', 'Month', 'Day', 'List']) {
      expect(find.text(label), findsOneWidget, reason: label);
    }
    await tester.tap(find.text('Week'));
    await tester.pumpAndSettle();
    expect(find.byType(WorkforceRosterScreen), findsOneWidget);
    await tester.tap(find.widgetWithText(ChoiceChip, 'Coverage'));
    await tester.pumpAndSettle();
    expect(find.byType(RosterHomeScreen), findsOneWidget);
    expect(find.textContaining('Shifts fully staffed this week'), findsOneWidget);
  });

  testWidgets('the view menu offers a branch manager only the views they can read', (tester) async {
    await _open(tester, _branchManager, '/app/schedule');
    await tester.tap(find.byTooltip('Other roster views'));
    await tester.pumpAndSettle();
    expect(find.text('Day'), findsNothing, reason: 'the day board needs the shift list');
    await tester.tap(find.text('List'));
    await tester.pumpAndSettle();
    expect(find.byType(RostersScreen), findsOneWidget);
  });

  testWidgets('swaps: approving is offered only to a roster manager', (tester) async {
    await _open(tester, _branchManager, '/app/schedule');
    await tester.tap(find.byTooltip('Shift swap requests'));
    await tester.pumpAndSettle();
    expect(find.byType(ShiftSwapsScreen), findsOneWidget);
    expect(find.byType(RosterSwapRequestsScreen), findsNothing);
  });

  testWidgets('Back works when a roster screen was opened from a link', (tester) async {
    final router = await _open(tester, _employee, '/app/my-roster');
    await tester.tap(find.byTooltip('Back'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
    expect(router.state.matchedLocation, '/app/more');
  });

  testWidgets('My Roster is in the More menu for an employee and for a manager', (tester) async {
    for (final permissions in [_employee, _branchManager]) {
      await _open(tester, permissions, '/app/more');
      await tester.scrollUntilVisible(find.text('My Roster'), 200, scrollable: find.byType(Scrollable).first);
      await tester.tap(find.text('My Roster'));
      await tester.pumpAndSettle();
      expect(find.byType(MyRosterScreen), findsOneWidget);
      await tester.pumpWidget(const SizedBox());
    }
  });
}
