/// What the enrollment screen should say and offer after a submit did not end in a plain success.
///
/// Pure (no widgets, no I/O), so every server outcome is unit-tested. The server checks the turned
/// photos against the front one in order (left, right, up, down) and stops at the first that does
/// not match, so a mismatch on one photo can really mean the *front* photo is the poor one. The
/// first mismatch therefore offers to retake just that photo; the same photo failing again steers
/// the person to retake all five, because every rejected submit uses up one of the limited tries.
library;

import '../../../core/api/api_error.dart';
import '../data/attendance_repository.dart' show FaceEnrollmentStatus;
import 'face_pose_tracker.dart';

enum FaceEnrollmentAction {
  /// Retake only [FaceEnrollmentFailure.angle], then submit again.
  retakeAngle,

  /// Retake all five photos.
  retakeAll,

  /// The photos are fine; something else failed. Submitting again is safe.
  retry,

  /// Nothing the person can do in the app: HR has to open enrollment again (or turn it on).
  contactHr,

  /// The outcome is unknown (no answer in time, or the server is still working on an earlier
  /// submit). Ask the server for the enrollment status instead of reporting a failure.
  confirmWithServer,

  /// The enrollment is already saved (an earlier submit went through). Treat as success.
  done,
}

class FaceEnrollmentFailure {
  const FaceEnrollmentFailure({required this.title, required this.message, required this.action, this.angle});

  final String title;
  final String message;
  final FaceEnrollmentAction action;

  /// The capture field ("front", "left"...) to retake, for [FaceEnrollmentAction.retakeAngle].
  final String? angle;
}

/// The on-screen name of a capture field ("left" -> "Side 1"). The server's field names are
/// capture-order labels, not directions, so they are never shown.
String facePhotoLabel(String angle) {
  for (final step in facePoseSteps) {
    if (step.angle == angle) return step.label;
  }
  return angle;
}

bool _isAngle(String? field) => field != null && facePoseSteps.any((s) => s.angle == field);

String? _detailField(ApiError error) {
  for (final detail in error.details) {
    if (detail.field != null) return detail.field;
  }
  return null;
}

/// [previousFailedAngle] is the photo the last rejected submit pointed at, if any.
FaceEnrollmentFailure describeEnrollmentFailure(Object error, {String? previousFailedAngle}) {
  if (error is! ApiError) {
    return const FaceEnrollmentFailure(
      title: 'Something went wrong',
      message: 'Your photos were not sent. Please try again.',
      action: FaceEnrollmentAction.retry,
    );
  }
  switch (error.code) {
    case 'FACE_ENROLLMENT_ANGLE_MISMATCH':
    case 'FACE_NOT_DETECTED':
    case 'FACE_MULTIPLE_FACES':
      final field = error.code == 'FACE_ENROLLMENT_ANGLE_MISMATCH' ? _detailField(error) : 'front';
      if (!_isAngle(field)) return _retakeAll('One of the photos could not be used.');
      if (field == previousFailedAngle) {
        return _retakeAll(
          'The ${facePhotoLabel(field!)} photo was turned down again. The problem may be another photo, so take all five again.',
        );
      }
      final label = facePhotoLabel(field!);
      final message = switch (error.code) {
        'FACE_NOT_DETECTED' => 'Your face could not be found in the $label photo. Retake it facing the camera in good light.',
        'FACE_MULTIPLE_FACES' => 'More than one face was in the $label photo. Retake it with only you in view.',
        _ => 'The $label photo did not clearly match the others. Retake it: turn only part of the way and keep good light on your face.',
      };
      return FaceEnrollmentFailure(title: 'Retake the $label photo', message: message, action: FaceEnrollmentAction.retakeAngle, angle: field);
    case 'FACE_IMAGE_INVALID':
      // Enrollment reports these against "photo", not a capture field.
      final field = _detailField(error);
      if (_isAngle(field)) {
        final label = facePhotoLabel(field!);
        return FaceEnrollmentFailure(
          title: 'Retake the $label photo',
          message: 'The $label photo could not be read. Please retake it.',
          action: FaceEnrollmentAction.retakeAngle,
          angle: field,
        );
      }
      return _retakeAll('One of the photos could not be read.');
    case 'FACE_ENROLLMENT_ATTEMPTS_EXCEEDED':
      return const FaceEnrollmentFailure(
        title: 'No tries left',
        message: "You've used all your tries for this enrollment. Ask HR to open it again.",
        action: FaceEnrollmentAction.contactHr,
      );
    case 'FACE_ENROLLMENT_NOT_OPEN':
      return const FaceEnrollmentFailure(
        title: 'Enrollment is closed',
        message: 'Face enrollment is no longer open for you. It may have expired or been closed. Ask HR to open it again.',
        action: FaceEnrollmentAction.contactHr,
      );
    case 'FACE_VERIFICATION_UNAVAILABLE':
      return const FaceEnrollmentFailure(
        title: 'Face attendance is not available',
        message: 'Face attendance is not switched on for your company right now. Please contact HR.',
        action: FaceEnrollmentAction.contactHr,
      );
    case 'FACE_PROFILE_PENDING_APPROVAL':
    case 'FACE_PROFILE_ALREADY_ENROLLED':
      return const FaceEnrollmentFailure(
        title: 'Already submitted',
        message: 'Your photos were already received.',
        action: FaceEnrollmentAction.done,
      );
    case 'FACE_ENROLLMENT_IN_PROGRESS':
    case 'REQUEST_TIMEOUT':
      return const FaceEnrollmentFailure(
        title: 'Still checking',
        message: 'Still checking your photos…',
        action: FaceEnrollmentAction.confirmWithServer,
      );
    case 'RATE_LIMITED':
      return const FaceEnrollmentFailure(
        title: 'Too many tries',
        message: 'Too many tries in a short time. Wait a minute, then tap Submit again.',
        action: FaceEnrollmentAction.retry,
      );
    case 'FACE_PROVIDER_FAILED':
      return const FaceEnrollmentFailure(
        title: 'Could not check your photos',
        message: 'The face check service did not respond. This was not a problem with your photos. Please try again in a moment.',
        action: FaceEnrollmentAction.retry,
      );
    case 'NETWORK_ERROR':
      return const FaceEnrollmentFailure(
        title: 'No connection',
        message: 'Could not reach the server. Check your connection, then tap Submit again.',
        action: FaceEnrollmentAction.retry,
      );
  }
  return FaceEnrollmentFailure(title: 'Could not submit', message: describeApiError(error), action: FaceEnrollmentAction.retry);
}

