import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/api/envelope.dart';
import 'package:hrms_mobile/features/attendance/data/attendance_repository.dart';
import 'package:hrms_mobile/features/attendance/domain/face_pose_tracker.dart';
import 'package:hrms_mobile/features/attendance/presentation/face_enrollment_screen.dart';
import 'package:hrms_mobile/features/attendance/presentation/face_enrollment_widgets.dart';
import 'package:hrms_mobile/features/home/presentation/employee_home_screen.dart';

final _png = base64Decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==');
Map<String, Uint8List> _photos() => {for (final a in faceEnrollmentAngles) a: Uint8List.fromList(_png)};

final _openWindow = FaceEnrollmentStatus.fromJson({
  'profile': null,
  'open_window': {'expires_at': '2099-01-01T00:00:00Z'},
});
final _pending = FaceEnrollmentStatus.fromJson({'profile': {'status': 'PENDING_APPROVAL'}, 'open_window': null});

ApiError _mismatch(String angle) => ApiError(
      status: 422,
      code: 'FACE_ENROLLMENT_ANGLE_MISMATCH',
      message: "The '$angle' photo did not clearly show the same face.",
      details: [ErrorDetail(field: angle, code: 'FACE_ENROLLMENT_ANGLE_MISMATCH', message: 'x')],
    );

class _Repo implements AttendanceRepository {
  _Repo(this.submitResults);

  /// One per submit: an error to throw, or null for success.
  final List<Object?> submitResults;
  FaceEnrollmentStatus status = _openWindow;
  int submits = 0;
  int statusReads = 0;

  @override
  Future<void> submitFaceEnrollment({required Map<String, List<int>> photos, required bool consentConfirmed}) async {
    expect(photos.keys.toSet(), faceEnrollmentAngles.toSet(), reason: 'all five photos go in one submit');
    expect(consentConfirmed, isTrue);
    final result = submitResults[submits++];
    if (result != null) throw result;
  }

  @override
  Future<FaceEnrollmentStatus> getMyFaceEnrollment() async {
    statusReads++;
    return status;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

/// Opens the screen from a launcher page and records what it popped with.
class _Launcher extends StatefulWidget {
  const _Launcher({required this.screen});
  final Widget screen;

  @override
  State<_Launcher> createState() => _LauncherState();
}

class _LauncherState extends State<_Launcher> {
  Object? popped = 'not popped';

  @override
  Widget build(BuildContext context) => Scaffold(
        body: Center(
          child: TextButton(
            onPressed: () async {
              final result = await Navigator.of(context).push<bool>(MaterialPageRoute(builder: (_) => widget.screen));
              setState(() => popped = result);
            },
            child: Text('open ($popped)'),
          ),
        ),
      );
}

Future<void> _open(WidgetTester tester, _Repo repo, {bool withPhotos = true}) async {
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    overrides: [attendanceRepositoryProvider.overrideWithValue(repo)],
    child: MaterialApp(
      home: _Launcher(
        screen: FaceEnrollmentScreen(
          debugInitialPhotos: withPhotos ? _photos() : null,
          confirmPollInterval: const Duration(seconds: 1),
          confirmTimeout: const Duration(seconds: 4),
        ),
      ),
    ),
  ));
  await tester.tap(find.textContaining('open'));
  await tester.pumpAndSettle();
}

/// The review page is a lazy list taller than the test screen: scroll a button into view first.
Future<void> _tapButton(WidgetTester tester, String label) async {
  await tester.scrollUntilVisible(find.text(label), 200, scrollable: find.byType(Scrollable).first);
  await tester.ensureVisible(find.text(label));
  await tester.pumpAndSettle();
  await tester.tap(find.text(label));
}

Future<void> _submit(WidgetTester tester) async {
  await _tapButton(tester, 'Submit for HR approval');
  await tester.pump();
  await tester.pump();
}

