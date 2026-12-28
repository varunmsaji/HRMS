import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/features/attendance/data/attendance_repository.dart';
import 'package:hrms_mobile/features/home/presentation/employee_home_screen.dart';

class _Repo implements AttendanceRepository {
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Widget _host(_Repo repo, FaceEnrollmentStatus status, VoidCallback onChanged) => ProviderScope(
      overrides: [attendanceRepositoryProvider.overrideWithValue(repo)],
      child: MaterialApp(home: Scaffold(body: FaceSetupCard(status: status, onChanged: onChanged))),
    );

FaceEnrollmentStatus _status(Map<String, dynamic> json) => FaceEnrollmentStatus.fromJson(json);

void main() {
  test('status parses the server state and the company requirement', () {
    final s = _status({'profile': null, 'open_window': null, 'enrollment_state': 'NOT_ENROLLED', 'company_requires_enrollment': true});
    expect(s.enrollmentState, 'NOT_ENROLLED');
    expect(s.companyRequiresEnrollment, isTrue);
    expect(s.isEnrolled, isFalse);
    expect(s.canEnroll, isFalse);
    expect(_status({'profile': null, 'open_window': null}).companyRequiresEnrollment, isFalse); // older server
  });

  testWidgets('not open: says to ask HR and offers no button', (tester) async {
    for (final required in [true, false]) {
      final status = _status({'profile': null, 'open_window': null, 'company_requires_enrollment': required});
      await tester.pumpWidget(_host(_Repo(), status, () {}));
      expect(find.text('Face Attendance Setup'), findsOneWidget);
      expect(find.textContaining('Ask HR to open it'), findsOneWidget);
      expect(find.textContaining('Your company requires face enrollment'), required ? findsOneWidget : findsNothing);
      expect(find.byType(FilledButton), findsNothing);
    }
  });

  testWidgets('no tries left: the open window is not offered, HR has to open a new one', (tester) async {
    final status = _status({
      'profile': null,
      'open_window': {'expires_at': '2099-01-01T00:00:00Z'},
      'attempts_remaining': 0,
      'max_attempts': 5,
    });
    expect(status.outOfTries, isTrue);
    expect(status.canEnroll, isFalse);
    await tester.pumpWidget(_host(_Repo(), status, () {}));
    expect(find.textContaining('used all your tries'), findsOneWidget);
    expect(find.textContaining('Open until'), findsNothing);
    expect(find.byType(FilledButton), findsNothing);
  });

  test('worth showing on Home only when there is something to do or know', () {
    expect(_status({'profile': null, 'open_window': null}).worthShowing, isFalse);
    expect(_status({'profile': null, 'open_window': null, 'company_requires_enrollment': true}).worthShowing, isTrue);
    expect(_status({'profile': null, 'open_window': {'expires_at': '2099-01-01T00:00:00Z'}}).worthShowing, isTrue);
    expect(_status({'profile': {'status': 'REJECTED'}, 'open_window': null}).worthShowing, isTrue);
    expect(_status({'profile': {'status': 'PENDING_APPROVAL'}, 'open_window': null}).worthShowing, isTrue);
    expect(_status({'profile': {'status': 'ENROLLED'}, 'open_window': null, 'company_requires_enrollment': true}).worthShowing, isFalse);
  });

  testWidgets('pending approval: no action offered, never claims enrollment', (tester) async {
    final status = _status({
      'profile': {'status': 'PENDING_APPROVAL'},
      'open_window': null,
      'enrollment_state': 'PENDING_APPROVAL',
    });
    await tester.pumpWidget(_host(_Repo(), status, () {}));
    expect(find.text('Face enrollment submitted'), findsOneWidget);
    expect(find.text('Start Enrollment'), findsNothing);
  });

  testWidgets('rejected: shows HR note and says to ask HR, with no button of its own', (tester) async {
    final status = _status({
      'profile': {'status': 'REJECTED', 'review_note': 'Photo too dark'},
      'open_window': null,
    });
    await tester.pumpWidget(_host(_Repo(), status, () {}));
    expect(find.text('Photo too dark'), findsOneWidget, reason: 'the HR note is quoted on its own');
    expect(find.textContaining('Ask HR to open it again'), findsOneWidget);
    expect(find.byType(FilledButton), findsNothing);
  });

  testWidgets('rejected and opened again by HR: enrolling is offered', (tester) async {
    final status = _status({
      'profile': {'status': 'REJECTED', 'review_note': 'Photo too dark'},
      'open_window': {'expires_at': '2099-01-01T00:00:00Z'},
      'attempts_remaining': 5,
    });
    await tester.pumpWidget(_host(_Repo(), status, () {}));
    expect(find.text('Enroll again'), findsOneWidget);
    expect(find.textContaining('Open until'), findsOneWidget);
  });

  testWidgets('rejected with a reason: shows the matching tip', (tester) async {
    final status = _status({
      'profile': {'status': 'REJECTED', 'review_note': null, 'review_reason_code': 'FACE_COVERED'},
      'open_window': null,
    });
    await tester.pumpWidget(_host(_Repo(), status, () {}));
    expect(find.textContaining('Remove sunglasses'), findsOneWidget);
  });

  testWidgets('rejected as OTHER or without a reason: no tip', (tester) async {
    for (final code in ['OTHER', null]) {
      final status = _status({
        'profile': {'status': 'REJECTED', 'review_note': 'See HR', 'review_reason_code': code},
        'open_window': null,
      });
      await tester.pumpWidget(_host(_Repo(), status, () {}));
      expect(find.textContaining('Tip:'), findsNothing);
    }
  });

  testWidgets('window open: offers Start Enrollment and says until when', (tester) async {
    final status = _status({
      'profile': null,
      'open_window': {'expires_at': '2099-01-01T00:00:00Z'},
    });
    await tester.pumpWidget(_host(_Repo(), status, () {}));
    expect(find.text('Start Enrollment'), findsOneWidget);
    expect(find.textContaining('Open until'), findsOneWidget);
  });
}
