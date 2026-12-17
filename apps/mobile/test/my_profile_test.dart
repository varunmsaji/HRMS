import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/features/profile/data/employee_repository.dart';
import 'package:hrms_mobile/features/profile/presentation/my_profile_view.dart';
import 'package:hrms_mobile/features/profile/presentation/profile_screen.dart';

import 'support/fake_auth.dart';

/// My Profile (spec S21): identity, work, personal, contact, emergency contact, a way into the
/// full record, and Sign out; every empty value left out.
Map<String, dynamic> _full() => {
      'id': 'e-1', 'employee_code': 'EMP001', 'first_name': 'Asha', 'middle_name': 'K', 'last_name': 'Rao', 'display_name': 'Asha Rao',
      'date_of_birth': '1990-11-20', 'gender': 'FEMALE', 'blood_group': 'B+',
      'personal_email': 'asha@example.com', 'personal_mobile': '+91 98450 12345',
      'present_address_line1': '14, 2nd Cross', 'present_city': 'Bengaluru', 'present_state_code': 'KA', 'present_pincode': '560038',
      'emergency_contact_name': 'Kiran Rao', 'emergency_contact_relationship': 'Spouse', 'emergency_contact_phone': '+91 98450 54321',
      'status': 'ACTIVE', 'is_active': true, 'version': 1,
    };

Map<String, dynamic> _bare() => {'id': 'e-1', 'employee_code': 'EMP001', 'first_name': 'Asha', 'last_name': 'Rao', 'status': 'PROBATION', 'is_active': true, 'version': 1};

class _Employees implements EmployeeRepository {
  _Employees(this.json, {this.workFails = false});
  final Map<String, dynamic> json;
  final bool workFails;

  @override
  Future<Employee> getEmployee(String id) async => Employee.fromJson(json);

  @override
  Future<EmployeeWorkSummary> workSummary(String id) async {
    if (workFails) throw ApiError(status: 403, code: 'FORBIDDEN', message: 'no');
    return EmployeeWorkSummary(
      employment: {'joining_date': '2024-04-01', 'probation_end_date': '2024-10-01', 'pay_basis': 'MONTHLY', 'status': 'ACTIVE'},
      assignment: {'work_location_type': 'WFH'},
      company: 'Acme Pvt Ltd',
      department: 'Finance',
      designation: 'Accountant',
      branch: 'Pune',
      shift: 'General',
      manager: (id: 'm-1', name: 'Meera Shah'),
    );
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

final _now = DateTime.utc(2026, 11, 18, 6);

Future<void> _pumpView(WidgetTester tester, _Employees repo, {VoidCallback? onOpenRecords, VoidCallback? onSignOut}) async {
  tester.view.physicalSize = const Size(400, 3000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    overrides: [employeeRepositoryProvider.overrideWithValue(repo), fakeAuth(const [], employeeId: 'e-1')],
    child: MaterialApp(
      home: Scaffold(
        body: MyProfileView(employee: Employee.fromJson(repo.json), onOpenRecords: onOpenRecords ?? () {}, onSignOut: onSignOut ?? () {}, now: _now),
      ),
    ),
  ));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('a full record shows identity, work, personal, contact and emergency contact', (tester) async {
    await _pumpView(tester, _Employees(_full()));
    expect(find.text('Asha Rao'), findsOneWidget);
    expect(find.text('Accountant · Finance'), findsOneWidget);
    expect(find.text('Employee ID EMP001'), findsOneWidget);
    expect(find.text('Active'), findsOneWidget);
    for (final v in ['Meera Shah', 'General', 'Pune', 'Work from home', '1 Apr 2024', '2 yrs 7 mos', 'Monthly salaried']) {
      expect(find.text(v), findsOneWidget, reason: v);
    }
    expect(find.text('Asha K Rao'), findsOneWidget, reason: 'legal name differs from the shown name');
    expect(find.text('20 Nov 1990 · 35 yrs'), findsOneWidget, reason: 'a readable date, not ISO');
    expect(find.text('Female'), findsOneWidget, reason: 'a stored code reads as a word');
    expect(find.text('B+'), findsOneWidget);
    expect(find.text('14, 2nd Cross\nBengaluru, KA\n560038'), findsOneWidget, reason: 'address is one paragraph');
    expect(find.text('Kiran Rao'), findsOneWidget);
    expect(find.text('Spouse · +91 98450 54321'), findsOneWidget);
  });

  testWidgets('an active employee is not shown a past probation date', (tester) async {
    await _pumpView(tester, _Employees(_full()));
    expect(find.text('Probation ends'), findsNothing);
  });

  testWidgets('empty values and empty sections are left out, never "Not set"', (tester) async {
    await _pumpView(tester, _Employees(_bare()));
    expect(find.text('Not set'), findsNothing);
    expect(find.byKey(const Key('my-profile-personal')), findsNothing);
    expect(find.byKey(const Key('my-profile-contact')), findsNothing);
    expect(find.byKey(const Key('my-profile-emergency')), findsNothing);
    expect(find.text('Gender'), findsNothing);
    expect(find.text('On probation'), findsOneWidget);
    expect(find.text('Probation ends'), findsOneWidget, reason: 'still on probation');
    expect(find.byKey(const Key('my-profile-hr-note')), findsOneWidget);
  });

  testWidgets('if work information cannot be read the Work section is left out quietly', (tester) async {
    await _pumpView(tester, _Employees(_full(), workFails: true));
    expect(find.byKey(const Key('my-profile-work')), findsNothing);
    expect(find.text('WORK'), findsNothing);
    expect(find.byKey(const Key('my-profile-personal')), findsOneWidget);
  });

  testWidgets('Employment records and Sign out call through', (tester) async {
    var opened = 0;
    var signedOut = 0;
    await _pumpView(tester, _Employees(_full()), onOpenRecords: () => opened++, onSignOut: () => signedOut++);
    await tester.tap(find.byKey(const Key('my-profile-records')));
    await tester.tap(find.byKey(const Key('my-profile-sign-out')));
    expect((opened, signedOut), (1, 1));
  });

  testWidgets('My Profile: Sign out asks first, and Cancel keeps the session', (tester) async {
    tester.view.physicalSize = const Size(400, 3000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(ProviderScope(
      overrides: [employeeRepositoryProvider.overrideWithValue(_Employees(_full())), fakeAuth(const [], employeeId: 'e-1')],
      child: const MaterialApp(home: ProfileScreen()),
    ));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('my-profile')), findsOneWidget);
    await tester.tap(find.byKey(const Key('my-profile-sign-out')));
    await tester.pumpAndSettle();
    expect(find.text('Sign out?'), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(find.text('Sign out?'), findsNothing);
    expect(find.byKey(const Key('my-profile')), findsOneWidget);
  });
}
