import 'package:flutter/material.dart';

import '../domain/attendance_filters.dart';

/// What the sheet can offer. An empty list leaves that control out, as the web does when the
/// caller cannot list shifts, there is only one employment status, or nobody has a department.
class AttendanceFilterChoices {
  const AttendanceFilterChoices({this.departments = const [], this.branches = const [], this.shifts = const [], this.statuses = const []});
  final List<FilterOption> departments;
  final List<FilterOption> branches;
  final List<FilterOption> shifts;
  final List<String> statuses;

  bool get isEmpty => departments.isEmpty && branches.isEmpty && shifts.isEmpty && statuses.length < 2;
}

/// Bottom sheet with the four population filters. Each is a single choice with an "All" row; they
/// combine. Apply hands the choice to [onApply], which reloads from the server and returns an error
/// message (the sheet then stays open and the old filters stay in force) or null on success.
Future<void> showAttendanceFilterSheet(
  BuildContext context, {
  required AttendanceFilters initial,
  required AttendanceFilterChoices choices,
  required Future<String?> Function(AttendanceFilters filters) onApply,
}) =>
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _FilterSheet(initial: initial, choices: choices, onApply: onApply),
    );

const _all = {'Department': 'All departments', 'Branch': 'All branches', 'Shift': 'All shifts', 'Employment status': 'All statuses'};

class _FilterSheet extends StatefulWidget {
  const _FilterSheet({required this.initial, required this.choices, required this.onApply});
  final AttendanceFilters initial;
  final AttendanceFilterChoices choices;
  final Future<String?> Function(AttendanceFilters filters) onApply;

  @override
  State<_FilterSheet> createState() => _FilterSheetState();
}

class _FilterSheetState extends State<_FilterSheet> {
  late AttendanceFilters _draft = widget.initial;
  bool _busy = false;
  String? _error;

  Future<void> _apply() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    final error = await widget.onApply(_draft);
    if (!mounted) return;
    if (error == null) {
      Navigator.of(context).pop();
    } else {
      setState(() {
        _busy = false;
        _error = error;
      });
    }
  }

  Widget _group(String label, String keyName, String? value, List<FilterOption> options, void Function(String?) onChanged) {
    // A value the list no longer holds (it was set from a shared link or an old load) is shown as is.
    final known = value == null || options.any((o) => o.key == value);
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: DropdownButtonFormField<String?>(
        key: ValueKey('filter_$keyName'),
        value: known ? value : null,
        isExpanded: true,
        decoration: InputDecoration(labelText: label),
        items: [
          DropdownMenuItem<String?>(value: null, child: Text(_all[label] ?? 'All')),
          for (final o in options) DropdownMenuItem<String?>(value: o.key, child: Text(o.name, overflow: TextOverflow.ellipsis)),
        ],
        onChanged: _busy ? null : (v) => setState(() => onChanged(v)),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.choices;
    final scheme = Theme.of(context).colorScheme;
    final theme = Theme.of(context);
    return SafeArea(
      child: Padding(
        padding: EdgeInsets.fromLTRB(16, 0, 16, 16 + MediaQuery.of(context).viewInsets.bottom),
        child: SingleChildScrollView(
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('Filter attendance', style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
            const SizedBox(height: 2),
            Text(
              'Narrows every total, the patterns and any export. Department and branch totals follow where each person was on that day; the lists of people use where they work now.',
              style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant),
            ),
            const SizedBox(height: 14),
            if (c.isEmpty) const Text('There is nothing to filter by yet.'),
            if (c.departments.isNotEmpty) _group('Department', 'department', _draft.departmentId, c.departments, (v) => _draft = _draft.copyWith(departmentId: v)),
            if (c.branches.isNotEmpty) _group('Branch', 'branch', _draft.branchId, c.branches, (v) => _draft = _draft.copyWith(branchId: v)),
            if (c.shifts.isNotEmpty) _group('Shift', 'shift', _draft.shiftId, c.shifts, (v) => _draft = _draft.copyWith(shiftId: v)),
            if (c.statuses.length > 1)
              _group('Employment status', 'status', _draft.employeeStatus, [for (final s in c.statuses) (key: s, name: employeeStatusLabel(s))], (v) => _draft = _draft.copyWith(employeeStatus: v)),
            if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(_error!, key: const ValueKey('filter_error'), style: TextStyle(color: scheme.error))),
            Row(children: [
              TextButton(key: const ValueKey('filter_reset'), onPressed: _busy || !_draft.isActive ? null : () => setState(() => _draft = AttendanceFilters.none), child: const Text('Reset')),
              const Spacer(),
              TextButton(onPressed: _busy ? null : () => Navigator.of(context).pop(), child: const Text('Cancel')),
              const SizedBox(width: 8),
              FilledButton(key: const ValueKey('filter_apply'), onPressed: _busy ? null : _apply, child: Text(_busy ? 'Applying…' : 'Apply')),
            ]),
          ]),
        ),
      ),
    );
  }
}
