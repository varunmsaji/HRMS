import 'package:flutter/material.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/forms/form_spec.dart';
import '../../../../core/icons/app_icon.dart';
import '../../../../core/icons/app_icon_widget.dart';
import '../../../employees/domain/employee_directory.dart';
import '../../../profile/data/employee_repository.dart';
import '../../domain/roster_views.dart';
import 'roster_tokens.dart';

/// 4-step flow to assign shifts, week offs, or holiday duty across multiple people and days.
class AddToRosterFlow extends StatefulWidget {
  const AddToRosterFlow({
    super.key,
    required this.employees,
    required this.details,
    required this.departments,
    required this.shifts,
    required this.existingEntries,
    required this.initialWeekStart,
    this.initialDate,
    this.initialShiftId,
    required this.onCommit,
  });

  final List<Employee> employees;
  final Map<String, DirectoryRow> details;
  final List<Choice> departments;
  final List<RosterShift> shifts;
  final List<RosterEntry> existingEntries;
  final String initialWeekStart;
  final String? initialDate;
  final String? initialShiftId;
  final Future<void> Function({
    required List<String> employeeIds,
    required List<String> dates,
    required RosterEntryKind kind,
    String? shiftId,
    required bool skipExisting,
    required bool publishImmediately,
  }) onCommit;

  @override
  State<AddToRosterFlow> createState() => _AddToRosterFlowState();
}

class _AddToRosterFlowState extends State<AddToRosterFlow> {
  int _step = 0;
  final _search = TextEditingController();
  String _query = '';
  String _departmentFilter = '';
  final Set<String> _selectedEmployees = {};

  late RosterEntryKind _kind = RosterEntryKind.shift;
  late String? _shiftId = widget.initialShiftId ?? (widget.shifts.isNotEmpty ? widget.shifts.first.id : null);

  late String _weekStart = widget.initialDate != null ? mondayOfIso(widget.initialDate!) : widget.initialWeekStart;
  late final Set<String> _selectedDates = {if (widget.initialDate != null) widget.initialDate!};
  bool _skipExisting = true;
  bool _publishImmediately = false;
  bool _submitting = false;
  String? _error;

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  List<Employee> get _filteredEmployees {
    final q = _query.trim().toLowerCase();
    return [
      for (final e in widget.employees)
        if (_departmentFilter.isEmpty || (widget.details[e.id]?.department ?? '') == _departmentFilter)
          if (q.isEmpty || e.fullName.toLowerCase().contains(q) || e.employeeCode.toLowerCase().contains(q)) e,
    ];
  }

  List<String> get _weekDates => [for (var i = 0; i < 7; i++) addDaysIso(_weekStart, i)];

  Map<(String, String), RosterEntry> get _existingMap => {
        for (final e in widget.existingEntries) (e.employeeId, e.date): e,
      };

  int _conflictCount() {
    final map = _existingMap;
    var count = 0;
    for (final empId in _selectedEmployees) {
      for (final d in _selectedDates) {
        if (map.containsKey((empId, d))) count++;
      }
    }
    return count;
  }

  int _plannedEntryCount() {
    final total = _selectedEmployees.length * _selectedDates.length;
    return _skipExisting ? total - _conflictCount() : total;
  }

  Future<void> _submit() async {
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      await widget.onCommit(
        employeeIds: _selectedEmployees.toList(),
        dates: _selectedDates.toList()..sort(),
        kind: _kind,
        shiftId: _kind == RosterEntryKind.weekOff ? null : _shiftId,
        skipExisting: _skipExisting,
        publishImmediately: _publishImmediately,
      );
      if (mounted) Navigator.of(context).pop(true);
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? describeApiError(e) : 'Could not add entries.');
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  bool get _canContinue => switch (_step) {
        0 => _selectedEmployees.isNotEmpty,
        1 => _kind == RosterEntryKind.weekOff || (_shiftId != null && _shiftId!.isNotEmpty),
        2 => _selectedDates.isNotEmpty,
        _ => _plannedEntryCount() > 0 && !_submitting,
      };

