import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/api/envelope.dart';
import 'package:hrms_mobile/features/attendance/data/attendance_repository.dart';
import 'package:hrms_mobile/features/attendance/domain/face_enrollment_errors.dart';
import 'package:hrms_mobile/features/attendance/domain/face_reject_reasons.dart';

ApiError apiError(String code, {String? field, int status = 422}) => ApiError(
      status: status,
      code: code,
      message: 'server text for $code',
      details: field == null ? const [] : [ErrorDetail(field: field, code: code, message: 'detail')],
    );

void main() {
  group('describeEnrollmentFailure', () {
    test('angle mismatch names the on-screen photo, never the server field', () {
      final f = describeEnrollmentFailure(apiError('FACE_ENROLLMENT_ANGLE_MISMATCH', field: 'right'));
      expect(f.action, FaceEnrollmentAction.retakeAngle);
      expect(f.angle, 'right');
      expect(f.title, 'Retake the Side 2 photo');
      expect(f.message, contains('Side 2'));
      expect(f.message, isNot(contains("'right'")));
    });

    test('the same photo turned down twice in a row asks for all five again', () {
      final f = describeEnrollmentFailure(apiError('FACE_ENROLLMENT_ANGLE_MISMATCH', field: 'left'), previousFailedAngle: 'left');
      expect(f.action, FaceEnrollmentAction.retakeAll);
      expect(f.message, contains('Side 1'));
    });

    test('a different photo failing after a retake still offers a single retake', () {
      final f = describeEnrollmentFailure(apiError('FACE_ENROLLMENT_ANGLE_MISMATCH', field: 'up'), previousFailedAngle: 'left');
      expect(f.action, FaceEnrollmentAction.retakeAngle);
      expect(f.angle, 'up');
    });

    test('mismatch without a usable field falls back to retaking all', () {
      expect(describeEnrollmentFailure(apiError('FACE_ENROLLMENT_ANGLE_MISMATCH')).action, FaceEnrollmentAction.retakeAll);
      expect(describeEnrollmentFailure(apiError('FACE_ENROLLMENT_ANGLE_MISMATCH', field: 'photo')).action, FaceEnrollmentAction.retakeAll);
    });

    test('no face or several faces point at the front photo', () {
      for (final code in ['FACE_NOT_DETECTED', 'FACE_MULTIPLE_FACES']) {
        final f = describeEnrollmentFailure(apiError(code, field: 'photo'));
        expect(f.action, FaceEnrollmentAction.retakeAngle, reason: code);
        expect(f.angle, 'front', reason: code);
        expect(f.message, contains('Front'), reason: code);
      }
    });

    test('an unreadable image (reported against "photo") retakes all', () {
      expect(describeEnrollmentFailure(apiError('FACE_IMAGE_INVALID', field: 'photo')).action, FaceEnrollmentAction.retakeAll);
      final one = describeEnrollmentFailure(apiError('FACE_IMAGE_INVALID', field: 'down'));
      expect(one.action, FaceEnrollmentAction.retakeAngle);
      expect(one.angle, 'down');
    });

    test('out of tries, closed window and face attendance off send the person to HR', () {
      for (final code in ['FACE_ENROLLMENT_ATTEMPTS_EXCEEDED', 'FACE_ENROLLMENT_NOT_OPEN', 'FACE_VERIFICATION_UNAVAILABLE']) {
        expect(describeEnrollmentFailure(apiError(code, status: 409)).action, FaceEnrollmentAction.contactHr, reason: code);
      }
      expect(describeEnrollmentFailure(apiError('FACE_ENROLLMENT_ATTEMPTS_EXCEEDED', status: 429)).message, contains('Ask HR'));
    });

    test('an earlier submit that already went through counts as success', () {
      for (final code in ['FACE_PROFILE_PENDING_APPROVAL', 'FACE_PROFILE_ALREADY_ENROLLED']) {
        expect(describeEnrollmentFailure(apiError(code, status: 409)).action, FaceEnrollmentAction.done, reason: code);
      }
    });

    test('a timeout or a submit still in progress is confirmed with the server, not reported', () {
      expect(describeEnrollmentFailure(NetworkError.timeout(isWrite: true)).action, FaceEnrollmentAction.confirmWithServer);
      expect(describeEnrollmentFailure(apiError('FACE_ENROLLMENT_IN_PROGRESS', status: 409)).action, FaceEnrollmentAction.confirmWithServer);
    });

    test('service, network and rate-limit failures are retryable and do not blame the photos', () {
      final provider = describeEnrollmentFailure(apiError('FACE_PROVIDER_FAILED', status: 502));
      expect(provider.action, FaceEnrollmentAction.retry);
      expect(provider.message, contains('not a problem with your photos'));
      expect(describeEnrollmentFailure(NetworkError()).action, FaceEnrollmentAction.retry);
      expect(describeEnrollmentFailure(apiError('RATE_LIMITED', status: 429)).action, FaceEnrollmentAction.retry);
    });

    test('anything else keeps the server message', () {
      final f = describeEnrollmentFailure(apiError('SOMETHING_NEW', status: 400));
      expect(f.action, FaceEnrollmentAction.retry);
      expect(f.message, 'server text for SOMETHING_NEW');
      expect(describeEnrollmentFailure(StateError('x')).action, FaceEnrollmentAction.retry);
    });
  });

  group('judgeConfirmation', () {
    FaceEnrollmentStatus status(Map<String, dynamic> json) => FaceEnrollmentStatus.fromJson(json);

    test('pending or enrolled means the submit went through', () {
      expect(judgeConfirmation(status({'profile': {'status': 'PENDING_APPROVAL'}, 'open_window': null})), EnrollmentConfirmation.accepted);
      expect(judgeConfirmation(status({'profile': {'status': 'ENROLLED'}, 'open_window': null})), EnrollmentConfirmation.accepted);
      expect(judgeConfirmation(status({'profile': null, 'open_window': null, 'enrollment_state': 'PENDING_APPROVAL'})), EnrollmentConfirmation.accepted);
    });

    test('an open window with nothing saved is undecided', () {
      expect(
        judgeConfirmation(status({'profile': null, 'open_window': {'expires_at': '2099-01-01T00:00:00Z'}})),
        EnrollmentConfirmation.undecided,
      );
      expect(
        judgeConfirmation(status({'profile': {'status': 'REJECTED'}, 'open_window': {'expires_at': '2099-01-01T00:00:00Z'}})),
        EnrollmentConfirmation.undecided,
      );
    });

    test('no window and nothing saved means enrollment closed', () {
      expect(judgeConfirmation(status({'profile': null, 'open_window': null})), EnrollmentConfirmation.closed);
    });
  });

  test('facePhotoLabel maps every capture field', () {
    expect([for (final a in faceEnrollmentAngles) facePhotoLabel(a)], ['Front', 'Side 1', 'Side 2', 'Up', 'Down']);
  });

  group('tries left', () {
    test('read from a rejected submit\'s detail context', () {
      final error = ApiError(
        status: 422,
        code: 'FACE_ENROLLMENT_ANGLE_MISMATCH',
        message: 'x',
        details: [ErrorDetail(field: 'up', code: 'FACE_ENROLLMENT_ANGLE_MISMATCH', message: 'x', context: {'attempts_remaining': 2})],
      );
      expect(attemptsRemainingFrom(error), 2);
      expect(attemptsRemainingFrom(apiError('FACE_NOT_DETECTED', field: 'photo')), isNull, reason: 'older server');
      expect(attemptsRemainingFrom(StateError('x')), isNull);
    });

    test('worded for one and for several', () {
      expect(formatTriesLeft(3), 'You have 3 tries left');
      expect(formatTriesLeft(1), 'You have 1 try left');
      expect(formatTriesLeft(0, sentence: false), '0 tries left');
    });

    test('parsed from the enrollment status, null when absent', () {
      final s = FaceEnrollmentStatus.fromJson({
        'profile': null,
        'open_window': {'expires_at': '2099-01-01T00:00:00Z'},
        'attempts_remaining': 4,
        'max_attempts': 5,
      });
      expect((s.attemptsRemaining, s.maxAttempts), (4, 5));
      final old = FaceEnrollmentStatus.fromJson({'profile': null, 'open_window': null});
      expect((old.attemptsRemaining, old.maxAttempts), (null, null));
    });
  });

  group('reject reasons', () {
    test('every reason HR can pick except OTHER has an employee tip', () {
      for (final r in faceRejectReasons) {
        expect(faceRejectTip(r.code) != null, r.code != 'OTHER', reason: r.code);
      }
      expect(faceRejectTip(null), isNull);
      expect(faceRejectTip('SOMETHING_NEW'), isNull, reason: 'a newer server code is ignored');
    });

    test('codes match the server FaceRejectReason', () {
      expect(faceRejectReasons.map((r) => r.code).toSet(), {'BLURRY', 'POOR_LIGHT', 'NOT_SAME_PERSON', 'FACE_COVERED', 'OTHER'});
    });

    test('parsed from the status profile', () {
      final s = FaceEnrollmentStatus.fromJson({
        'profile': {'status': 'REJECTED', 'review_reason_code': 'BLURRY'},
        'open_window': null,
      });
      expect(s.reviewReasonCode, 'BLURRY');
    });
  });
}
