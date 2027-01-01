import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/icons/app_icon.dart';
import '../../../core/api/api_error.dart' show describeApiError;
import '../../../core/providers.dart';
import '../../../core/requests/decision_center_view.dart';
import '../../../core/requests/request_screens.dart';
import '../../../core/theme/employee_theme_scope.dart';
import '../../../core/time.dart';
import '../../../core/widgets/ui.dart';
import '../../auth/state/auth_controller.dart';
import '../domain/regularization_decision_center.dart';
import '../domain/request_resources.dart';
import '../../../core/format.dart';

/// The approver's attendance-correction screen — mirrors the web
/// `regularization/decision-center.tsx`: what the system recorded beside what is being asked for.
/// Deciding reuses the review step on the detail screen.
class RegularizationDecisionCenterPanel extends ConsumerWidget {
  const RegularizationDecisionCenterPanel({super.key, this.now});

  /// Overrides the clock (tests). Null = now.
  final DateTime? now;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final me = ref.watch(authControllerProvider).user?.employeeId;
    final zone = ref.watch(authControllerProvider).user?.companyTimezone ?? 'Asia/Kolkata';
    return DecisionCenterView<RegularizationDecisionCenter>(
      tabs: const [('pending', 'Awaiting approval'), ('approved', 'Approved'), ('declined', 'Rejected')],
      load: (tab) => ref.read(apiClientProvider).get('/regularizations/decision-center?tab=$tab', parse: (d) => RegularizationDecisionCenter.fromJson(d as Map<String, dynamic>)),
      count: (d, tab) => d.counts[tab] ?? 0,
      forbiddenMessage: 'You do not have permission to review regularizations.',
      narrowHint: 'Use Team to filter further.',
      pendingHint: 'Tip: swipe a request right to approve or left to reject. You are asked to confirm first.',
      emptyIcon: Icons.edit_note,
      stats: (d) => [
        DecisionStat('Awaiting your decision', '${d.pendingCount}', icon: AppIcon.pendingActions, needsAction: d.pendingCount > 0, note: d.oldestPendingAt == null ? 'Nothing waiting' : 'Oldest submitted ${relativeTime(d.oldestPendingAt!, now: now)}'),
        DecisionStat('Correction rate (last 30 days)', d.windowRatePct == null ? '—' : '${d.windowRatePct}%', icon: AppIcon.correctionRate, note: '${d.windowRegularizedDays} of ${d.windowExpectedDays} working days corrected'),
        DecisionStat('Approved / declined', '${d.counts['approved'] ?? 0} / ${d.counts['declined'] ?? 0}', icon: AppIcon.approvedDeclined, accent: const Color(0xFF16A34A), note: 'All time, within your access'),
      ],
      cards: (context, d, reload) => [for (final item in d.items) _RegularizationCard(item: item, canReview: item.employeeId != me, zone: item.timezone ?? zone, now: now, reload: reload)],
    );
  }
}

class _RegularizationCard extends StatelessWidget {
  const _RegularizationCard({required this.item, required this.canReview, required this.zone, required this.now, required this.reload});
  final RegularizationDecisionItem item;
  final bool canReview;
  final String zone;
  final DateTime? now;
  final VoidCallback reload;

  Future<void> _open(BuildContext context) async {
    await pushKeepingTheme<void>(context, (_) => RequestDetailScreen(config: regularizationConfig, requestId: item.id));
    reload();
  }

  /// Approve or reject from the card itself: reads the request (for its current version) and opens
  /// the decision dialog over this list, with no detail screen in between (MOB-UX-014).
  Future<void> _decide(BuildContext context, {required bool approve}) async {
    final messenger = ScaffoldMessenger.of(context);
    final client = ProviderScope.containerOf(context, listen: false).read(apiClientProvider);
    final Map<String, dynamic> request;
    try {
      request = await client.get<Map<String, dynamic>>('${regularizationConfig.path}/${item.id}', parse: (d) => d as Map<String, dynamic>);
    } catch (e) {
      messenger.showSnackBar(SnackBar(content: Text(describeApiError(e))));
      return;
    }
    if (!context.mounted) return;
    final updated = await showRequestReviewDialog(context, client, regularizationConfig, request, approve: approve);
    if (updated == null) return;
    messenger.showSnackBar(SnackBar(content: Text(approve ? 'Attendance correction approved.' : 'Attendance correction rejected.')));
    reload();
  }

