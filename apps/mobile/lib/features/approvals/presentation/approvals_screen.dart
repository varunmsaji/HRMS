import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_widget.dart';
import '../../../core/time.dart' show relativeTime;
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/widgets/ui.dart';
import '../../auth/state/auth_controller.dart';
import '../data/approvals_repository.dart';

/// Waiting-for-a-decision count for the Home and Dashboard cards; null while unknown or when the
/// user approves nothing. Invalidate it after deciding something.
final pendingApprovalsCountProvider = FutureProvider.autoDispose<int?>((ref) async {
  final user = ref.watch(authControllerProvider).user;
  final permissions = user?.permissions ?? const <String>[];
  if (!canApproveAnything(permissions)) return null;
  return ref.watch(approvalsRepositoryProvider).count(permissions, myEmployeeId: user?.employeeId);
});

/// The approvals inbox (MOB-UX-001): every request this user may decide — leave, attendance
/// corrections, overtime and onboarding review — in one place, newest first within each kind. A row
/// opens the request itself, where the existing approve/reject step runs; "See all" opens that
/// kind's full screen with its filters and decision centre.
class ApprovalsScreen extends ConsumerStatefulWidget {
  const ApprovalsScreen({super.key});

  @override
  ConsumerState<ApprovalsScreen> createState() => _ApprovalsScreenState();
}

class _ApprovalsScreenState extends ConsumerState<ApprovalsScreen> {
  List<ApprovalQueue>? _queues;
  bool _loading = true;
  ApprovalKind? _kind;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = _queues == null);
    final user = ref.read(authControllerProvider).user;
    final queues = await ref.read(approvalsRepositoryProvider).load(user?.permissions ?? const <String>[], myEmployeeId: user?.employeeId);
    if (!mounted) return;
    setState(() {
      _queues = queues;
      _loading = false;
    });
    ref.invalidate(pendingApprovalsCountProvider);
  }

  Future<void> _open(String route) async {
    await context.push(route);
    if (mounted) _load();
  }

  @override
  Widget build(BuildContext context) {
    final queues = _queues;
    Widget body;
    if (_loading || queues == null) {
      body = const ListSkeleton(count: 5);
    } else if (queues.isEmpty) {
      body = const StateMessage(
        icon: Icons.lock_outline_rounded,
        tone: Tone.warning,
        title: 'Nothing to approve',
        message: 'Your account does not approve any requests.',
      );
    } else {
      final waiting = queues.fold<int>(0, (s, q) => s + q.total);
      final anyFailed = queues.any((q) => q.failed);
      body = RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
          children: [
            if (waiting == 0 && !anyFailed)
              const Padding(
                padding: EdgeInsets.only(top: 48),
                child: StateMessage(icon: Icons.task_alt_rounded, tone: Tone.success, title: 'You\'re all caught up', message: 'Nothing is waiting for your decision.'),
              )
            else ...[
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                padding: const EdgeInsets.only(bottom: 14),
                child: Row(children: [
                  for (final q in queues.where((q) => q.failed || q.total > 0))
                    Padding(
                      padding: const EdgeInsets.only(right: 8),
                      child: Builder(builder: (context) {
                        final selected = (_kind ?? queues.firstWhere((x) => x.failed || x.total > 0).kind) == q.kind;
                        return ChoiceChip(
                          label: Text('${_kindTitle(q.kind)}${q.failed ? '' : ' (${q.total})'}'),
                          selected: selected,
                          showCheckmark: false,
                          shape: const StadiumBorder(),
                          backgroundColor: Colors.white,
                          selectedColor: const Color(0xFFEFF6FF),
                          side: BorderSide(color: selected ? Sp.primary : const Color(0xFFE4E7EB)),
                          labelStyle: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                            color: selected ? Sp.primary : Sp.ink,
                          ),
                          onSelected: (_) => setState(() => _kind = q.kind),
                        );
                      }),
                    ),
                ]),
              ),
              for (final q in queues.where((q) => (q.failed || q.total > 0) && q.kind == (_kind ?? queues.firstWhere((x) => x.failed || x.total > 0).kind)))
                _Section(queue: q, onOpen: _open, onRetry: _load),
            ],
          ],
        ),
      );
    }
    return Scaffold(
      appBar: AppBar(
        backgroundColor: Colors.white,
        surfaceTintColor: Colors.transparent,
        title: const Text('Approvals', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, letterSpacing: -0.3, color: Sp.ink)),
        bottom: const PreferredSize(preferredSize: Size.fromHeight(1), child: Divider(height: 1, color: Color(0xFFE4E7EB))),
      ),
      body: body,
    );
  }
}

