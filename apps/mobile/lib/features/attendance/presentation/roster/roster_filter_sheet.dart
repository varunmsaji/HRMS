import 'package:flutter/material.dart';

import '../../../../core/forms/form_spec.dart';
import '../../../../core/icons/app_icon.dart';
import '../../../../core/icons/app_icon_widget.dart';
import '../../domain/roster_views.dart';
import 'roster_tokens.dart';

/// Filter bottom sheet for the Shift Roster module.
class RosterFilterSheet extends StatefulWidget {
  const RosterFilterSheet({
    super.key,
    required this.initial,
    required this.branches,
    required this.departments,
    required this.shifts,
    required this.countMatches,
  });

  final RosterFilterState initial;
  final List<Choice> branches;
  final List<Choice> departments;
  final List<RosterShift> shifts;
  final int Function(RosterFilterState state) countMatches;

  @override
  State<RosterFilterSheet> createState() => _RosterFilterSheetState();
}

class _RosterFilterSheetState extends State<RosterFilterSheet> {
  late RosterFilterState _state = widget.initial;
  late final TextEditingController _search = TextEditingController(text: widget.initial.query);

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  void _clear() {
    _search.clear();
    setState(() => _state = const RosterFilterState());
  }

  @override
  Widget build(BuildContext context) {
    final matchCount = widget.countMatches(_state);
    return SafeArea(
      child: DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.78,
        minChildSize: 0.5,
        maxChildSize: 0.92,
        builder: (context, scroll) => Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 4, 8, 12),
              child: Row(children: [
                const Expanded(child: Text('Filter roster', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: RColors.textPrimary))),
                IconButton(
                  onPressed: () => Navigator.of(context).pop(),
                  tooltip: 'Close',
                  constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                  icon: const AppIconView(AppIcon.close, color: RColors.textSecondary),
                ),
              ]),
            ),
            const Divider(height: 1, color: RColors.borderSubtle),
            Expanded(
              child: ListView(
                controller: scroll,
                padding: const EdgeInsets.all(16),
                children: [
                  TextField(
                    controller: _search,
                    decoration: InputDecoration(
                      hintText: 'Search name or employee code',
                      prefixIcon: const AppIconView(AppIcon.search, color: RColors.textMuted),
                      filled: true,
                      fillColor: RColors.surface,
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: RColors.border)),
                      enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: RColors.border)),
                      focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: RColors.primary, width: 1.75)),
                    ),
                    onChanged: (v) => setState(() => _state = _state.copyWith(query: v)),
                  ),
                  if (widget.branches.isNotEmpty) ...[
                    const SizedBox(height: 20),
                    const Text('Branch', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                    const SizedBox(height: 8),
                    Wrap(spacing: 8, runSpacing: 8, children: [
                      _ChipOption(
                        label: 'All',
                        selected: _state.branchId.isEmpty,
                        onTap: () => setState(() => _state = _state.copyWith(branchId: '')),
                      ),
                      for (final b in widget.branches)
                        _ChipOption(
                          label: b.label,
                          selected: _state.branchId == b.value,
                          onTap: () => setState(() => _state = _state.copyWith(branchId: b.value)),
                        ),
                    ]),
                  ],
                  if (widget.departments.isNotEmpty) ...[
                    const SizedBox(height: 20),
                    const Text('Department', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                    const SizedBox(height: 8),
                    Wrap(spacing: 8, runSpacing: 8, children: [
                      _ChipOption(
                        label: 'All',
                        selected: _state.departmentId.isEmpty,
                        onTap: () => setState(() => _state = _state.copyWith(departmentId: '')),
                      ),
                      for (final d in widget.departments)
                        _ChipOption(
                          label: d.label,
                          selected: _state.departmentId == d.value,
                          onTap: () => setState(() => _state = _state.copyWith(departmentId: d.value)),
                        ),
                    ]),
                  ],
                  if (widget.shifts.isNotEmpty) ...[
                    const SizedBox(height: 20),
                    const Text('Shift', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                    const SizedBox(height: 8),
                    Wrap(spacing: 8, runSpacing: 8, children: [
                      for (final s in widget.shifts)
                        _ChipOption(
                          label: s.name,
                          selected: _state.shiftIds.contains(s.id),
                          onTap: () {
                            final next = {..._state.shiftIds};
                            next.contains(s.id) ? next.remove(s.id) : next.add(s.id);
                            setState(() => _state = _state.copyWith(shiftIds: next));
                          },
                        ),
                    ]),
                  ],
                  const SizedBox(height: 20),
                  const Text('Show', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                  const SizedBox(height: 8),
                  Container(
                    padding: const EdgeInsets.all(4),
                    decoration: BoxDecoration(
                      color: RColors.surfaceContainer,
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Row(children: [
                      for (final (vis, label) in const [
                        (RosterVisibility.everyone, 'Everyone'),
                        (RosterVisibility.onlyRostered, 'Only rostered'),
                        (RosterVisibility.onlyDrafts, 'Only drafts'),
                      ])
                        Expanded(
                          child: InkWell(
                            borderRadius: BorderRadius.circular(8),
                            onTap: () => setState(() => _state = _state.copyWith(visibility: vis)),
                            child: Container(
                              constraints: const BoxConstraints(minHeight: 44),
                              alignment: Alignment.center,
                              decoration: BoxDecoration(
                                color: _state.visibility == vis ? RColors.surface : Colors.transparent,
                                borderRadius: BorderRadius.circular(8),
                              ),
                              child: Text(
                                label,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: TextStyle(
                                  fontSize: 12,
                                  fontWeight: _state.visibility == vis ? FontWeight.w700 : FontWeight.w500,
                                  color: _state.visibility == vis ? RColors.primary : RColors.textSecondary,
                                ),
                              ),
                            ),
                          ),
                        ),
                    ]),
                  ),
                ],
              ),
            ),
            const Divider(height: 1, color: RColors.border),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
              child: Row(children: [
                SizedBox(
                  height: 48,
                  child: TextButton(
                    onPressed: _state.isActive ? _clear : null,
                    child: const Text('Clear all', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: SizedBox(
                    height: 48,
                    child: FilledButton(
                      onPressed: () => Navigator.of(context).pop(_state),
                      style: FilledButton.styleFrom(
                        backgroundColor: RColors.primary,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                      ),
                      child: Text(
                        'Show $matchCount ${matchCount == 1 ? 'person' : 'people'}',
                        style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, fontFeatures: [FontFeature.tabularFigures()]),
                      ),
                    ),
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

class _ChipOption extends StatelessWidget {
  const _ChipOption({required this.label, required this.selected, required this.onTap});
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Container(
          constraints: const BoxConstraints(minHeight: 44),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            color: selected ? RColors.primarySoft : RColors.surface,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: selected ? RColors.primary : RColors.border),
          ),
          child: Text(
            label,
            style: TextStyle(
              fontSize: 14,
              fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
              color: selected ? RColors.primary : RColors.textPrimary,
            ),
          ),
        ),
      );
}
