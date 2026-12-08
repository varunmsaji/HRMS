import '../data/attendance_repository.dart' show AttendanceDay;

/// The population filters of the attendance insights (web `DashboardFilters`: department, branch,
/// shift and employment status; legal entity is deliberately absent, it only scopes the web's
/// attendance-period panels). Each is a single value and they combine with AND.
///
/// The server does the filtering for every total and every file: [toQuery] is the one place the
/// query parameters are built, and it is sent to the summary, pattern alerts and both exports.
/// [applyPopulationFilters] only narrows the *loaded per-person lists* (heatmap, reports, drill
/// lists), because `/attendance/days` takes no such filters, exactly as the web does.
const unassignedKey = 'unassigned';

final _uuid = RegExp(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$');

/// Department and branch accept a UUID or `unassigned` (web `groupFilterParam`); anything else is
/// dropped rather than sent.
String? _group(String? v) => v != null && (v == unassignedKey || _uuid.hasMatch(v)) ? v : null;
String? _text(String? v) => v == null || v.trim().isEmpty ? null : v.trim();

const _keep = Object();

class AttendanceFilters {
  AttendanceFilters({String? departmentId, String? branchId, String? shiftId, String? employeeStatus})
      : departmentId = _group(departmentId),
        branchId = _group(branchId),
        shiftId = _text(shiftId),
        employeeStatus = _text(employeeStatus);

  static final none = AttendanceFilters();

  /// A department id, or [unassignedKey].
  final String? departmentId;

  /// A branch id, or [unassignedKey].
  final String? branchId;
  final String? shiftId;

  /// An employee status such as `ACTIVE` (the employee's, not the attendance day's).
  final String? employeeStatus;

  int get count => (departmentId != null ? 1 : 0) + (branchId != null ? 1 : 0) + (shiftId != null ? 1 : 0) + (employeeStatus != null ? 1 : 0);
  bool get isActive => count > 0;

  /// Pass a value to set a filter, `null` to clear that one; omitted filters are kept.
  AttendanceFilters copyWith({Object? departmentId = _keep, Object? branchId = _keep, Object? shiftId = _keep, Object? employeeStatus = _keep}) => AttendanceFilters(
        departmentId: identical(departmentId, _keep) ? this.departmentId : departmentId as String?,
        branchId: identical(branchId, _keep) ? this.branchId : branchId as String?,
        shiftId: identical(shiftId, _keep) ? this.shiftId : shiftId as String?,
        employeeStatus: identical(employeeStatus, _keep) ? this.employeeStatus : employeeStatus as String?,
      );

  /// The query parameters the API takes (web `summaryQuery`), set ones only.
  Map<String, String> toQuery() => {
        if (departmentId != null) 'department_id': departmentId!,
        if (branchId != null) 'branch_id': branchId!,
        if (shiftId != null) 'shift_id': shiftId!,
        if (employeeStatus != null) 'employee_status': employeeStatus!,
      };

  @override
  bool operator ==(Object other) => other is AttendanceFilters && other.departmentId == departmentId && other.branchId == branchId && other.shiftId == shiftId && other.employeeStatus == employeeStatus;

  @override
  int get hashCode => Object.hash(departmentId, branchId, shiftId, employeeStatus);
}

/// One choice in a filter: [key] is what is sent, [name] what is shown.
typedef FilterOption = ({String key, String name});

/// An employee's *current* department and branch ids, from the employee directory.
typedef GroupIds = ({String? departmentId, String? branchId});

/// The loaded days a person list may show: the web's `applyPopulationFilters`.
///
/// - Department and branch match the employee's **current** assignment (the directory), whereas
///   the server's totals match the assignment in force on each day. That split is the web's too and
///   is kept on purpose. Without [groups] (the directory did not load) these two are skipped
///   rather than guessed.
/// - Shift matches the day's own `shift_id`.
/// - Employment status matches the employee's status; an employee not in [statusById] is out.
List<AttendanceDay> applyPopulationFilters(
  List<AttendanceDay> days,
  AttendanceFilters filters, {
  Map<String, String?>? statusById,
  Map<String, GroupIds>? groups,
}) {
  if (!filters.isActive) return days;
  return [
    for (final d in days)
      if (_matches(d, filters, statusById, groups)) d,
  ];
}

bool _matches(AttendanceDay d, AttendanceFilters f, Map<String, String?>? statusById, Map<String, GroupIds>? groups) {
  if (groups != null && f.departmentId != null && (groups[d.employeeId]?.departmentId ?? unassignedKey) != f.departmentId) return false;
  if (groups != null && f.branchId != null && (groups[d.employeeId]?.branchId ?? unassignedKey) != f.branchId) return false;
  if (f.shiftId != null && d.raw['shift_id'] != f.shiftId) return false;
  if (f.employeeStatus != null && (statusById ?? const {})[d.employeeId] != f.employeeStatus) return false;
  return true;
}

/// Departments (or branches) to filter by (web `groupOptions`): everyone's current one from the
/// directory plus any the summary's breakdown names, A–Z with "Unassigned" last. Empty when nobody
/// has one at all: a filter offering only "Unassigned" would be noise.
List<FilterOption> groupFilterOptions({
  required Iterable<({String? id, String? name})> directory,
  required Iterable<({String? id, String name})> breakdown,
}) {
  final options = <String, String>{};
  for (final r in directory) {
    options[r.id ?? unassignedKey] = r.id == null ? 'Unassigned' : (r.name == null || r.name!.trim().isEmpty ? 'Unassigned' : r.name!.trim());
  }
  for (final g in breakdown) {
    options[g.id ?? unassignedKey] = g.name;
  }
  if (!options.keys.any((k) => k != unassignedKey)) return const [];
  final list = [for (final e in options.entries) (key: e.key, name: e.value)];
  list.sort((a, b) => a.key == unassignedKey ? 1 : b.key == unassignedKey ? -1 : a.name.toLowerCase().compareTo(b.name.toLowerCase()));
  return list;
}

/// Statuses present among the loaded employees, A–Z. The control is offered only with two or more
/// (web `employeeStatuses.length > 1`), and never a guessed list.
List<String> employeeStatusOptions(Iterable<String?> statuses) => (statuses.whereType<String>().where((s) => s.isNotEmpty).toSet().toList()..sort());

String employeeStatusLabel(String s) => s.isEmpty ? s : s[0] + s.substring(1).toLowerCase().replaceAll('_', ' ');
