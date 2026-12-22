import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/core/time.dart';
import 'package:hrms_mobile/features/attendance/presentation/roster/my_roster_screen.dart';

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';

/// Today on My Roster when nothing is rostered: the usual shift or the day off, as the server says.
const _profile = '/employee-work-profile/me';
const _calendar = '/employee-calendar/me';
final _down = ApiError(status: 500, code: 'X', message: 'down');

Future<void> _pump(WidgetTester tester, {Map<String, dynamic>? day, bool shift = true, Set<String> failing = const {}, bool rostered = false, double width = 390, double scale = 1}) async {
  tester.view.physicalSize = Size(width, 1600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final today = businessToday('Asia/Kolkata');
  final api = FakeApiClient(
    lists: {
      '/rosters': [
        if (rostered) {'id': 'r', 'employee_id': 'e1', 'roster_date': today, 'shift_id': 'sh-n', 'status': 'PUBLISHED', 'version': 1},
      ],
    },
    objects: {
      '/rosters/weekly-schedule': {
        'shifts': [
          {'id': 'sh-n', 'name': 'Night', 'start_time': '22:00:00', 'end_time': '06:00:00', 'is_night_shift': true},
        ],
      },
      _profile: {
        'shift': shift ? {'name': 'General', 'start_time': '09:00:00', 'end_time': '17:00:00'} : null,
      },
      _calendar: {
        'from_date': today,
        'to_date': today,
        'configuration': 'COMPLETE',
        'leave_included': true,
        'days': [
          {'date': today, 'configured': true, 'day_type': 'WORKING', ...?day},
        ],
      },
    },
    failing: {for (final p in failing) p: _down},
  );
  await tester.pumpWidget(ProviderScope(
    overrides: [apiClientProvider.overrideWithValue(api), fakeAuth(const [attendanceView], employeeId: 'e1')],
    child: MaterialApp(
      builder: (context, child) => MediaQuery(data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear(scale)), child: child!),
      home: const MyRosterScreen(),
    ),
  ));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('a working day shows the usual shift, not "no shift"', (tester) async {
    await _pump(tester);
    expect(find.text('General 09:00–17:00'), findsOneWidget);
    expect(find.text('Your usual shift. There is no roster change for today.'), findsOneWidget);
    expect(find.textContaining('No shift'), findsNothing);
    expect(find.text('Days not listed follow your usual shift and days off.'), findsOneWidget);
  });

  testWidgets('a published entry wins over the usual shift', (tester) async {
    await _pump(tester, rostered: true);
    expect(find.text('Night 22:00–06:00'), findsOneWidget);
    expect(find.textContaining('General'), findsNothing);
  });

  for (final (name, day, text) in [
    ('weekly off', {'day_type': 'WEEKLY_OFF'}, 'Weekly off'),
    ('holiday', {'day_type': 'HOLIDAY', 'holiday_name': 'Diwali'}, 'Holiday · Diwali'),
    ('full-day leave', {'leave': [{'status': 'APPROVED', 'fraction': '1'}]}, 'Approved leave'),
  ]) {
    testWidgets('$name is shown instead of the usual shift', (tester) async {
      await _pump(tester, day: day);
      expect(find.text(text), findsOneWidget);
      expect(find.textContaining('General'), findsNothing);
    });
  }

  testWidgets('pending leave does not hide the shift; half-day leave says so', (tester) async {
    await _pump(tester, day: {'leave': [{'status': 'PENDING', 'fraction': '1'}]});
    expect(find.text('Your usual shift. There is no roster change for today.'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
    await _pump(tester, day: {'leave': [{'status': 'APPROVED', 'fraction': '0.5', 'half': 'FIRST_HALF'}]});
    expect(find.text('Your usual shift, with half the day off.'), findsOneWidget);
  });

  testWidgets('it does not claim today is a working day when the calendar is unknown', (tester) async {
    for (final failing in [{_calendar}, <String>{}]) {
      await _pump(tester, failing: failing, day: {'configured': false, 'day_type': null});
      expect(find.text('This is your usual shift. It applies today unless today is a day off for you.'), findsOneWidget);
      await tester.pumpWidget(const SizedBox());
    }
  });

  testWidgets('no usual shift, and a failed read, are told apart', (tester) async {
    await _pump(tester, shift: false);
    expect(find.text('No roster entry for today, and no usual shift is assigned to you.'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
    await _pump(tester, failing: {_profile});
    expect(find.text("No roster entry for today. We couldn't load your usual shift."), findsOneWidget);
    expect(find.text('Retry'), findsNothing, reason: 'the roster itself loaded');
  });

  testWidgets('no overflow at 360 px with 1.3x text', (tester) async {
    await _pump(tester, width: 360, scale: 1.3);
    expect(tester.takeException(), isNull);
  });
}
