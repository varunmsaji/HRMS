import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/icons/app_icon.dart';
import '../../../../core/icons/app_icon_widget.dart';
import '../../../profile/data/employee_repository.dart';
import '../../data/roster_repository.dart';
import '../../domain/roster_views.dart';
import 'edit_entry_sheet.dart';
import 'roster_tokens.dart';

/// Monthly calendar grid for one employee with color-coded shift bars and selected-day detail.
class PersonMonthView extends ConsumerStatefulWidget {
  const PersonMonthView({
    super.key,
    required this.employee,
    required this.shifts,
    required this.initialMonth,
    this.canManage = true,
  });

  final Employee employee;
  final List<RosterShift> shifts;
  final DateTime initialMonth;
  final bool canManage;

  @override
  ConsumerState<PersonMonthView> createState() => _PersonMonthViewState();
}

class _PersonMonthViewState extends ConsumerState<PersonMonthView> {
  late int _year = widget.initialMonth.year;
  late int _month = widget.initialMonth.month;
  late String _selectedIso = isoDate(widget.initialMonth);
  List<RosterEntry> _entries = const [];
  bool _loading = true;
  ApiError? _error;
  bool _changed = false;

  Map<String, RosterShift> get _shiftsById => {for (final s in widget.shifts) s.id: s};

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final from = isoDate(DateTime.utc(_year, _month, 1));
    final to = isoDate(DateTime.utc(_year, _month + 1, 0));
    try {
      final res = await ref.read(rosterRepositoryProvider).listEntries(from, to);
      if (!mounted) return;
      setState(() {
        _entries = [for (final e in res.entries) if (e.employeeId == widget.employee.id) e];
      });
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Could not load month.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _shiftMonth(int delta) {
    final next = DateTime.utc(_year, _month + delta, 1);
    setState(() {
      _year = next.year;
      _month = next.month;
      _selectedIso = isoDate(next);
    });
    _load();
  }

  Future<void> _editDay(RosterEntry? existing) async {
    final repo = ref.read(rosterRepositoryProvider);
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: RColors.surface,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (_) => EditEntrySheet(
        employee: widget.employee,
        date: _selectedIso,
        existing: existing,
        shifts: widget.shifts,
        onSave: ({required kind, shiftId}) async {
          await repo.saveEntry(
            employeeId: widget.employee.id,
            date: _selectedIso,
            existing: existing,
            shiftId: shiftId,
            isWeekOff: kind == RosterEntryKind.weekOff,
            isHolidayWorking: kind == RosterEntryKind.holidayDuty,
            publish: false,
          );
        },
        onDelete: () async {
          if (existing != null) await repo.deleteEntry(existing);
        },
      ),
    );
    if (saved == true) {
      _changed = true;
      await _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final name = widget.employee.fullName.isEmpty ? widget.employee.employeeCode : widget.employee.fullName;
    final byDate = {for (final e in _entries) e.date: e};
    final shiftCount = _entries.where((e) => !e.isWeekOff && e.shiftId != null).length;
    final offCount = _entries.where((e) => e.isWeekOff).length;
    final draftCount = _entries.where((e) => e.isDraft).length;

    final firstDay = DateTime.utc(_year, _month, 1);
    final daysInMonth = DateTime.utc(_year, _month + 1, 0).day;
    final leadingBlanks = firstDay.weekday - 1;
    final selectedEntry = byDate[_selectedIso];

    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) Navigator.of(context).pop(_changed);
      },
      child: Scaffold(
        backgroundColor: RColors.canvas,
        appBar: AppBar(
          backgroundColor: RColors.surface,
          surfaceTintColor: Colors.transparent,
          leading: IconButton(
            tooltip: 'Back',
            constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
            icon: const AppIconView(AppIcon.arrowBack, color: RColors.textPrimary),
            onPressed: () => Navigator.of(context).pop(_changed),
          ),
          title: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(name, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
            Text(widget.employee.employeeCode, style: const TextStyle(fontSize: 12, color: RColors.textSecondary)),
          ]),
          bottom: const PreferredSize(preferredSize: Size.fromHeight(1), child: Divider(height: 1, color: RColors.border)),
        ),
        body: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
                ? Center(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: RosterCard(
                        child: Column(mainAxisSize: MainAxisSize.min, children: [
                          Text(describeApiError(_error!), textAlign: TextAlign.center, style: const TextStyle(fontSize: 14, color: RColors.textSecondary)),
                          const SizedBox(height: 12),
                          SizedBox(height: 48, child: FilledButton(onPressed: _load, child: const Text('Retry'))),
                        ]),
                      ),
                    ),
                  )
                : ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      Row(children: [
                        _SummaryTile(label: 'Shifts', value: '$shiftCount'),
                        const SizedBox(width: 10),
                        _SummaryTile(label: 'Week offs', value: '$offCount'),
                        const SizedBox(width: 10),
                        _SummaryTile(label: 'Drafts', value: '$draftCount', highlight: draftCount > 0),
                      ]),
                      const SizedBox(height: 12),
                      RosterCard(
                        child: Column(children: [
                          Row(children: [
                            IconButton(
                              tooltip: 'Previous month',
                              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                              icon: const AppIconView(AppIcon.chevronLeft, color: RColors.textSecondary),
                              onPressed: () => _shiftMonth(-1),
                            ),
                            Expanded(
                              child: Text(
                                formatRosterMonthYear(_year, _month),
                                textAlign: TextAlign.center,
                                style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: RColors.textPrimary),
                              ),
                            ),
                            IconButton(
                              tooltip: 'Next month',
                              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                              icon: const AppIconView(AppIcon.chevronRight, color: RColors.textSecondary),
                              onPressed: () => _shiftMonth(1),
                            ),
                          ]),
                          const SizedBox(height: 8),
                          Row(children: [
                            for (final w in const ['M', 'T', 'W', 'T', 'F', 'S', 'S'])
                              Expanded(
                                child: Text(w, textAlign: TextAlign.center, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: RColors.textSecondary)),
                              ),
                          ]),
                          const SizedBox(height: 8),
                          GridView.builder(
                            shrinkWrap: true,
                            physics: const NeverScrollableScrollPhysics(),
                            itemCount: leadingBlanks + daysInMonth,
                            gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: 7, mainAxisSpacing: 6, crossAxisSpacing: 6, childAspectRatio: 0.85),
                            itemBuilder: (context, index) {
                              if (index < leadingBlanks) return const SizedBox.shrink();
                              final day = index - leadingBlanks + 1;
                              final iso = isoDate(DateTime.utc(_year, _month, day));
                              final entry = byDate[iso];
                              final selected = _selectedIso == iso;
                              final shift = entry?.shiftId == null ? null : _shiftsById[entry!.shiftId];
                              final barColor = entry == null
                                  ? null
                                  : (entry.isWeekOff
                                      ? RColors.weekOffFg
                                      : (entry.isHolidayWorking ? RColors.holidayFg : visualForShift(shift).fg));

                              return InkWell(
                                borderRadius: BorderRadius.circular(10),
                                onTap: () => setState(() => _selectedIso = iso),
                                child: Container(
                                  padding: const EdgeInsets.symmetric(vertical: 4, horizontal: 3),
                                  decoration: BoxDecoration(
                                    color: selected ? RColors.primarySoft : RColors.surfaceDim,
                                    borderRadius: BorderRadius.circular(10),
                                    border: Border.all(
                                      color: selected
                                          ? RColors.primary
                                          : (entry?.isDraft == true ? RColors.draftBorder : RColors.border),
                                      width: selected || entry?.isDraft == true ? 1.5 : 1,
                                    ),
                                  ),
                                  child: Column(
                                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                    children: [
                                      Text(
                                        '$day',
                                        style: TextStyle(
                                          fontSize: 12,
                                          fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                                          color: selected ? RColors.primary : RColors.textPrimary,
                                          fontFeatures: const [FontFeature.tabularFigures()],
                                        ),
                                      ),
                                      if (barColor != null)
                                        Container(
                                          height: 5,
                                          width: double.infinity,
                                          decoration: BoxDecoration(color: barColor, borderRadius: BorderRadius.circular(999)),
                                        )
                                      else
                                        const SizedBox(height: 5),
                                    ],
                                  ),
                                ),
                              );
                            },
                          ),
                        ]),
                      ),
                      const SizedBox(height: 12),
                      RosterCard(
                        child: Row(children: [
                          Expanded(
                            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                              Text(formatRosterDay(_selectedIso), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
                              const SizedBox(height: 8),
                              if (selectedEntry == null)
                                const Text('Not rostered on this day', style: TextStyle(fontSize: 13, color: RColors.textSecondary))
                              else
                                Wrap(spacing: 8, runSpacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
                                  RosterShiftBadge(
                                    shift: selectedEntry.shiftId == null ? null : _shiftsById[selectedEntry.shiftId],
                                    isWeekOff: selectedEntry.isWeekOff,
                                    isHolidayWorking: selectedEntry.isHolidayWorking,
                                  ),
                                  RosterStatusBadge(kind: selectedEntry.isDraft ? RosterChipKind.draft : RosterChipKind.live),
                                ]),
                            ]),
                          ),
                          if (widget.canManage)
                            SizedBox(
                              height: 48,
                              child: OutlinedButton(
                                onPressed: () => _editDay(selectedEntry),
                                style: OutlinedButton.styleFrom(
                                  foregroundColor: RColors.primary,
                                  side: const BorderSide(color: RColors.border),
                                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                                ),
                                child: Text(selectedEntry == null ? 'Assign' : 'Edit', style: const TextStyle(fontWeight: FontWeight.w600)),
                              ),
                            ),
                        ]),
                      ),
                    ],
                  ),
      ),
    );
  }
}

class _SummaryTile extends StatelessWidget {
  const _SummaryTile({required this.label, required this.value, this.highlight = false});
  final String label;
  final String value;
  final bool highlight;

  @override
  Widget build(BuildContext context) => Expanded(
        child: RosterCard(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(label, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: RColors.textSecondary)),
            const SizedBox(height: 2),
            Text(
              value,
              style: TextStyle(
                fontSize: 20,
                fontWeight: FontWeight.w700,
                color: highlight ? RColors.draftFg : RColors.textPrimary,
                fontFeatures: const [FontFeature.tabularFigures()],
              ),
            ),
          ]),
        ),
      );
}
