import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/icons/app_icon.dart';
import '../../../../core/icons/app_icon_widget.dart';
import '../../data/schedule_repository.dart';
import '../../domain/weekly_schedule.dart';
import 'roster_tokens.dart';

/// Manager Swap Requests screen with Pending | History tabs and Approve / Reject actions.
class RosterSwapRequestsScreen extends ConsumerStatefulWidget {
  const RosterSwapRequestsScreen({super.key});

  @override
  ConsumerState<RosterSwapRequestsScreen> createState() => _RosterSwapRequestsScreenState();
}

class _RosterSwapRequestsScreenState extends ConsumerState<RosterSwapRequestsScreen> with SingleTickerProviderStateMixin {
  late final TabController _tabs = TabController(length: 2, vsync: this);
  List<SwapRequest> _swaps = const [];
  bool _loading = true;
  ApiError? _error;
  String? _busyId;
  bool _mutated = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _tabs.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final list = await ref.read(scheduleRepositoryProvider).listSwaps();
      if (mounted) setState(() => _swaps = list);
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Could not load swap requests.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _decide(SwapRequest swap, bool approve) async {
    setState(() => _busyId = swap.id);
    final repo = ref.read(scheduleRepositoryProvider);
    try {
      if (approve) {
        await repo.approve(swap.id);
      } else {
        await repo.decline(swap.id);
      }
      _mutated = true;
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(approve ? 'Swap approved and roster updated.' : 'Swap request rejected.')),
        );
      }
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(e is ApiError ? describeApiError(e) : 'Could not update swap request.')),
        );
      }
    } finally {
      if (mounted) setState(() => _busyId = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final pending = [for (final s in _swaps) if (s.isPending) s];
    final history = [for (final s in _swaps) if (!s.isPending) s];

    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) Navigator.of(context).pop(_mutated);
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
            onPressed: () => Navigator.of(context).pop(_mutated),
          ),
          title: const Text('Swap requests', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
          actions: [
            if (pending.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(right: 12),
                child: RosterStatusBadge(kind: RosterChipKind.swapPending, label: '${pending.length} pending'),
              ),
          ],
          bottom: TabBar(
            controller: _tabs,
            labelColor: RColors.primary,
            unselectedLabelColor: RColors.textSecondary,
            indicatorColor: RColors.primary,
            indicatorWeight: 2.5,
            labelStyle: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
            tabs: const [Tab(text: 'Pending'), Tab(text: 'History')],
          ),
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
                : TabBarView(
                    controller: _tabs,
                    children: [
                      _SwapList(swaps: pending, emptyText: 'No pending swap requests.', busyId: _busyId, onDecide: _decide, onRefresh: _load),
                      _SwapList(swaps: history, emptyText: 'No past swap requests.', busyId: null, onDecide: null, onRefresh: _load),
                    ],
                  ),
      ),
    );
  }
}

class _SwapList extends StatelessWidget {
  const _SwapList({required this.swaps, required this.emptyText, required this.busyId, required this.onDecide, required this.onRefresh});
  final List<SwapRequest> swaps;
  final String emptyText;
  final String? busyId;
  final Future<void> Function(SwapRequest swap, bool approve)? onDecide;
  final Future<void> Function() onRefresh;

  @override
  Widget build(BuildContext context) {
    if (swaps.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: RosterCard(child: Text(emptyText, style: const TextStyle(fontSize: 14, color: RColors.textSecondary))),
        ),
      );
    }
    return RefreshIndicator(
      onRefresh: onRefresh,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: swaps.length,
        separatorBuilder: (_, __) => const SizedBox(height: 12),
        itemBuilder: (context, index) {
          final s = swaps[index];
          final busy = busyId == s.id;
          return RosterCard(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Expanded(
                  child: Text(formatRosterDay(s.swapDate), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
                ),
                RosterStatusBadge(
                  kind: s.status == 'APPROVED'
                      ? RosterChipKind.live
                      : (s.status == 'DECLINED' || s.status == 'REJECTED' ? RosterChipKind.understaffed : RosterChipKind.swapPending),
                  label: s.status == 'APPROVED'
                      ? 'Approved'
                      : (s.status == 'DECLINED' || s.status == 'REJECTED' ? 'Rejected' : 'Pending'),
                ),
              ]),
              const SizedBox(height: 12),
              Row(children: [
                Expanded(
                  child: _PartyBox(name: s.requester.name, shift: s.requester.shiftName),
                ),
                const Padding(
                  padding: EdgeInsets.symmetric(horizontal: 8),
                  child: AppIconView(AppIcon.shiftSwaps, size: AppIconSize.md, color: RColors.primary),
                ),
                Expanded(
                  child: _PartyBox(name: s.counterpart.name, shift: s.counterpart.shiftName),
                ),
              ]),
              if (s.reason != null && s.reason!.trim().isNotEmpty) ...[
                const SizedBox(height: 10),
                Text('Reason: ${s.reason}', style: const TextStyle(fontSize: 13, color: RColors.textSecondary)),
              ],
              if (s.isPending && onDecide != null) ...[
                const SizedBox(height: 12),
                Row(children: [
                  Expanded(
                    child: SizedBox(
                      height: 48,
                      child: OutlinedButton(
                        onPressed: busy ? null : () => onDecide!(s, false),
                        style: OutlinedButton.styleFrom(
                          foregroundColor: RColors.understaffedFg,
                          side: const BorderSide(color: Color(0xFFFCA5A5)),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        ),
                        child: const Text('Reject', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: SizedBox(
                      height: 48,
                      child: FilledButton(
                        onPressed: busy ? null : () => onDecide!(s, true),
                        style: FilledButton.styleFrom(
                          backgroundColor: RColors.primary,
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        ),
                        child: Text(busy ? 'Saving…' : 'Approve', style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                      ),
                    ),
                  ),
                ]),
              ],
            ]),
          );
        },
      ),
    );
  }
}

class _PartyBox extends StatelessWidget {
  const _PartyBox({required this.name, required this.shift});
  final String name;
  final String shift;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(10),
        decoration: BoxDecoration(color: RColors.surfaceDim, borderRadius: BorderRadius.circular(10), border: Border.all(color: RColors.border)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(name, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
          const SizedBox(height: 2),
          Text(shift, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12, color: RColors.textSecondary)),
        ]),
      );
}
