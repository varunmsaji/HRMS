import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/icons/app_icon.dart';
import '../../../core/api/api_error.dart' show describeApiError;
import '../../../core/requests/decision_center_view.dart';
import '../../../core/theme/employee_theme_scope.dart';
import '../../../core/format.dart';
import '../../../core/time.dart';
import '../../../core/widgets/ui.dart';
import '../../auth/state/auth_controller.dart';
import '../data/leave_repository.dart';
import '../domain/leave_decision_center.dart';
import 'leave_application_detail_screen.dart';

/// The approver's leave screen — mirrors the web `leave-application/decision-center.tsx`. Deciding
/// reuses the review step on the detail screen, so its rules (loss of pay, approver checks) stay in
/// one place.
class LeaveDecisionCenterPanel extends ConsumerStatefulWidget {
  const LeaveDecisionCenterPanel({super.key, this.now});

  /// Overrides the clock (tests). Null = now.
  final DateTime? now;

  @override
  ConsumerState<LeaveDecisionCenterPanel> createState() => _LeaveDecisionCenterPanelState();
}

class _LeaveDecisionCenterPanelState extends ConsumerState<LeaveDecisionCenterPanel> {
  final _selected = <String>{};
  bool _working = false;

  DateTime? get now => widget.now;

  /// Approves the ticked requests one after another, each through its own review dialog. Stops at
  /// the first one the reviewer cancels.
  Future<void> _approveSelected(BuildContext context, VoidCallback reload) async {
    final ids = _selected.toList();
    setState(() => _working = true);
    var done = 0;
    for (final id in ids) {
      if (!context.mounted) break;
      final ok = await _decideLeave(context, id, approve: true, toast: false);
      if (!ok) break;
      done++;
      if (mounted) setState(() => _selected.remove(id));
    }
    if (mounted) setState(() => _working = false);
    if (context.mounted && done > 0) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('$done leave application${done == 1 ? '' : 's'} approved.')));
    }
    reload();
  }

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(authControllerProvider).user?.employeeId;
    return DecisionCenterView<LeaveDecisionCenter>(
      tabs: const [('pending', 'Awaiting approval'), ('approved', 'Approved'), ('declined', 'Rejected or cancelled')],
      load: (tab) => ref.read(leaveRepositoryProvider).getDecisionCenter(tab),
      count: (d, tab) => d.counts[tab] ?? 0,
      forbiddenMessage: 'You do not have permission to review leave requests.',
      narrowHint: 'Use Team to filter further.',
      emptyIcon: Icons.event_busy_outlined,
      pendingHint: _swipeHint,
      stats: (d) {
        final byType = d.onLeaveTodayByType.map((t) => '${t.$2} ${t.$1.replaceFirst(RegExp(r' Leave$'), '')}').join(', ');
        return [
          DecisionStat('Awaiting your decision', '${d.pendingCount}', icon: AppIcon.pendingActions, needsAction: d.pendingCount > 0, note: d.oldestPendingAt == null ? 'Nothing waiting' : 'Oldest submitted ${relativeTime(d.oldestPendingAt!, now: now)}'),
          DecisionStat('On leave today', '${d.onLeaveToday}', icon: AppIcon.onLeaveToday, accent: const Color(0xFF8B5CF6), note: '${byType.isEmpty ? 'Everyone is in' : byType} · ${d.activeStaff} active staff'),
          DecisionStat('Approved starts, next 7 days', '${d.upcomingStarts7d}', icon: AppIcon.dateRange, note: d.peakDay == null ? 'No approved leave in the next 7 days' : 'Peak absence: ${d.peakDay} (${d.peakDayAway} away)'),
          DecisionStat('Staff available today', d.availablePct == null ? '—' : '${d.availablePct!.round()}%', icon: AppIcon.staffAvailable, accent: const Color(0xFF16A34A), note: '${d.onLeaveToday} of ${d.activeStaff} on leave'),
        ];
      },
      cards: (context, d, reload) => [
        if (_selected.isNotEmpty)
          Container(
            margin: const EdgeInsets.only(bottom: 8),
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: const Color(0xFFE2E8F0))),
            child: Row(children: [
              Expanded(child: Text('${_selected.length} selected', style: const TextStyle(fontWeight: FontWeight.w600))),
              TextButton(onPressed: _working ? null : () => setState(_selected.clear), child: const Text('Clear')),
              const SizedBox(width: 4),
              FilledButton(key: const ValueKey('approve_selected'), onPressed: _working ? null : () => _approveSelected(context, reload), child: Text('Approve (${_selected.length})')),
            ]),
          ),
        for (final item in d.items)
          if (item.isPending && item.employeeId != me)
            Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              InkWell(
                key: ValueKey('select:${item.id}'),
                onTap: _working ? null : () => setState(() => _selected.contains(item.id) ? _selected.remove(item.id) : _selected.add(item.id)),
                child: Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: Row(children: [
                    Icon(_selected.contains(item.id) ? Icons.check_box_rounded : Icons.check_box_outline_blank_rounded, size: 22, color: _selected.contains(item.id) ? const Color(0xFF2563EB) : const Color(0xFF94A3B8)),
                    const SizedBox(width: 8),
                    const Flexible(child: Text('Select for bulk approval', style: TextStyle(fontSize: 12, color: Color(0xFF64748B)))),
                  ]),
                ),
              ),
              _LeaveCard(item: item, canReview: true, now: now, reload: reload),
            ])
          else
            _LeaveCard(item: item, canReview: item.employeeId != me, now: now, reload: reload),
      ],
    );
  }
}

