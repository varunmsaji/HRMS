import 'package:flutter/material.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/icons/app_icon.dart';
import '../../../../core/icons/app_icon_widget.dart';
import '../../../profile/data/employee_repository.dart';
import '../../domain/roster_views.dart';
import 'roster_tokens.dart';

/// Bottom sheet to edit or remove a single employee's roster entry for a specific date.
class EditEntrySheet extends StatefulWidget {
  const EditEntrySheet({
    super.key,
    required this.employee,
    required this.date,
    required this.existing,
    required this.shifts,
    required this.onSave,
    required this.onDelete,
    this.onViewMonth,
  });

  final Employee employee;
  final String date;
  final RosterEntry? existing;
  final List<RosterShift> shifts;
  final Future<void> Function({required RosterEntryKind kind, String? shiftId}) onSave;
  final Future<void> Function() onDelete;
  final VoidCallback? onViewMonth;

  @override
  State<EditEntrySheet> createState() => _EditEntrySheetState();
}

class _EditEntrySheetState extends State<EditEntrySheet> {
  late RosterEntryKind _kind;
  String? _shiftId;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    final ex = widget.existing;
    if (ex == null) {
      _kind = RosterEntryKind.shift;
      _shiftId = widget.shifts.isNotEmpty ? widget.shifts.first.id : null;
    } else if (ex.isWeekOff) {
      _kind = RosterEntryKind.weekOff;
      _shiftId = widget.shifts.isNotEmpty ? widget.shifts.first.id : null;
    } else if (ex.isHolidayWorking) {
      _kind = RosterEntryKind.holidayDuty;
      _shiftId = ex.shiftId ?? (widget.shifts.isNotEmpty ? widget.shifts.first.id : null);
    } else {
      _kind = RosterEntryKind.shift;
      _shiftId = ex.shiftId ?? (widget.shifts.isNotEmpty ? widget.shifts.first.id : null);
    }
  }

  Future<void> _save() async {
    if (_kind != RosterEntryKind.weekOff && (_shiftId == null || _shiftId!.isEmpty)) {
      setState(() => _error = 'Choose a shift first.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await widget.onSave(kind: _kind, shiftId: _kind == RosterEntryKind.weekOff ? null : _shiftId);
      if (mounted) Navigator.of(context).pop(true);
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? describeApiError(e) : 'Could not save entry.');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _remove() async {
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await widget.onDelete();
      if (mounted) Navigator.of(context).pop(true);
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? describeApiError(e) : 'Could not remove entry.');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final name = widget.employee.fullName.isEmpty ? widget.employee.employeeCode : widget.employee.fullName;
    final dayLabel = formatRosterDay(widget.date);
    return SafeArea(
      child: SingleChildScrollView(
        padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 4, 8, 12),
              child: Row(children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(name, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
                    const SizedBox(height: 2),
                    Text('${widget.employee.employeeCode} · $dayLabel', style: const TextStyle(fontSize: 13, color: RColors.textSecondary)),
                  ]),
                ),
                if (widget.onViewMonth != null)
                  TextButton(
                    onPressed: _saving
                        ? null
                        : () {
                            Navigator.of(context).pop();
                            widget.onViewMonth!();
                          },
                    child: const Text('Month view', style: TextStyle(fontWeight: FontWeight.w600)),
                  ),
                IconButton(
                  onPressed: _saving ? null : () => Navigator.of(context).pop(false),
                  tooltip: 'Close',
                  constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                  icon: const AppIconView(AppIcon.close, color: RColors.textSecondary),
                ),
              ]),
            ),
            const Divider(height: 1, color: RColors.border),
            Padding(
              padding: const EdgeInsets.all(16),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Text('Entry kind', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                const SizedBox(height: 8),
                Row(children: [
                  for (final (k, label) in const [
                    (RosterEntryKind.shift, 'Shift'),
                    (RosterEntryKind.weekOff, 'Week off'),
                    (RosterEntryKind.holidayDuty, 'Holiday duty'),
                  ])
                    Expanded(
                      child: Padding(
                        padding: EdgeInsets.only(right: k == RosterEntryKind.holidayDuty ? 0 : 8),
                        child: InkWell(
                          borderRadius: BorderRadius.circular(12),
                          onTap: _saving ? null : () => setState(() => _kind = k),
                          child: Container(
                            constraints: const BoxConstraints(minHeight: 48),
                            alignment: Alignment.center,
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 10),
                            decoration: BoxDecoration(
                              color: _kind == k ? RColors.primarySoft : RColors.surface,
                              borderRadius: BorderRadius.circular(12),
                              border: Border.all(color: _kind == k ? RColors.primary : RColors.border),
                            ),
                            child: Text(
                              label,
                              textAlign: TextAlign.center,
                              style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: _kind == k ? RColors.primary : RColors.textPrimary),
                            ),
                          ),
                        ),
                      ),
                    ),
                ]),
                if (_kind != RosterEntryKind.weekOff) ...[
                  const SizedBox(height: 16),
                  const Text('Shift', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                  const SizedBox(height: 8),
                  for (final s in widget.shifts)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 8),
                      child: InkWell(
                        borderRadius: BorderRadius.circular(12),
                        onTap: _saving ? null : () => setState(() => _shiftId = s.id),
                        child: Container(
                          constraints: const BoxConstraints(minHeight: 52),
                          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                          decoration: BoxDecoration(
                            color: _shiftId == s.id ? RColors.primarySoft : RColors.surface,
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: _shiftId == s.id ? RColors.primary : RColors.border),
                          ),
                          child: Row(children: [
                            Expanded(child: RosterShiftBadge(shift: s)),
                            const SizedBox(width: 8),
                            Container(
                              width: 20,
                              height: 20,
                              decoration: BoxDecoration(
                                shape: BoxShape.circle,
                                border: Border.all(color: _shiftId == s.id ? RColors.primary : RColors.textMuted, width: _shiftId == s.id ? 6 : 1.5),
                              ),
                            ),
                          ]),
                        ),
                      ),
                    ),
                ],
                if (_error != null) ...[
                  const SizedBox(height: 8),
                  Text(_error!, style: const TextStyle(fontSize: 13, color: RColors.understaffedFg)),
                ],
                if (widget.existing != null) ...[
                  const SizedBox(height: 12),
                  SizedBox(
                    width: double.infinity,
                    height: 48,
                    child: OutlinedButton.icon(
                      onPressed: _saving ? null : _remove,
                      icon: const AppIconView(AppIcon.delete, size: AppIconSize.smPlus, color: RColors.understaffedFg),
                      label: Text('Remove from $dayLabel', style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.understaffedFg)),
                      style: OutlinedButton.styleFrom(
                        side: const BorderSide(color: Color(0xFFFCA5A5)),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                      ),
                    ),
                  ),
                ],
              ],
            ),
            ),
            const Divider(height: 1, color: RColors.border),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
              child: SizedBox(
                height: 48,
                child: FilledButton(
                  onPressed: _saving ? null : _save,
                  style: FilledButton.styleFrom(
                    backgroundColor: RColors.primary,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                  ),
                  child: Text(_saving ? 'Saving…' : 'Save draft', style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