  @override
  Widget build(BuildContext context) {
    final planned = _plannedEntryCount();
    final headerRight = switch (_step) {
      0 => TextButton(
          onPressed: _selectedEmployees.isEmpty ? null : () => setState(() => _selectedEmployees.clear()),
          child: const Text('Clear', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
        ),
      1 => Padding(
          padding: const EdgeInsets.only(right: 12),
          child: Text('${_selectedEmployees.length} people', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: RColors.textSecondary, fontFeatures: [FontFeature.tabularFigures()])),
        ),
      _ => Padding(
          padding: const EdgeInsets.only(right: 12),
          child: Text('$planned ${planned == 1 ? 'entry' : 'entries'}', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: RColors.primary, fontFeatures: [FontFeature.tabularFigures()])),
        ),
    };

    return Scaffold(
      backgroundColor: RColors.canvas,
      appBar: AppBar(
        backgroundColor: RColors.surface,
        surfaceTintColor: Colors.transparent,
        leading: IconButton(
          tooltip: _step == 0 ? 'Close' : 'Back',
          constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
          icon: AppIconView(_step == 0 ? AppIcon.close : AppIcon.arrowBack, color: RColors.textPrimary),
          onPressed: _submitting ? null : () => _step == 0 ? Navigator.of(context).pop(false) : setState(() => _step--),
        ),
        title: const Text('Add to roster', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
        actions: [headerRight],
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(44),
          child: Column(children: [
            _StepperBar(currentStep: _step),
            const Divider(height: 1, color: RColors.border),
          ]),
        ),
      ),
      body: switch (_step) {
        0 => _buildPeopleStep(),
        1 => _buildShiftStep(),
        2 => _buildDaysStep(),
        _ => _buildReviewStep(planned),
      },
      bottomNavigationBar: Container(
        decoration: const BoxDecoration(color: RColors.surface, border: Border(top: BorderSide(color: RColors.border))),
        padding: EdgeInsets.fromLTRB(16, 12, 16, 12 + MediaQuery.paddingOf(context).bottom),
        child: SizedBox(
          height: 48,
          child: FilledButton(
            onPressed: _canContinue
                ? () {
                    if (_step < 3) {
                      setState(() => _step++);
                    } else {
                      _submit();
                    }
                  }
                : null,
            style: FilledButton.styleFrom(
              backgroundColor: RColors.primary,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
            ),
            child: Text(
              _step < 3
                  ? 'Continue'
                  : (_submitting
                      ? 'Saving…'
                      : (_publishImmediately ? 'Publish $planned ${planned == 1 ? 'entry' : 'entries'}' : 'Add $planned ${planned == 1 ? 'draft' : 'drafts'}')),
              style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, fontFeatures: [FontFeature.tabularFigures()]),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildPeopleStep() {
    final visible = _filteredEmployees;
    final allSelected = visible.isNotEmpty && visible.every((e) => _selectedEmployees.contains(e.id));
    final deptNames = <String>{
      for (final e in widget.employees)
        if ((widget.details[e.id]?.department ?? '').isNotEmpty) widget.details[e.id]!.department!,
    }.toList()
      ..sort();

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Text('Who is this for?', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
        const SizedBox(height: 4),
        const Text('Select one or more team members to roster.', style: TextStyle(fontSize: 14, color: RColors.textSecondary)),
        const SizedBox(height: 12),
        TextField(
          controller: _search,
          decoration: InputDecoration(
            hintText: 'Search name or employee code',
            prefixIcon: const AppIconView(AppIcon.search, color: RColors.textMuted),
            filled: true,
            fillColor: RColors.surface,
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: RColors.border)),
            enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: RColors.border)),
          ),
          onChanged: (v) => setState(() => _query = v),
        ),
        if (deptNames.isNotEmpty) ...[
          const SizedBox(height: 12),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(children: [
              _FilterPill(label: 'All', selected: _departmentFilter.isEmpty, onTap: () => setState(() => _departmentFilter = '')),
              for (final d in deptNames)
                Padding(
                  padding: const EdgeInsets.only(left: 8),
                  child: _FilterPill(label: d, selected: _departmentFilter == d, onTap: () => setState(() => _departmentFilter = d)),
                ),
            ]),
          ),
        ],
        const SizedBox(height: 12),
        Row(children: [
          Text('${_selectedEmployees.length} selected', style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: RColors.textSecondary, fontFeatures: [FontFeature.tabularFigures()])),
          const Spacer(),
          TextButton(
            onPressed: visible.isEmpty
                ? null
                : () => setState(() {
                      if (allSelected) {
                        for (final e in visible) {
                          _selectedEmployees.remove(e.id);
                        }
                      } else {
                        for (final e in visible) {
                          _selectedEmployees.add(e.id);
                        }
                      }
                    }),
            child: Text(allSelected ? 'Deselect all' : 'Select all', style: const TextStyle(fontWeight: FontWeight.w600)),
          ),
        ]),
        const SizedBox(height: 4),
        for (final e in visible)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: RosterCard(
              padding: EdgeInsets.zero,
              onTap: () => setState(() {
                _selectedEmployees.contains(e.id) ? _selectedEmployees.remove(e.id) : _selectedEmployees.add(e.id);
              }),
              child: ConstrainedBox(
                constraints: const BoxConstraints(minHeight: 56),
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                  child: Row(children: [
                    Checkbox(
                      value: _selectedEmployees.contains(e.id),
                      activeColor: RColors.primary,
                      onChanged: (_) => setState(() {
                        _selectedEmployees.contains(e.id) ? _selectedEmployees.remove(e.id) : _selectedEmployees.add(e.id);
                      }),
                    ),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(e.fullName.isEmpty ? e.employeeCode : e.fullName, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                        Text(
                          [e.employeeCode, widget.details[e.id]?.department].whereType<String>().where((s) => s.isNotEmpty).join(' · '),
                          style: const TextStyle(fontSize: 12, color: RColors.textSecondary),
                        ),
                      ]),
                    ),
                  ]),
                ),
              ),
            ),
          ),
      ],
    );
  }

  Widget _buildShiftStep() {
    final targetDate = widget.initialDate ?? _weekStart;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Text('What are they working?', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
        const SizedBox(height: 4),
        const Text('Pick an entry kind and shift.', style: TextStyle(fontSize: 14, color: RColors.textSecondary)),
        const SizedBox(height: 14),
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
                  onTap: () => setState(() => _kind = k),
                  child: Container(
                    constraints: const BoxConstraints(minHeight: 48),
                    alignment: Alignment.center,
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 10),
                    decoration: BoxDecoration(
                      color: _kind == k ? RColors.primarySoft : RColors.surface,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: _kind == k ? RColors.primary : RColors.border),
                    ),
                    child: Text(label, textAlign: TextAlign.center, style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: _kind == k ? RColors.primary : RColors.textPrimary)),
                  ),
                ),
              ),
            ),
        ]),
        if (_kind != RosterEntryKind.weekOff) ...[
          const SizedBox(height: 16),
          for (final s in widget.shifts) ...[
            Builder(builder: (context) {
              final assigned = widget.existingEntries.where((e) => e.date == targetDate && !e.isWeekOff && e.shiftId == s.id).length;
              final min = s.minStaff;
              final selected = _shiftId == s.id;
              return Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: InkWell(
                  borderRadius: BorderRadius.circular(12),
                  onTap: () => setState(() => _shiftId = s.id),
                  child: Container(
                    constraints: const BoxConstraints(minHeight: 64),
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: selected ? RColors.primarySoft : RColors.surface,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: selected ? RColors.primary : RColors.border),
                    ),
                    child: Row(children: [
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          RosterShiftBadge(shift: s),
                          const SizedBox(height: 6),
                          Text(
                            min != null ? '$assigned / $min assigned on ${formatRosterDay(targetDate)}' : '$assigned assigned on ${formatRosterDay(targetDate)}',
                            style: const TextStyle(fontSize: 12, color: RColors.textSecondary, fontFeatures: [FontFeature.tabularFigures()]),
                          ),
                        ]),
                      ),
                      Container(
                        width: 22,
                        height: 22,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          border: Border.all(color: selected ? RColors.primary : RColors.textMuted, width: selected ? 6.5 : 1.5),
                        ),
                      ),
                    ]),
                  ),
                ),
              );
            }),
          ],
        ],
      ],
    );
  }

  Widget _buildDaysStep() {
    final days = _weekDates;
    final conflicts = _conflictCount();
    final activeShift = widget.shifts.where((s) => s.id == _shiftId).firstOrNull;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        const Text('Which days?', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
        const SizedBox(height: 10),
        Row(children: [
          IconButton(
            tooltip: 'Previous week',
            constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
            icon: const AppIconView(AppIcon.chevronLeft, color: RColors.textSecondary),
            onPressed: () => setState(() => _weekStart = addDaysIso(_weekStart, -7)),
          ),
          Expanded(
            child: Text(
              formatRosterWeekRange(_weekStart),
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary, fontFeatures: [FontFeature.tabularFigures()]),
            ),
          ),
          IconButton(
            tooltip: 'Next week',
            constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
            icon: const AppIconView(AppIcon.chevronRight, color: RColors.textSecondary),
            onPressed: () => setState(() => _weekStart = addDaysIso(_weekStart, 7)),
          ),
        ]),
        const SizedBox(height: 8),
        Wrap(spacing: 8, runSpacing: 8, children: [
          _PresetButton(label: 'Weekdays', onTap: () => setState(() => _selectedDates..clear()..addAll(days.take(5)))),
          _PresetButton(label: 'Mon–Sat', onTap: () => setState(() => _selectedDates..clear()..addAll(days.take(6)))),
          _PresetButton(label: 'Full week', onTap: () => setState(() => _selectedDates..clear()..addAll(days))),
          _PresetButton(label: 'Clear', onTap: () => setState(_selectedDates.clear)),
        ]),
        const SizedBox(height: 12),
        if (conflicts > 0) ...[
          Container(
            padding: const EdgeInsets.all(12),
            margin: const EdgeInsets.only(bottom: 12),
            decoration: BoxDecoration(color: RColors.draftBg, borderRadius: BorderRadius.circular(12), border: Border.all(color: const Color(0xFFFCD34D))),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                const AppIconView(AppIcon.warning, size: AppIconSize.md, color: RColors.draftFg),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    '$conflicts existing ${conflicts == 1 ? 'entry overlaps' : 'entries overlap'} with this selection.',
                    style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: Color(0xFF78350F), fontFeatures: [FontFeature.tabularFigures()]),
                  ),
                ),
              ]),
              SwitchListTile(
                dense: true,
                contentPadding: EdgeInsets.zero,
                title: const Text('Skip days with existing entries', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                value: _skipExisting,
                activeColor: RColors.primary,
                onChanged: (v) => setState(() => _skipExisting = v),
              ),
            ]),
          ),
        ],
        for (final d in days)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Builder(builder: (context) {
              final selected = _selectedDates.contains(d);
              final assigned = activeShift == null
                  ? 0
                  : widget.existingEntries.where((e) => e.date == d && !e.isWeekOff && e.shiftId == activeShift.id).length;
              final min = activeShift?.minStaff;
              return RosterCard(
                padding: EdgeInsets.zero,
                onTap: () => setState(() => selected ? _selectedDates.remove(d) : _selectedDates.add(d)),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(minHeight: 54),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                    child: Row(children: [
                      Checkbox(
                        value: selected,
                        activeColor: RColors.primary,
                        onChanged: (_) => setState(() => selected ? _selectedDates.remove(d) : _selectedDates.add(d)),
                      ),
                      const SizedBox(width: 6),
                      Expanded(child: Text(formatRosterDay(d), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary))),
                      if (_kind != RosterEntryKind.weekOff && activeShift != null)
                        min != null && assigned < min
                            ? RosterStatusBadge(kind: RosterChipKind.understaffed, label: '$assigned/$min · Needs ${min - assigned}')
                            : Text(
                                min != null ? '$assigned/$min' : '$assigned assigned',
                                style: const TextStyle(fontSize: 12, color: RColors.textSecondary, fontFeatures: [FontFeature.tabularFigures()]),
                              ),
                    ]),
                  ),
                ),
              );
            }),
          ),
      ],
    );
  }

  Widget _buildReviewStep(int planned) {
    final activeShift = widget.shifts.where((s) => s.id == _shiftId).firstOrNull;
    final people = [for (final e in widget.employees) if (_selectedEmployees.contains(e.id)) e];
    final sortedDates = _selectedDates.toList()..sort();
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        RosterCard(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(
              '${people.length} ${people.length == 1 ? 'person' : 'people'} × ${sortedDates.length} ${sortedDates.length == 1 ? 'day' : 'days'}',
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: RColors.textPrimary, fontFeatures: [FontFeature.tabularFigures()]),
            ),
            const SizedBox(height: 8),
            RosterShiftBadge(
              shift: _kind == RosterEntryKind.weekOff ? null : activeShift,
              isWeekOff: _kind == RosterEntryKind.weekOff,
              isHolidayWorking: _kind == RosterEntryKind.holidayDuty,
            ),
            const SizedBox(height: 10),
            Text(
              '$planned ${planned == 1 ? 'entry' : 'entries'} will be created${_skipExisting && _conflictCount() > 0 ? ' (${_conflictCount()} existing skipped)' : ''}.',
              style: const TextStyle(fontSize: 13, color: RColors.textSecondary, fontFeatures: [FontFeature.tabularFigures()]),
            ),
          ]),
        ),
        const SizedBox(height: 12),
        RosterCard(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
          child: SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('Publish immediately', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
            subtitle: Text(
              _publishImmediately ? 'Employees will see these shifts as Live right away.' : 'Saves as Draft so you can review before publishing.',
              style: const TextStyle(fontSize: 12, color: RColors.textSecondary),
            ),
            value: _publishImmediately,
            activeColor: RColors.primary,
            onChanged: (v) => setState(() => _publishImmediately = v),
          ),
        ),
        const SizedBox(height: 16),
        const Text('PER-PERSON BREAKDOWN', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, letterSpacing: 0.5, color: RColors.textSecondary)),
        const SizedBox(height: 8),
        for (final p in people)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: RosterCard(
              child: Row(children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(p.fullName.isEmpty ? p.employeeCode : p.fullName, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                    const SizedBox(height: 2),
                    Text(
                      sortedDates.map(formatRosterDay).join(', '),
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontSize: 12, color: RColors.textSecondary),
                    ),
                  ]),
                ),
                const SizedBox(width: 8),
                RosterStatusBadge(kind: _publishImmediately ? RosterChipKind.live : RosterChipKind.draft),
              ]),
            ),
          ),
        if (_error != null) ...[
          const SizedBox(height: 8),
          Text(_error!, style: const TextStyle(fontSize: 13, color: RColors.understaffedFg)),
        ],
      ],
    );
  }
}

