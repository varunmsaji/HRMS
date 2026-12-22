import 'package:flutter/material.dart';

import '../../../../core/icons/app_icon.dart';
import '../../../../core/icons/app_icon_widget.dart';
import '../../domain/roster_views.dart';
import 'roster_tokens.dart';

/// Bottom sheet confirming publication of all draft roster entries in the active week.
class PublishConfirmationSheet extends StatelessWidget {
  const PublishConfirmationSheet({
    super.key,
    required this.drafts,
    required this.shiftsById,
    required this.weekRangeLabel,
    required this.understaffedSummary,
    required this.onConfirm,
  });

  final List<RosterEntry> drafts;
  final Map<String, RosterShift> shiftsById;
  final String weekRangeLabel;
  final List<String> understaffedSummary;
  final Future<void> Function() onConfirm;

  @override
  Widget build(BuildContext context) {
    final peopleCount = drafts.map((e) => e.employeeId).toSet().length;
    final byShift = <String, int>{};
    var weekOffCount = 0;
    for (final d in drafts) {
      if (d.isWeekOff) {
        weekOffCount++;
      } else if (d.shiftId != null) {
        byShift[d.shiftId!] = (byShift[d.shiftId!] ?? 0) + 1;
      }
    }

    return _PublishBody(
      draftCount: drafts.length,
      peopleCount: peopleCount,
      weekRangeLabel: weekRangeLabel,
      byShift: byShift,
      weekOffCount: weekOffCount,
      shiftsById: shiftsById,
      understaffedSummary: understaffedSummary,
      onConfirm: onConfirm,
    );
  }
}

class _PublishBody extends StatefulWidget {
  const _PublishBody({
    required this.draftCount,
    required this.peopleCount,
    required this.weekRangeLabel,
    required this.byShift,
    required this.weekOffCount,
    required this.shiftsById,
    required this.understaffedSummary,
    required this.onConfirm,
  });

  final int draftCount;
  final int peopleCount;
  final String weekRangeLabel;
  final Map<String, int> byShift;
  final int weekOffCount;
  final Map<String, RosterShift> shiftsById;
  final List<String> understaffedSummary;
  final Future<void> Function() onConfirm;

  @override
  State<_PublishBody> createState() => _PublishBodyState();
}

class _PublishBodyState extends State<_PublishBody> {
  bool _publishing = false;

  Future<void> _submit() async {
    setState(() => _publishing = true);
    try {
      await widget.onConfirm();
      if (mounted) Navigator.of(context).pop(true);
    } finally {
      if (mounted) setState(() => _publishing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final count = widget.draftCount;
    return SafeArea(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 8, 12),
            child: Row(children: [
              Expanded(
                child: Wrap(spacing: 8, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
                  Text(
                    'Publish $count ${count == 1 ? 'draft' : 'drafts'}?',
                    style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: RColors.textPrimary, fontFeatures: [FontFeature.tabularFigures()]),
                  ),
                  const RosterStatusBadge(kind: RosterChipKind.draft),
                ]),
              ),
              IconButton(
                onPressed: _publishing ? null : () => Navigator.of(context).pop(false),
                tooltip: 'Close',
                constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                icon: const AppIconView(AppIcon.close, color: RColors.textSecondary),
              ),
            ]),
          ),
          const Divider(height: 1, color: RColors.border),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text.rich(
                  TextSpan(
                    style: const TextStyle(fontSize: 14, color: RColors.textSecondary, height: 1.45),
                    children: [
                      TextSpan(text: 'These $count ${count == 1 ? 'entry' : 'entries'} for '),
                      TextSpan(text: widget.weekRangeLabel, style: const TextStyle(fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                      const TextSpan(text: ' will become '),
                      const TextSpan(text: 'Live', style: TextStyle(fontWeight: FontWeight.w700, color: RColors.liveFg)),
                      TextSpan(text: ' and visible to ${widget.peopleCount} team ${widget.peopleCount == 1 ? 'member' : 'members'}.'),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: RColors.surfaceDim,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: RColors.border),
                  ),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Text(
                      'INCLUDED IN THIS PUBLISH',
                      style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, letterSpacing: 0.5, color: RColors.textSecondary),
                    ),
                    const SizedBox(height: 10),
                    Wrap(spacing: 8, runSpacing: 8, children: [
                      for (final e in widget.byShift.entries)
                        _BreakdownChip(
                          shift: widget.shiftsById[e.key],
                          label: '${e.value} ${widget.shiftsById[e.key]?.name ?? 'Shift'}',
                        ),
                      if (widget.weekOffCount > 0)
                        _BreakdownChip(isWeekOff: true, label: '${widget.weekOffCount} Week off'),
                    ]),
                  ]),
                ),
                if (widget.understaffedSummary.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: const Color(0xFFFFFBEB),
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: const Color(0xFFFCD34D)),
                    ),
                    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      const Padding(
                        padding: EdgeInsets.only(top: 1),
                        child: AppIconView(AppIcon.warning, size: AppIconSize.md, color: RColors.draftFg),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          '${widget.understaffedSummary.length} ${widget.understaffedSummary.length == 1 ? 'shift remains' : 'shifts remain'} understaffed after publishing (${widget.understaffedSummary.take(2).join(', ')}). You can still fill them anytime.',
                          style: const TextStyle(fontSize: 14, color: Color(0xFF78350F)),
                        ),
                      ),
                    ]),
                  ),
                ],
              ],
            ),
          ),
          const Divider(height: 1, color: RColors.border),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
            child: Row(children: [
              SizedBox(
                height: 48,
                child: OutlinedButton(
                  onPressed: _publishing ? null : () => Navigator.of(context).pop(false),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: RColors.textPrimary,
                    side: const BorderSide(color: RColors.border),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                  ),
                  child: const Text('Cancel', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: SizedBox(
                  height: 48,
                  child: FilledButton(
                    onPressed: _publishing ? null : _submit,
                    style: FilledButton.styleFrom(
                      backgroundColor: RColors.primary,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                    child: Text(
                      _publishing ? 'Publishing…' : 'Publish $count ${count == 1 ? 'draft' : 'drafts'}',
                      style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, fontFeatures: [FontFeature.tabularFigures()]),
                    ),
                  ),
                ),
              ),
            ]),
          ),
        ],
      ),
    );
  }
}

class _BreakdownChip extends StatelessWidget {
  const _BreakdownChip({this.shift, this.isWeekOff = false, required this.label});
  final RosterShift? shift;
  final bool isWeekOff;
  final String label;

  @override
  Widget build(BuildContext context) {
    final v = isWeekOff ? const ShiftVisual(bg: RColors.weekOffBg, fg: RColors.weekOffFg, isNight: false) : visualForShift(shift);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(color: v.bg, borderRadius: BorderRadius.circular(8)),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        if (v.isNight) ...[
          AppIconView(AppIcon.nightShift, size: AppIconSize.xs, color: v.fg),
          const SizedBox(width: 4),
        ],
        Text(label, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: v.fg, fontFeatures: const [FontFeature.tabularFigures()])),
      ]),
    );
  }
}
