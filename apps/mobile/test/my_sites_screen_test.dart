import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/features/attendance/presentation/my_sites_screen.dart';

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';

const _path = '/attendance/workplaces/me';

Map<String, dynamic> _site(String name, {bool own = false, String status = 'ACTIVE', bool usable = true, String? from, String? to, String? city}) => {
      'branch_id': name,
      'name': name,
      'city': city,
      'address_line1': null,
      'is_assigned_branch': own,
      'authorization_id': null,
      'effective_from': from,
      'effective_to': to,
      'status': status,
      'usable': usable,
    };

Future<void> _pump(WidgetTester tester, String mode, List<Map<String, dynamic>> sites, {bool failing = false, double scale = 1}) async {
  tester.view.physicalSize = const Size(360, 1400);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    overrides: [
      apiClientProvider.overrideWithValue(FakeApiClient(
        objects: {_path: {'mode': mode, 'workplaces': sites}},
        failing: {if (failing) _path: ApiError(status: 500, code: 'X', message: 'down')},
      )),
      fakeAuth(const [attendancePunch], employeeId: 'e1'),
    ],
    child: MaterialApp(
      builder: (context, child) => MediaQuery(data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear(scale)), child: child!),
      home: const MySitesScreen(),
    ),
  ));
  await tester.pumpAndSettle();
}

void main() {
  final sites = [
    _site('Kochi Office', own: true, city: 'Kochi'),
    _site('Site B', to: '2026-12-31'),
    _site('Site C', status: 'UPCOMING', from: '2027-01-05'),
    _site('Site D', usable: false),
  ];

  for (final scale in [1.0, 2.0]) {
    testWidgets('lists each site with its dates and state at ${scale}x text', (tester) async {
      await _pump(tester, 'REQUIRED', sites, scale: scale);
      expect(find.text('Kochi\nYour branch'), findsOneWidget);
      expect(find.text('Until 31 Dec 2026'), findsOneWidget);
      expect(find.text('From 5 Jan 2027'), findsOneWidget);
      expect(find.text('Not started'), findsOneWidget);
      expect(find.text('Not available'), findsOneWidget);
      expect(find.textContaining('sign in at one site and sign out at another'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets('says when location is not checked', (tester) async {
    await _pump(tester, 'DISABLED', sites);
    expect(find.textContaining('not checked'), findsOneWidget);
    expect(find.textContaining('You need to be at'), findsNothing);
    expect(find.text('Not available'), findsNothing, reason: 'a site without a location stops nobody here');
  });

  testWidgets('no sites under a required check says to contact HR', (tester) async {
    await _pump(tester, 'REQUIRED', const []);
    expect(find.text('No sites assigned'), findsOneWidget);
    expect(find.textContaining('contact HR'), findsOneWidget);
  });

  testWidgets('a failed load can be retried', (tester) async {
    await _pump(tester, 'REQUIRED', sites, failing: true);
    expect(find.text("Couldn't load your sites"), findsOneWidget);
    expect(find.text('Try again'), findsOneWidget);
  });
}
