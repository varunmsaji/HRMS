import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/api_error.dart';
import '../../../core/auth/permissions.dart';
import '../../../core/forms/form_spec.dart';
import '../../../core/forms/spec_form_screen.dart';
import '../../../core/providers.dart';
import '../../../core/time.dart';
import '../../auth/state/auth_controller.dart';
import '../data/attendance_repository.dart';
import '../domain/punch_change.dart';

enum PunchChangeOutcome {
  changed('Punch changed.'),
  sentForApproval('Change sent for approval. The punch stays as it was until it is approved.'),
  approvalFailed('Change saved but not approved. It is waiting in Attendance Corrections.');

  const PunchChangeOutcome(this.message);
  final String message;
}

/// HR changes the time of a wrong [punch] on [day]. Raises a `WRONG_PUNCH` correction for the
/// employee and, when this user may give the remaining approval, approves it at once. Null when
/// the form was closed without saving. [dayPunches] are the punches the day owns.
Future<PunchChangeOutcome?> openPunchChange(BuildContext context, WidgetRef ref, {required AttendanceDay day, required Punch punch, required List<Punch> dayPunches}) async {
  final client = ref.read(apiClientProvider);
  final user = ref.read(authControllerProvider).user;
  final zone = user?.companyTimezone ?? 'Asia/Kolkata';
  final canApprove = (user?.permissions ?? const <String>[]).contains(attendanceRegularizationApprove);
  final current = wallTimeInput(punch.punchTime, zone);
  final word = punch.direction == 'IN' ? 'punch-in' : 'punch-out';
  PunchChangeOutcome? outcome;

  await openSpecForm(
    context,
    title: 'Change $word',
    spec: FormSpec(
      name: 'punch_change',
      label: 'Change punch',
      fields: [
        FieldSpec('punch_time', 'Correct time (${zoneLabel(zone)})', kind: FieldKind.dateTime, required: true),
        const FieldSpec('reason', 'Reason', kind: FieldKind.multiline, required: true, hint: 'Why is this punch being changed?'),
        const FieldSpec('attachment_reference', 'Attachment reference'),
      ],
    ),
    defaults: {'punch_time': current},
    intro: 'Recorded $word: ${formatDateTime(punch.punchTime, zone)}. ${canApprove ? 'If the approval is yours to give, the change applies at once.' : 'The change applies once it is approved.'} The original is kept in the change log.',
    submitLabel: 'Change punch',
    onSubmit: (payload, _) async {
      outcome = await submitPunchChange(client, day: day, punch: punch, dayPunches: dayPunches, zone: zone, canApprove: canApprove, payload: payload);
    },
  );
  return outcome;
}

/// Sends one change: [payload] is the form's `punch_time` (wall clock in [zone]), `reason` and
/// optional `attachment_reference`. Throws [ApiError] when nothing was saved; once the correction
/// exists it always returns, so the form cannot raise a second one.
Future<PunchChangeOutcome> submitPunchChange(
  ApiClient client, {
  required AttendanceDay day,
  required Punch punch,
  required List<Punch> dayPunches,
  required String zone,
  required bool canApprove,
  required Map<String, dynamic> payload,
}) async {
  final word = punch.direction == 'IN' ? 'punch-in' : 'punch-out';
  final entered = payload['punch_time'] as String;
  if (entered == wallTimeInput(punch.punchTime, zone)) throw ApiError(status: 422, code: 'PUNCH_UNCHANGED', message: 'Enter a time different from the recorded one.');
  final time = wallTimeToUtcIso(entered, zone);
  if (!wouldReplace(punch, time, dayPunches)) {
    throw ApiError(status: 422, code: 'PUNCH_AMBIGUOUS', message: 'That time is closer to another $word on this day, which would be replaced instead. Change that one, or enter a time nearer to this punch.');
  }
  final created = await client.post<Map<String, dynamic>>(
    '/regularizations',
    body: {
      'employee_id': day.employeeId,
      'attendance_date': day.attendanceDate,
      'request_type': 'WRONG_PUNCH',
      'reason': payload['reason'],
      if (payload['attachment_reference'] != null) 'attachment_reference': payload['attachment_reference'],
      'requested_punches': [
        {'direction': punch.direction, 'requested_time': time},
      ],
    },
    parse: (d) => d as Map<String, dynamic>,
  );
  if (created['status'] == 'APPROVED') return PunchChangeOutcome.changed;
  // A manager's stage belongs to that manager; only the HR stage is approved here.
  if (!canApprove || created['approval_stage'] != 'HR') return PunchChangeOutcome.sentForApproval;
  try {
    final approved = await client.post<Map<String, dynamic>>('/regularizations/${created['id']}/approve', body: const {}, ifMatch: '${created['version']}', parse: (d) => d as Map<String, dynamic>);
    return approved['status'] == 'APPROVED' ? PunchChangeOutcome.changed : PunchChangeOutcome.sentForApproval;
  } catch (_) {
    return PunchChangeOutcome.approvalFailed;
  }
}
