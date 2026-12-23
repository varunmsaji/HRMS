import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/auth/permissions.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_widget.dart';
import '../../../core/nav/nav_entries.dart' show kPayrollInRelease;
import '../../auth/state/auth_controller.dart';
import '../../payroll/presentation/employee_salary_panel.dart';
import '../../profile/data/employee_repository.dart';
import '../../profile/presentation/employee_record_sections.dart';

/// One row of the Full record list.
class RecordEntry {
  const RecordEntry({required this.title, required this.subtitle, required this.icon, this.locked = false, required this.build});
  final String title;
  final String subtitle;
  final AppIcon icon;

  /// Shows a small lock: pay, statutory and identity data.
  final bool locked;
  final Widget Function(String employeeId) build;
}

/// The groups of the Full record list, in order. A row appears only when the viewer may open it, and
/// a group with no visible row is left out, never shown empty. The subtitles are fixed one-liners:
/// the live values live inside each section, so opening this screen costs no extra requests.
List<(String, List<RecordEntry>)> fullRecordGroups(Iterable<String> permissions) {
  RecordSection? section(String title) {
    for (final s in employeeRecordSections) {
      if (s.title == title) return (s.permission == null || permissions.contains(s.permission)) ? s : null;
    }
    return null;
  }

  RecordEntry? record(String title, String subtitle, AppIcon icon, {bool locked = false}) {
    final s = section(title);
    if (s == null) return null;
    return RecordEntry(title: title, subtitle: subtitle, icon: icon, locked: locked, build: (id) => EmployeeRecordPanel(employeeId: id, section: s));
  }

  final salary = kPayrollInRelease && permissions.contains(employeeViewCompensation)
      ? RecordEntry(title: 'Salary', subtitle: 'Salary structure and components', icon: AppIcon.recordSalary, locked: true, build: (id) => EmployeeSalaryPanel(employeeId: id))
      : null;

  final groups = <(String, List<RecordEntry?>)>[
    ('Work', [
      record('Employment', 'Joining date, probation, pay basis', AppIcon.recordEmployment),
      record('Assignment', 'Branch, department, manager, shift', AppIcon.recordAssignment),
    ]),
    ('Pay', [
      record('Compensation', 'Annual CTC and revisions', AppIcon.recordCompensation, locked: true),
      salary,
      record('Statutory', 'PF, ESI, UAN, tax regime', AppIcon.recordStatutory, locked: true),
      record('Banking', 'Bank account and payment mode', AppIcon.recordBanking, locked: true),
    ]),
    ('Profile', [
      record('Identity', 'PAN, Aadhaar, UAN', AppIcon.recordIdentity, locked: true),
      record('Experience', 'Previous employers', AppIcon.recordExperience),
      record('Education', 'Qualifications', AppIcon.recordEducation),
      record('Dependents', 'Family members and nominees', AppIcon.recordDependents),
    ]),
  ];
  return [
    for (final (title, rows) in groups)
      if (rows.any((r) => r != null)) (title, [for (final r in rows) if (r != null) r]),
  ];
}

/// How many sections [fullRecordGroups] shows for these permissions.
int fullRecordCount(Iterable<String> permissions) => fullRecordGroups(permissions).fold(0, (n, g) => n + g.$2.length);

/// "Full record · Anita Sharma": every section of the record, by area. Opening a row shows that
/// section's own screen, with Edit and Add where the viewer may change it.
class EmployeeFullRecordScreen extends ConsumerWidget {
  const EmployeeFullRecordScreen({super.key, required this.employee, this.onChanged});
  final Employee employee;

  /// Called when the viewer comes back from a section, which may have changed what the detail shows.
  final VoidCallback? onChanged;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final permissions = ref.watch(authControllerProvider).user?.permissions ?? const <String>[];
    final groups = fullRecordGroups(permissions);
    final who = employee.fullName.isEmpty ? employee.employeeCode : employee.fullName;
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(title: Text('Full record · $who')),
      body: groups.isEmpty
          ? const Center(child: Padding(padding: EdgeInsets.all(24), child: Text('There is nothing here you can open.', textAlign: TextAlign.center)))
          : ListView(
              key: const Key('full-record-list'),
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 32),
              children: [
                for (final (title, rows) in groups) ...[
                  Padding(
                    padding: const EdgeInsets.fromLTRB(4, 0, 4, 6),
                    child: Text(title.toUpperCase(), style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 0.6, color: scheme.onSurfaceVariant)),
                  ),
                  Container(
                    clipBehavior: Clip.antiAlias,
                    decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: const Color(0xFFE2E8F0))),
                    child: Column(children: [
                      for (var i = 0; i < rows.length; i++) ...[
                        if (i > 0) const Divider(height: 1, color: Color(0xFFE2E8F0)),
                        _Row(
                          entry: rows[i],
                          onTap: () async {
                            final body = rows[i].build(employee.id);
                            await Navigator.of(context).push(MaterialPageRoute<void>(
                              builder: (_) => Scaffold(appBar: AppBar(title: Text('${rows[i].title} · $who')), body: body),
                            ));
                            onChanged?.call();
                          },
                        ),
                      ],
                    ]),
                  ),
                  const SizedBox(height: 20),
                ],
              ],
            ),
    );
  }
}

class _Row extends StatelessWidget {
  const _Row({required this.entry, required this.onTap});
  final RecordEntry entry;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Semantics(
      button: true,
      label: '${entry.title}. ${entry.subtitle}${entry.locked ? '. Restricted' : ''}',
      excludeSemantics: true,
      child: InkWell(
        key: Key('record-${entry.title}'),
        onTap: onTap,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 56),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            child: Row(children: [
              AppIconView(entry.icon, size: AppIconSize.md, color: scheme.primary),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Flexible(child: Text(entry.title, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF0F172A)))),
                    if (entry.locked) ...[const SizedBox(width: 6), AppIconView(AppIcon.locked, size: AppIconSize.xs, color: scheme.onSurfaceVariant)],
                  ]),
                  Text(entry.subtitle, style: const TextStyle(fontSize: 12, color: Color(0xFF475569))),
                ]),
              ),
              const AppIconView(AppIcon.chevronRight, size: AppIconSize.md, color: Color(0xFF94A3B8)),
            ]),
          ),
        ),
      ),
    );
  }
}