String _kindTitle(ApprovalKind kind) => switch (kind) {
      ApprovalKind.leave => 'Leave',
      ApprovalKind.correction => 'Attendance corrections',
      ApprovalKind.overtime => 'Overtime',
      ApprovalKind.onboarding => 'Onboarding',
    };

IconData _kindIcon(ApprovalKind kind) => switch (kind) {
      ApprovalKind.leave => Icons.event_busy_outlined,
      ApprovalKind.correction => Icons.edit_note_rounded,
      ApprovalKind.overtime => Icons.more_time_outlined,
      ApprovalKind.onboarding => Icons.person_add_alt_outlined,
    };

class _Section extends StatelessWidget {
  const _Section({required this.queue, required this.onOpen, required this.onRetry});

  final ApprovalQueue queue;
  final Future<void> Function(String route) onOpen;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final muted = theme.colorScheme.onSurfaceVariant;
    final shown = queue.items.length;
    return Padding(
      padding: const EdgeInsets.only(bottom: 20),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Icon(_kindIcon(queue.kind), size: 20, color: Sp.primary),
          const SizedBox(width: 8),
          Expanded(
            child: Semantics(
              header: true,
              child: Text(
                queue.failed ? _kindTitle(queue.kind) : '${_kindTitle(queue.kind)} · ${queue.total}',
                style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700, color: Sp.ink),
              ),
            ),
          ),
          if (!queue.failed)
            TextButton(
              onPressed: () => onOpen(listRouteFor(queue.kind)),
              style: TextButton.styleFrom(foregroundColor: Sp.primary),
              child: const Text('See all', style: TextStyle(fontWeight: FontWeight.w600)),
            ),
        ]),
        const SizedBox(height: 8),
        if (queue.failed)
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(12), border: Border.all(color: const Color(0xFFE4E7EB))),
            child: Row(children: [
              Expanded(child: Text('Couldn\'t load these requests.', style: TextStyle(color: muted))),
              TextButton(onPressed: onRetry, child: const Text('Try again')),
            ]),
          )
        else ...[
          for (final item in queue.items)
            Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Material(
                color: Colors.white,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12), side: const BorderSide(color: Color(0xFFE4E7EB))),
                clipBehavior: Clip.antiAlias,
                child: InkWell(
                  onTap: () => onOpen(item.route),
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Row(children: [
                      Container(
                        width: 40,
                        height: 40,
                        alignment: Alignment.center,
                        decoration: const BoxDecoration(color: Color(0xFFEFF6FF), shape: BoxShape.circle),
                        child: Text(initialsOf(item.name ?? item.title), style: const TextStyle(color: Sp.primary, fontWeight: FontWeight.w700, fontSize: 14)),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(
                            item.name == null || item.name!.isEmpty ? item.title : '${item.name} · ${item.title}',
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Sp.ink),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            [item.subtitle, if (item.at.isNotEmpty) relativeTime(item.at)].where((s) => s.isNotEmpty).join(' · '),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(fontSize: 13, color: Sp.slate500),
                          ),
                        ]),
                      ),
                      const SizedBox(width: 8),
                      const AppIconView(AppIcon.chevronRight, color: Sp.slate400),
                    ]),
                  ),
                ),
              ),
            ),
          if (queue.total > shown && shown > 0)
            Text('Showing the newest $shown of ${queue.total}. See all to filter the rest.', style: theme.textTheme.bodySmall?.copyWith(color: muted)),
        ],
      ]),
    );
  }
}