FaceEnrollmentFailure _retakeAll(String reason) => FaceEnrollmentFailure(
      title: 'Retake your photos',
      message: '$reason Please take all five photos again.',
      action: FaceEnrollmentAction.retakeAll,
    );

/// How many tries the enrollment window has left, when a rejected submit says so (the server
/// adds it to the error details' context). Null when it does not.
int? attemptsRemainingFrom(Object error) {
  if (error is! ApiError) return null;
  for (final detail in error.details) {
    final value = detail.context?['attempts_remaining'];
    if (value is num) return value.toInt();
  }
  return null;
}

/// "You have 3 tries left" / "1 try left".
String formatTriesLeft(int remaining, {bool sentence = true}) {
  final tries = remaining == 1 ? '1 try' : '$remaining tries';
  return sentence ? 'You have $tries left' : '$tries left';
}

/// What the enrollment status says about a submit whose outcome was unknown.
enum EnrollmentConfirmation {
  /// The submit went through: the profile is waiting for HR (or already on).
  accepted,

  /// The window is still open and nothing is saved yet. Either the submit is still being checked
  /// or it failed: keep asking for a while, then let the person submit again.
  undecided,

  /// No open window and nothing saved: enrollment was closed or expired meanwhile.
  closed,
}

EnrollmentConfirmation judgeConfirmation(FaceEnrollmentStatus status) {
  final state = status.enrollmentState;
  if (status.isPendingApproval || status.isEnrolled || state == 'PENDING_APPROVAL' || state == 'ENROLLED') {
    return EnrollmentConfirmation.accepted;
  }
  if (status.canEnroll) return EnrollmentConfirmation.undecided;
  return EnrollmentConfirmation.closed;
}

/// Shown when the status never settled within the confirmation period.
const unconfirmedSubmitFailure = FaceEnrollmentFailure(
  title: "Couldn't confirm",
  message: "We couldn't confirm that your photos were saved. Tap Submit to check again. If they were already received, this won't use up a try.",
  action: FaceEnrollmentAction.retry,
);

/// Shown when enrollment closed while the outcome was being confirmed.
const closedDuringSubmitFailure = FaceEnrollmentFailure(
  title: 'Enrollment is closed',
  message: 'Your photos were not saved and face enrollment is no longer open. Ask HR to open it again.',
  action: FaceEnrollmentAction.contactHr,
);
