import '../../../core/time.dart';

/// HR's lists of people whose face enrollment is not finished, mirroring
/// `apps/web/src/components/attendance/face-enrollment-roster.tsx`.
enum FaceRosterView {
  pendingApproval('PENDING_APPROVAL', 'Waiting for approval', 'No photos are waiting for approval', 'People appear here once they have sent their face photos.'),
  needsOpening('NEEDS_OPENING', 'Waiting for HR to open', 'Nobody is waiting for HR', 'Everyone has enrolled, is waiting for approval, or can enroll now.'),
  open('OPEN', 'Open, not done yet', 'Nobody has an open enrollment', 'People appear here while they can enroll and have not done it yet.');

  const FaceRosterView(this.code, this.label, this.emptyTitle, this.emptyMessage);

  /// The API's `view` value.
  final String code;
  final String label;
  final String emptyTitle;
  final String emptyMessage;
}

/// One row of `GET /attendance/face-enrollment/roster`.
class FaceRosterEntry {
  const FaceRosterEntry({
    required this.employeeId,
    required this.employeeCode,
    required this.employeeName,
    required this.enrollmentState,
    required this.hasLogin,
    this.windowExpiresAt,
    this.triesUsedUp = false,
    this.submittedAt,
  });

  factory FaceRosterEntry.fromJson(Map<String, dynamic> json) => FaceRosterEntry(
        employeeId: json['employee_id'] as String,
        employeeCode: json['employee_code'] as String,
        employeeName: json['employee_name'] as String,
        enrollmentState: json['enrollment_state'] as String,
        hasLogin: json['has_login'] as bool,
        windowExpiresAt: json['window_expires_at'] as String?,
        triesUsedUp: (json['tries_used_up'] as bool?) ?? false,
        submittedAt: json['submitted_at'] as String?,
      );

  final String employeeId;
  final String employeeCode;
  final String employeeName;
  final String enrollmentState;

  /// False until they set up their login; nobody can enroll without one.
  final bool hasLogin;

  /// When the current window closes, or when the last one lapsed.
  final String? windowExpiresAt;
  final bool triesUsedUp;

  /// When the photos waiting for approval were sent; null in the other lists.
  final String? submittedAt;
}

/// Why this person is on the list, in a few words.
({String label, String detail}) faceRosterSituation(FaceRosterEntry entry, String zone) {
  if (entry.enrollmentState == 'PENDING_APPROVAL') {
    return (label: 'Waiting for approval', detail: 'Photos sent ${formatDateTime(entry.submittedAt, zone)}');
  }
  final when = formatDateTime(entry.windowExpiresAt, zone);
  if (entry.enrollmentState == 'ENROLLMENT_AVAILABLE') return (label: 'Open', detail: 'Closes $when');
  if (!entry.hasLogin) return (label: 'No login yet', detail: 'They cannot enroll until they set up their login.');
  if (entry.triesUsedUp) return (label: 'No tries left', detail: 'They used every try before it closed.');
  if (entry.windowExpiresAt != null) return (label: 'Expired', detail: 'Closed $when');
  if (entry.enrollmentState == 'REJECTED') return (label: 'Rejected', detail: 'Their photos were not approved.');
  if (entry.enrollmentState == 'REVOKED') return (label: 'Revoked', detail: 'Their face record was removed.');
  return (label: 'Not opened', detail: 'Not open now.');
}

/// The answer of `POST /attendance/face-enrollment/windows`, person by person.
class FaceBulkOpenResult {
  const FaceBulkOpenResult({required this.opened, required this.notEmailed, required this.refused});

  factory FaceBulkOpenResult.fromJson(Map<String, dynamic> json) {
    final results = (json['results'] as List).cast<Map<String, dynamic>>();
    return FaceBulkOpenResult(
      opened: json['opened'] as int,
      notEmailed: results.where((r) => r['opened'] == true && r['notification_status'] != 'QUEUED').length,
      refused: [
        for (final r in results)
          if (r['opened'] != true) (employeeId: r['employee_id'] as String, message: (r['message'] as String?) ?? 'Could not be opened.'),
      ],
    );
  }

  final int opened;

  /// Opened, but no email went out: HR has to tell them.
  final int notEmailed;
  final List<({String employeeId, String message})> refused;
}
