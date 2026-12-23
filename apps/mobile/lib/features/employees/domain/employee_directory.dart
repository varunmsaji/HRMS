import '../../../core/export/csv_export.dart';
import '../../profile/data/employee_repository.dart';

/// `GET /employees/directory/summary` (API `employee/directory.py` `DirectorySummary`): the
/// headline counts above the directory, over every employee the caller may see. Every figure is
/// the backend's — mirrors web `lib/employee/directory.ts`.
class DirectorySummary {
  const DirectorySummary({required this.total, required this.active, required this.onProbation, required this.onNotice, required this.departmentCount, required this.departmentNames});

  factory DirectorySummary.fromJson(Map<String, dynamic> json) => DirectorySummary(
    total: (json['total'] as num?)?.toInt() ?? 0,
    active: (json['active'] as num?)?.toInt() ?? 0,
    onProbation: (json['on_probation'] as num?)?.toInt() ?? 0,
    onNotice: (json['on_notice'] as num?)?.toInt() ?? 0,
    departmentCount: (json['department_count'] as num?)?.toInt() ?? 0,
    departmentNames: [for (final n in (json['department_names'] as List?) ?? const []) n.toString()],
  );

  final int total;
  final int active;
  final int onProbation;
  final int onNotice;
  final int departmentCount;
  final List<String> departmentNames;
}

/// `GET /employees/directory/rows?ids=…` (API `DirectoryRow`): job title, department, branch,
/// manager and shift for the employees asked about.
class DirectoryRow {
  const DirectoryRow({required this.employeeId, this.designation, this.department, this.branch, this.managerName, this.shiftName, this.departmentId, this.branchId});

  factory DirectoryRow.fromJson(Map<String, dynamic> json) => DirectoryRow(
    employeeId: json['employee_id'] as String,
    designation: json['designation'] as String?,
    department: json['department'] as String?,
    branch: json['branch'] as String?,
    managerName: json['manager_name'] as String?,
    shiftName: json['shift_name'] as String?,
    departmentId: json['department_id'] as String?,
    branchId: json['branch_id'] as String?,
  );

  final String employeeId;
  final String? designation;
  final String? department;
  final String? branch;
  final String? managerName;
  final String? shiftName;

  /// The current assignment's department / branch ids (what the attendance filters match).
  final String? departmentId;
  final String? branchId;
}

/// The directory endpoint takes at most this many ids per request.
const directoryRowsChunk = 200;

/// Record states, as web's "All states / Active only / Inactive only" filter.
enum RecordState { all, active, inactive }

/// The filters web applies to the rows on screen (status and record state; the text search is the
/// server's). On mobile they apply to every row loaded so far.
List<Employee> filterEmployees(List<Employee> rows, {String? status, RecordState state = RecordState.all}) => [
  for (final e in rows)
    if ((status == null || e.status == status) && (state == RecordState.all || (state == RecordState.active) == e.isActive)) e,
];

/// The list's quick filter chips: one row of chips replaces the two dropdowns. Filtering is on the
/// rows loaded so far (the directory endpoint searches by text only).
enum DirectoryChip {
  all('All'),
  active('Active'),
  probation('Probation'),
  onNotice('On notice'),
  inactive('Inactive');

  const DirectoryChip(this.label);
  final String label;

  /// Whether [e] belongs under this chip. Inactive is the record state (`is_active` false); every
  /// other chip covers active records only, by employment status.
  bool matches(Employee e) => switch (this) {
    DirectoryChip.all => true,
    DirectoryChip.active => e.isActive && e.status == 'ACTIVE',
    DirectoryChip.probation => e.isActive && e.status == 'PROBATION',
    DirectoryChip.onNotice => e.isActive && e.status == 'ON_NOTICE',
    DirectoryChip.inactive => !e.isActive,
  };
}

List<Employee> filterByChip(List<Employee> rows, DirectoryChip chip) => [for (final e in rows) if (chip.matches(e)) e];

/// The quiet line under the chips: "42 employees · 3 on probation" (the probation part only when
/// there is someone on probation).
String directoryHeadline(DirectorySummary s) =>
    '${s.total} ${s.total == 1 ? 'employee' : 'employees'}${s.onProbation > 0 ? ' · ${s.onProbation} on probation' : ''}';

/// "9820411290", "+91 98204 11290" or "09820411290" -> "919820411290"; null when there are no
/// digits. A bare ten-digit number is taken as Indian, which is what wa.me needs.
String? whatsappNumber(String? mobile) {
  var d = (mobile ?? '').replaceAll(RegExp(r'\D'), '');
  if (d.isEmpty) return null;
  if (d.length == 11 && d.startsWith('0')) d = d.substring(1);
  if (d.length == 10) d = '91$d';
  return d;
}

/// "+91 98204 11290" for an Indian mobile (ten digits starting 6-9, optionally with 91 or a leading
/// 0); a landline or anything else is shown as typed.
String formatMobile(String raw) {
  final d = raw.replaceAll(RegExp(r'\D'), '');
  final ten = d.length == 12 && d.startsWith('91') ? d.substring(2) : d.length == 11 && d.startsWith('0') ? d.substring(1) : d;
  return ten.length == 10 && RegExp(r'^[6-9]').hasMatch(ten) ? '+91 ${ten.substring(0, 5)} ${ten.substring(5)}' : raw.trim();
}

/// The employee's display name as both apps show it: the full name, or the code when there is none.
String employeeDisplayName(Employee e) => e.fullName.isEmpty ? e.employeeCode : e.fullName;

/// The employees CSV, with web's columns in web's order (`employeesToCsv`), for exactly the rows
/// given — the directory exports what it shows.
String employeesCsv(List<Employee> rows, Map<String, DirectoryRow> details) => toCsv(
  const ['Employee code', 'Name', 'Email', 'Mobile', 'Status', 'Designation', 'Department', 'Reporting manager', 'Shift'],
  [
    for (final e in rows)
      [
        e.employeeCode,
        employeeDisplayName(e),
        e.personalEmail,
        e.personalMobile,
        e.status,
        details[e.id]?.designation,
        details[e.id]?.department,
        details[e.id]?.managerName,
        details[e.id]?.shiftName,
      ],
  ],
);