/// Approve or reject one application from a list: reads it (for its current version) and opens the
/// same review dialog as the detail screen, so loss-of-pay and approver rules are never skipped.
/// True once it was decided; false when the reader cancelled or the read failed.
Future<bool> _decideLeave(BuildContext context, String id, {required bool approve, bool toast = true}) async {
  final messenger = ScaffoldMessenger.of(context);
  final repo = ProviderScope.containerOf(context, listen: false).read(leaveRepositoryProvider);
  final LeaveApplication application;
  try {
    application = await repo.getLeaveApplication(id);
  } catch (e) {
    messenger.showSnackBar(SnackBar(content: Text(describeApiError(e))));
    return false;
  }
  if (!context.mounted) return false;
  final updated = await showLeaveReviewDialog(context, repo, application, approve: approve);
  if (updated == null) return false;
  if (toast) messenger.showSnackBar(SnackBar(content: Text(approve ? 'Leave application approved.' : 'Leave application rejected.')));
  return true;
}

const _swipeHint = 'Tip: swipe a request right to approve or left to reject. You are asked to confirm first.';

class _LeaveCard extends StatelessWidget {
  const _LeaveCard({required this.item, required this.canReview, required this.now, required this.reload});
  final LeaveDecisionItem item;
  final bool canReview;
  final DateTime? now;
  final VoidCallback reload;

  Future<void> _open(BuildContext context) async {
    await pushKeepingTheme<void>(context, (_) => LeaveApplicationDetailScreen(applicationId: item.id));
    reload();
  }

  /// Approve or reject from the card itself, with no detail screen in between (MOB-UX-014).
  Future<void> _decide(BuildContext context, {required bool approve}) async {
    if (await _decideLeave(context, item.id, approve: approve) && context.mounted) reload();
  }

  @override
  Widget build(BuildContext context) {
    final clash = item.clash;
    final paid = item.totalDays - item.lopDays;
    final negative = (item.postApprovalBalance ?? 0) < 0;
    final where = [item.designation, item.department].whereType<String>().join(' • ');
    return SwipeToDecide(
      id: item.id,
      enabled: item.isPending && canReview,
      approveLabel: 'Approve leave',
      onApprove: () => _decide(context, approve: true),
      onReject: () => _decide(context, approve: false),
      child: DecisionCardShell(
        header: DecisionCardHeader(
          name: item.employeeName,
          code: item.employeeCode,
          lines: [where.isEmpty ? '—' : where, 'Submitted ${relativeTime(item.submittedAt, now: now)}'],
          status: StatusChip.request(item.status),
        ),
        children: [
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: const Color(0xFFF7F8FA), borderRadius: BorderRadius.circular(12), border: Border.all(color: const Color(0xFFE4E7EB))),
            child: Row(children: [
              DecisionDateTile(month: _monthOf(item.startDate), day: _dayOf(item.startDate)),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Expanded(child: Text(item.leaveType, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Color(0xFF0F172A)))),
                    const SizedBox(width: 8),
                    Flexible(
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                        decoration: BoxDecoration(color: const Color(0xFFEFF6FF), borderRadius: BorderRadius.circular(6)),
                        child: FittedBox(fit: BoxFit.scaleDown, child: Text('${formatDays(item.totalDays)} ${item.totalDays == 1 ? 'day' : 'days'}', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF2563EB)))),
                      ),
                    ),
                  ]),
                  const SizedBox(height: 2),
                  Text(formatDateRange(item.startDate, item.endDate, alwaysYear: true), style: const TextStyle(fontSize: 13, color: Color(0xFF52606D))),
                ]),
              ),
            ]),
          ),
          if (item.reason != null) ...[const SizedBox(height: 14), DecisionQuote(text: item.reason!)],
          if (item.isPending && item.currentBalance != null) ...[
            const SizedBox(height: 14),
            _BalanceImpact(item: item, paid: paid, negative: negative),
          ],
          if (item.isPending) ...[
            const SizedBox(height: 14),
            clash.clash
                ? DecisionBanner(icon: AppIcon.statusWarning, text: clash.text, bg: const Color(0xFFFFFBEB), fg: const Color(0xFFB45309))
                : DecisionBanner(icon: AppIcon.statusSuccess, text: clash.text, bg: const Color(0xFFF0FDF4), fg: const Color(0xFF15803D)),
          ],
          const SizedBox(height: 14),
          DecisionCardFooter(
            detailsLabel: 'View full details',
            onDetails: () => _open(context),
            approveLabel: 'Approve leave',
            onDecline: item.isPending && canReview ? () => _decide(context, approve: false) : null,
            onApprove: item.isPending && canReview ? () => _decide(context, approve: true) : null,
          ),
        ],
      ),
    );
  }
}

