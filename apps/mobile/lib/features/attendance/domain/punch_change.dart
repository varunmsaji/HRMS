import '../../../core/time.dart';
import '../data/attendance_repository.dart';

/// Changing a wrong punch, and the attendance change log.
///
/// Punches are never edited in place: a change is a `WRONG_PUNCH` correction raised for the
/// employee, which on approval records a new punch that supersedes the wrong one.

/// The punches that still count: those no later correction has replaced.
List<Punch> livePunches(List<Punch> punches) {
  final replaced = {for (final p in punches) if (p.supersedesPunchId != null) p.supersedesPunchId!};
  return [for (final p in punches) if (!replaced.contains(p.id)) p];
}

/// Whether a correction to [newTimeUtc] would replace [target]. The server does not take a punch
/// id: it replaces the punch of the same direction nearest to the new time. False when another
/// punch is as near or nearer, where the change could land on the wrong one.
bool wouldReplace(Punch target, String newTimeUtc, List<Punch> dayPunches) {
  final time = DateTime.parse(newTimeUtc);
  Duration distance(Punch p) => DateTime.parse(p.punchTime).difference(time).abs();
  return livePunches(dayPunches).where((p) => p.direction == target.direction && p.id != target.id).every((p) => distance(p) > distance(target));
}

/// An instant as the `YYYY-MM-DDTHH:mm` wall-clock text a date-time field holds, in [zone].
String wallTimeInput(String iso, String zone) {
  final t = inZone(DateTime.parse(iso), zone);
  String two(int n) => n.toString().padLeft(2, '0');
  return '${t.year.toString().padLeft(4, '0')}-${two(t.month)}-${two(t.day)}T${two(t.hour)}:${two(t.minute)}';
}

/// Where a manual punch on [day] starts from: the shift's own start or end (09:00 / 18:00 without
/// one), but never a moment that has not happened yet.
String suggestedPunchTime(AttendanceDay day, String direction, String zone, {DateTime? now}) {
  final scheduled = day.raw[direction == 'IN' ? 'scheduled_start' : 'scheduled_end'] as String?;
  final current = nowInZoneForInput(zone, now: now);
  final time = scheduled == null ? '${day.attendanceDate}T${direction == 'IN' ? '09:00' : '18:00'}' : wallTimeInput(scheduled, zone);
  return time.compareTo(current) > 0 ? current : time;
}

/// One line of `GET /attendance/punch-changes`.
class PunchChange {
  const PunchChange({
    required this.id,
    required this.kind,
    required this.employeeId,
    this.employeeName,
    required this.direction,
    required this.punchTime,
    required this.source,
    this.reason,
    this.replacedPunchTime,
    this.requestedByName,
    this.changedByName,
    required this.changedAt,
  });

  final String id;

  /// `ADDED`, `REPLACED`, `DISMISSED` or `UNVERIFIED` (a check-in without a face check while the
  /// face service was down).
  final String kind;
  final String employeeId;
  final String? employeeName;
  final String direction;
  final String punchTime;
  final String source;
  final String? reason;
  final String? replacedPunchTime;
  final String? requestedByName;
  final String? changedByName;
  final String changedAt;

  factory PunchChange.fromJson(Map<String, dynamic> json) => PunchChange(
        id: json['id'] as String,
        kind: json['kind'] as String,
        employeeId: json['employee_id'] as String,
        employeeName: json['employee_name'] as String?,
        direction: json['direction'] as String,
        punchTime: json['punch_time'] as String,
        source: json['source'] as String,
        reason: json['reason'] as String?,
        replacedPunchTime: json['replaced_punch_time'] as String?,
        requestedByName: json['requested_by_name'] as String?,
        changedByName: json['changed_by_name'] as String?,
        changedAt: json['changed_at'] as String,
      );
}

const punchChangeKindLabels = {'ADDED': 'Punch added', 'REPLACED': 'Punch corrected', 'DISMISSED': 'Punch dismissed', 'UNVERIFIED': 'Punch without face check'};

/// Web `describePunchChange` (`apps/web/src/lib/attendance/punch-changes.ts`).
String describePunchChange(PunchChange change, String zone) {
  final who = change.changedByName ?? 'Unknown user';
  final direction = change.direction == 'IN' ? 'in' : 'out';
  final at = formatDateTime(change.punchTime, zone);
  return switch (change.kind) {
    'REPLACED' => '$who corrected a punch-$direction from ${change.replacedPunchTime == null ? 'an earlier time' : formatDateTime(change.replacedPunchTime, zone)} to $at',
    'DISMISSED' => '$who dismissed the punch-$direction at $at',
    'UNVERIFIED' => '$who punched $direction without a face check at $at',
    _ => '$who added a punch-$direction at $at',
  };
}

/// "Requested by X, approved by Y" for a change made through a correction; null for a direct entry.
String? describeCorrectionHandoff(PunchChange change) {
  if (change.source != 'REGULARIZATION') return null;
  final approver = change.changedByName ?? 'Unknown user';
  return change.requestedByName == null ? 'Approved by $approver' : 'Requested by ${change.requestedByName}, approved by $approver';
}
