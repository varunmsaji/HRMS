import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/features/employees/presentation/employee_route_screen.dart';
import 'package:hrms_mobile/features/profile/data/employee_repository.dart';
import 'package:hrms_mobile/features/profile/presentation/profile_screen.dart' show employeeRepositoryProvider;

class _Repo implements EmployeeRepository {
  _Repo(this.status);
  final int status;
  final asked = <String>[];

  @override
  Future<Employee> getEmployee(String employeeId) async {
    asked.add(employeeId);
    throw ApiError(status: status, code: 'X', message: 'No answer');
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Future<void> _pump(WidgetTester tester, _Repo repo) async {
  await tester.pumpWidget(ProviderScope(
    overrides: [employeeRepositoryProvider.overrideWithValue(repo)],
    child: const MaterialApp(home: EmployeeRouteScreen(employeeId: 'e-9')),
  ));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('someone the viewer may not read is reported as not found', (tester) async {
    final repo = _Repo(403);
    await _pump(tester, repo);
    expect(repo.asked, ['e-9']);
    expect(find.text('Not found'), findsOneWidget);
    expect(find.text('Try again'), findsNothing);
  });

  testWidgets('a failed load can be tried again', (tester) async {
    final repo = _Repo(503);
    await _pump(tester, repo);
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(repo.asked, ['e-9', 'e-9']);
  });
}