class _BalanceImpact extends StatelessWidget {
  const _BalanceImpact({required this.item, required this.paid, required this.negative});
  final LeaveDecisionItem item;
  final double paid;
  final bool negative;

  @override
  Widget build(BuildContext context) {
    final current = (item.currentBalance ?? 0).toDouble();
    final covered = item.lopDays <= 0 && !negative;
    final share = current <= 0 ? 0.0 : (paid / current).clamp(0.0, 1.0);
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(borderRadius: BorderRadius.circular(12), border: Border.all(color: const Color(0xFFE4E7EB))),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          const Flexible(child: Text('BALANCE IMPACT', maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, letterSpacing: 0.5, color: Color(0xFF64748B)))),
          const SizedBox(width: 8),
          Flexible(child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
            decoration: BoxDecoration(color: covered ? const Color(0xFFF0FDF4) : const Color(0xFFFEE2E2), borderRadius: BorderRadius.circular(999)),
            child: FittedBox(fit: BoxFit.scaleDown, child: Text(covered ? 'Covered' : '${formatDays(item.lopDays)}d loss of pay', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: covered ? const Color(0xFF15803D) : const Color(0xFFB91C1C)))),
          )),
        ]),
        const SizedBox(height: 10),
        Row(children: [
          Expanded(child: DecisionCell(label: 'Current', value: '${formatDays(item.currentBalance)}d')),
          const SizedBox(width: 8),
          Expanded(child: DecisionCell(label: 'Deduction', value: '−${formatDays(paid)}d', fg: const Color(0xFFB91C1C), bg: const Color(0x99FEE2E2))),
          const SizedBox(width: 8),
          Expanded(child: DecisionCell(label: 'Remaining', value: '${formatDays(item.postApprovalBalance)}d', fg: negative ? const Color(0xFFB91C1C) : const Color(0xFF2563EB), bg: negative ? const Color(0x99FEE2E2) : const Color(0xFFEFF6FF))),
        ]),
        const SizedBox(height: 10),
        ClipRRect(
          borderRadius: BorderRadius.circular(999),
          child: SizedBox(
            height: 6,
            child: Row(children: [
              Expanded(flex: ((1 - share) * 1000).round(), child: const ColoredBox(color: Color(0xFF2563EB))),
              Expanded(flex: (share * 1000).round(), child: const ColoredBox(color: Color(0xB3EF4444))),
            ].where((w) => w.flex > 0).toList()),
          ),
        ),
        if (item.lopDays > 0) Padding(padding: const EdgeInsets.only(top: 8), child: Text('${formatDays(item.lopDays)} ${item.lopDays == 1 ? 'day' : 'days'} will be treated as loss of pay.', style: const TextStyle(fontSize: 12, color: Color(0xFF52606D)))),
      ]),
    );
  }
}

const _months = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
String _monthOf(String iso) {
  final d = DateTime.tryParse(iso);
  return d == null ? '' : _months[d.month - 1];
}

String _dayOf(String iso) => DateTime.tryParse(iso)?.day.toString() ?? '–';