  @override
  Widget build(BuildContext context) {
    final where = [item.designation, item.department].whereType<String>().join(' • ');
    final reqIn = item.requestedTime('IN');
    final reqOut = item.requestedTime('OUT');
    final status = item.recordedStatus == null ? 'not recorded' : item.recordedStatus!.replaceAll('_', ' ').toLowerCase();
    final late = (item.recordedLateMinutes ?? 0) > 0 ? ' · ${item.recordedLateMinutes}m late' : '';
    Widget cells(List<(String, String, Color?)> values, {bool accent = false}) => Row(children: [
          for (var i = 0; i < values.length; i++) ...[
            if (i > 0) const SizedBox(width: 8),
            Expanded(
              child: DecisionCell(
                label: values[i].$1,
                value: values[i].$2,
                fg: values[i].$3,
                bg: values[i].$3 == null ? Colors.white : (values[i].$3 == const Color(0xFFB91C1C) ? const Color(0x99FEE2E2) : Colors.white),
                border: values[i].$3 == null ? const Color(0xFFE4E7EB) : (values[i].$3 == const Color(0xFFB91C1C) ? const Color(0x33EF4444) : const Color(0x4D2563EB)),
              ),
            ),
          ],
        ]);
    return SwipeToDecide(
      id: item.id,
      enabled: item.isPending && canReview,
      approveLabel: 'Approve',
      onApprove: () => _decide(context, approve: true),
      onReject: () => _decide(context, approve: false),
      child: DecisionCardShell(
        header: DecisionCardHeader(
          name: item.employeeName,
          code: item.employeeCode,
          lines: [
            where.isEmpty ? '—' : where,
            'Dispute: ${formatDayDate(item.attendanceDate, now: now)}${item.shiftName == null ? '' : ' · Shift: ${item.shiftName}'}',
            'Submitted ${relativeTime(item.submittedAt, now: now)}',
          ],
          status: item.isPending ? StatusChip(label: item.stageLabel, tone: Tone.warning) : StatusChip.request(item.status),
        ),
        children: [
          DecisionBlock(title: 'Recorded by system', children: [
            cells([
              ('Punch in', formatClockTime(item.recordedFirstIn, zone), null),
              ('Punch out', item.recordedLastOut == null ? 'Missing' : formatClockTime(item.recordedLastOut, zone), item.recordedLastOut == null ? const Color(0xFFB91C1C) : null),
              ('Worked', formatMinutes(item.recordedWorkedMinutes), null),
            ]),
            const SizedBox(height: 10),
            const Divider(height: 1, color: Color(0xFFE4E7EB)),
            const SizedBox(height: 8),
            Text('Status $status$late', style: const TextStyle(fontSize: 12, color: Color(0xFF52606D))),
          ]),
          const SizedBox(height: 14),
          DecisionBlock(title: 'Requested correction', accent: true, trailing: regularizationTypeLabels[item.requestType] ?? item.requestType, children: [
            cells([
              ('Punch in', reqIn == null ? 'No change' : formatClockTime(reqIn, zone), null),
              ('Punch out', reqOut == null ? 'No change' : formatClockTime(reqOut, zone), reqOut == null ? null : const Color(0xFF2563EB)),
              ('Projected', item.requestedSpanMinutes == null ? '—' : formatMinutes(item.requestedSpanMinutes), null),
            ]),
            const SizedBox(height: 10),
            const Divider(height: 1, color: Color(0x262563EB)),
            const SizedBox(height: 8),
            const Text('Projected is the span between the first in and last out; final hours are recalculated on approval.', style: TextStyle(fontSize: 12, color: Color(0xFF52606D))),
          ]),
          if (item.reason != null) ...[const SizedBox(height: 14), DecisionQuote(text: item.reason!)],
          const SizedBox(height: 14),
          DecisionCardFooter(
            detailsLabel: 'View full audit trail',
            onDetails: () => _open(context),
            approveLabel: 'Approve',
            onDecline: item.isPending && canReview ? () => _decide(context, approve: false) : null,
            onApprove: item.isPending && canReview ? () => _decide(context, approve: true) : null,
          ),
        ],
      ),
    );
  }
}