class _StepperBar extends StatelessWidget {
  const _StepperBar({required this.currentStep});
  final int currentStep;

  @override
  Widget build(BuildContext context) {
    const labels = ['1 People', '2 Shift', '3 Days', '4 Review'];
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 4, 16, 10),
      child: Row(children: [
        for (var i = 0; i < labels.length; i++)
          Expanded(
            child: Padding(
              padding: EdgeInsets.only(right: i == labels.length - 1 ? 0 : 6),
              child: Column(children: [
                Container(
                  height: 6,
                  decoration: BoxDecoration(
                    color: i <= currentStep ? RColors.primary : RColors.border,
                    borderRadius: BorderRadius.circular(999),
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  labels[i],
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: i == currentStep ? FontWeight.w700 : FontWeight.w500,
                    color: i <= currentStep ? RColors.primary : RColors.textSecondary,
                  ),
                ),
              ]),
            ),
          ),
      ]),
    );
  }
}

class _FilterPill extends StatelessWidget {
  const _FilterPill({required this.label, required this.selected, required this.onTap});
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => InkWell(
        borderRadius: BorderRadius.circular(999),
        onTap: onTap,
        child: Container(
          constraints: const BoxConstraints(minHeight: 40),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
          decoration: BoxDecoration(
            color: selected ? RColors.primarySoft : RColors.surface,
            borderRadius: BorderRadius.circular(999),
            border: Border.all(color: selected ? RColors.primary : RColors.border),
          ),
          child: Text(label, style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: selected ? RColors.primary : RColors.textPrimary)),
        ),
      );
}

class _PresetButton extends StatelessWidget {
  const _PresetButton({required this.label, required this.onTap});
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => InkWell(
        borderRadius: BorderRadius.circular(10),
        onTap: onTap,
        child: Container(
          constraints: const BoxConstraints(minHeight: 44),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          decoration: BoxDecoration(
            color: RColors.surface,
            borderRadius: BorderRadius.circular(10),
            border: Border.all(color: RColors.border),
          ),
          child: Text(label, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
        ),
      );
}