void main() {
  FaceEnrollmentStatus openWindow(List<String>? recipients) => FaceEnrollmentStatus.fromJson({
        'profile': null,
        'open_window': {'expires_at': '2099-01-01T00:00:00Z'},
        if (recipients != null) 'photo_recipients': recipients,
      });

  for (final (recipients, where, consent) in [
    (['Microsoft Azure'], 'sent to Microsoft Azure, an outside company', 'being sent to Microsoft Azure.'),
    (<String>[], 'not sent to an outside company', 'used to verify my attendance.'),
    (null, 'may be sent to an outside face-checking company', 'being sent to an outside face-checking company.'),
  ]) {
    testWidgets('the consent page names who gets the photos: $recipients', (tester) async {
      await _open(tester, _Repo(const [])..status = openWindow(recipients), withPhotos: false);
      await tester.scrollUntilVisible(find.textContaining(where), 200, scrollable: find.byType(Scrollable).first);
      await tester.scrollUntilVisible(find.text('Start'), 200, scrollable: find.byType(Scrollable).first);
      expect(find.textContaining(consent), findsOneWidget);
    });
  }

  testWidgets('says that photos go to Face++, and cannot start until the employee agrees', (tester) async {
    await _open(tester, _Repo(const [])..status = openWindow(['Face++']), withPhotos: false);
    await tester.scrollUntilVisible(find.textContaining('sent to Face++, an outside company'), 200, scrollable: find.byType(Scrollable).first);
    await tester.scrollUntilVisible(find.text('Start'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.textContaining('my face photos being sent to Face++'), findsOneWidget);

    FilledButton start() => tester.widget<FilledButton>(find.ancestor(of: find.text('Start'), matching: find.bySubtype<FilledButton>()));
    expect(start().onPressed, isNull);
    await tester.ensureVisible(find.byType(Checkbox));
    await tester.tap(find.byType(Checkbox));
    await tester.pump();
    expect(start().onPressed, isNotNull);
  });

  testWidgets('review shows all five photos, each with its own Retake button', (tester) async {
    final semantics = tester.ensureSemantics();
    await _open(tester, _Repo([null]));
    expect(find.text('Check your photos'), findsOneWidget);
    for (final label in ['Front', 'Side 1', 'Side 2', 'Up', 'Down']) {
      expect(find.text(label), findsOneWidget);
    }
    expect(find.text('Retake'), findsNWidgets(5));
    expect(find.bySemanticsLabel('Retake Side 2 photo'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Retake all photos'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.text('Retake all photos'), findsOneWidget);
    semantics.dispose();
  });

  testWidgets('a turned-down photo is outlined with the reason, using its on-screen name', (tester) async {
    final repo = _Repo([_mismatch('right')]);
    await _open(tester, repo);
    await _submit(tester);
    await tester.pumpAndSettle();

    final grid = tester.widget<FaceEnrollmentReviewGrid>(find.byType(FaceEnrollmentReviewGrid));
    expect(grid.highlightAngle, 'right');
    expect(find.textContaining('The Side 2 photo did not clearly match'), findsOneWidget);
    expect(find.textContaining("'right'"), findsNothing);
    // Still possible to submit again or retake.
    expect(grid.onRetake, isNotNull);
    await tester.scrollUntilVisible(find.text('Submit for HR approval'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.text('Submit for HR approval'), findsOneWidget);
  });

  testWidgets('the same photo turned down twice asks to retake all five', (tester) async {
    final repo = _Repo([_mismatch('left'), _mismatch('left')]);
    await _open(tester, repo);
    await _submit(tester);
    await tester.pumpAndSettle();
    await _submit(tester);
    await tester.pumpAndSettle();

    final grid = tester.widget<FaceEnrollmentReviewGrid>(find.byType(FaceEnrollmentReviewGrid));
    expect(grid.highlightAngle, isNull);
    expect(find.text('Retake your photos'), findsOneWidget);
    expect(find.textContaining('take all five photos again'), findsOneWidget);
  });

  testWidgets('a timed-out submit is confirmed with the server and ends in success', (tester) async {
    final repo = _Repo([NetworkError.timeout(isWrite: true)]);
    await _open(tester, repo);
    final readsBefore = repo.statusReads;
    await _submit(tester);
    expect(find.text('Still checking your photos…'), findsOneWidget);
    expect(find.textContaining('may or may not'), findsNothing, reason: 'no failure shown');

    await tester.pump(const Duration(seconds: 1)); // first poll: still undecided
    expect(find.text('Still checking your photos…'), findsOneWidget);
    repo.status = _pending;
    await tester.pump(const Duration(seconds: 1)); // second poll: accepted
    await tester.pumpAndSettle();

    expect(repo.statusReads - readsBefore, 2);
    expect(repo.submits, 1, reason: 'never submits again by itself');
    expect(find.text('open (true)'), findsOneWidget);
  });

  testWidgets('a submit that cannot be confirmed lets the person submit again', (tester) async {
    final repo = _Repo([NetworkError.timeout(isWrite: true), null]);
    await _open(tester, repo);
    await _submit(tester);
    await tester.pump(const Duration(seconds: 5));
    await tester.pumpAndSettle();

    expect(find.text("Couldn't confirm"), findsOneWidget);
    expect(repo.submits, 1);
    await _submit(tester);
    await tester.pumpAndSettle();
    expect(find.text('open (true)'), findsOneWidget);
  });

  testWidgets('a submit already received earlier counts as success', (tester) async {
    final repo = _Repo([ApiError(status: 409, code: 'FACE_PROFILE_PENDING_APPROVAL', message: 'x')]);
    await _open(tester, repo);
    await _submit(tester);
    await tester.pumpAndSettle();
    expect(find.text('open (true)'), findsOneWidget);
  });

  testWidgets('out of tries: explains, offers only Close', (tester) async {
    final repo = _Repo([ApiError(status: 429, code: 'FACE_ENROLLMENT_ATTEMPTS_EXCEEDED', message: 'x')]);
    await _open(tester, repo);
    await _submit(tester);
    await tester.pumpAndSettle();

    expect(find.text('No tries left'), findsOneWidget);
    expect(tester.widget<FaceEnrollmentReviewGrid>(find.byType(FaceEnrollmentReviewGrid)).onRetake, isNull);
    await tester.scrollUntilVisible(find.text('Close'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.text('Submit for HR approval'), findsNothing);
    expect(find.text('Retake all photos'), findsNothing);
    await _tapButton(tester, 'Close');
    await tester.pumpAndSettle();
    expect(find.text('open (false)'), findsOneWidget);
  });

  testWidgets('shows the tries left and updates it after a turned-down submit', (tester) async {
    final repo = _Repo([
      ApiError(
        status: 422,
        code: 'FACE_ENROLLMENT_ANGLE_MISMATCH',
        message: 'x',
        details: [ErrorDetail(field: 'right', code: 'FACE_ENROLLMENT_ANGLE_MISMATCH', message: 'x', context: {'attempts_remaining': 2})],
      ),
    ])
      ..status = FaceEnrollmentStatus.fromJson({
        'profile': null,
        'open_window': {'expires_at': '2099-01-01T00:00:00Z'},
        'attempts_remaining': 3,
        'max_attempts': 5,
      });
    await _open(tester, repo);
    await tester.scrollUntilVisible(find.textContaining('tries left'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.textContaining('You have 3 tries left'), findsOneWidget);

    await _submit(tester);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.textContaining('tries left'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.textContaining('You have 2 tries left'), findsOneWidget);
  });

  testWidgets('no tries line against an older server', (tester) async {
    await _open(tester, _Repo([null]));
    await tester.scrollUntilVisible(find.text('Retake all photos'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.textContaining('tries left'), findsNothing);
  });

  testWidgets('a step chip shows its photo with a tick once taken, and carries the landing key', (tester) async {
    final key = GlobalKey();
    Widget chip({required bool active, Uint8List? photo}) => MaterialApp(
          home: Scaffold(body: Center(child: FaceStepChip(step: facePoseSteps.first, active: active, photo: photo, circleKey: key))),
        );
    await tester.pumpWidget(chip(active: true));
    expect(find.byIcon(Icons.check), findsNothing);
    expect(key.currentContext, isNotNull, reason: 'the flying photo needs the circle to aim at');
    expect(tester.getSize(find.byKey(key)), const Size(48, 48));

    // While the photo is still flying, the chip is the current one and shows no photo yet.
    await tester.pumpWidget(chip(active: false, photo: Uint8List.fromList(_png)));
    await tester.pumpAndSettle();
    expect(find.byIcon(Icons.check), findsOneWidget);
    expect(find.byType(Image), findsOneWidget);
  });

  test('the submit wait shows timed stages, never a percentage', () {
    expect(faceSubmitStageText(Duration.zero, confirming: false), 'Uploading photos…');
    expect(faceSubmitStageText(const Duration(seconds: 10), confirming: false), contains("it's you"));
    expect(faceSubmitStageText(const Duration(seconds: 60), confirming: false), contains('Saving'));
    expect(faceSubmitStageText(Duration.zero, confirming: true), 'Still checking your photos…');
  });

  test('trouble tips lead with what keeps going wrong', () {
    final tips = faceStepTips('right', mostCommonHint: 'Turn to the other side');
    expect(tips.first, 'Most often: Turn to the other side.');
    expect(faceStepTips('front').first, contains('eye level'));
  });

  testWidgets('Home card shows how long enrollment stays open', (tester) async {
    final status = FaceEnrollmentStatus.fromJson({
      'profile': null,
      'open_window': {'expires_at': DateTime.now().add(const Duration(days: 1)).toUtc().toIso8601String()},
    });
    await tester.pumpWidget(ProviderScope(
      overrides: [attendanceRepositoryProvider.overrideWithValue(_Repo([]))],
      child: MaterialApp(home: Scaffold(body: FaceSetupCard(status: status, onChanged: () {}))),
    ));
    expect(find.textContaining('Open until tomorrow at'), findsOneWidget);
  });
}
