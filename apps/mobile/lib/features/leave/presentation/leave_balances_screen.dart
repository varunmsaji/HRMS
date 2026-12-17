import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/auth/permissions.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/widgets/ui.dart';
import '../../auth/presentation/widgets/auth_form_field.dart';
import '../../auth/state/auth_controller.dart';
import '../../employees/presentation/employee_picker_sheet.dart';
import '../data/leave_repository.dart';

/// Mirrors `apps/web/src/app/app/leave-balances/page.tsx`: balance per leave type, the
/// append-only ledger behind it, and (with `LEAVE.BALANCE_ADJUST`) encashment and manual
/// adjustment. Self by default; `LEAVE.BALANCE_VIEW_ALL` can switch to another employee.
class LeaveBalancesScreen extends ConsumerStatefulWidget {
  const LeaveBalancesScreen({super.key});

  @override
  ConsumerState<LeaveBalancesScreen> createState() => _LeaveBalancesScreenState();
}

class _LeaveBalancesScreenState extends ConsumerState<LeaveBalancesScreen> {
  String? _employeeId;
  bool _canPick = false;
  String? _employeeName;
  bool _loading = false;
  bool _loadingMore = false;
  List<LeaveBalance> _balances = const [];
  List<LeaveLedgerEntry> _ledger = const [];
  int _ledgerPage = 1;
  bool _hasMore = false;
  ApiError? _error;

  @override
  void initState() {
    super.initState();
    final user = ref.read(authControllerProvider).user;
    _employeeId = user?.employeeId;
    _canPick = (user?.permissions ?? const <String>[]).contains(leaveBalanceViewAll);
    _load();
  }

  Future<void> _chooseEmployee() async {
    final picked = await pickEmployee(context);
    if (picked == null || !mounted) return;
    setState(() {
      _employeeId = picked.id;
      _employeeName = picked.fullName.isEmpty ? picked.employeeCode : picked.fullName;
    });
    _load();
  }

  Future<void> _load() async {
    final id = _employeeId;
    if (id == null) return;
    setState(() {
      _loading = true;
      _error = null;
      _ledgerPage = 1;
    });
    try {
      final repo = ref.read(leaveRepositoryProvider);
      final balances = await repo.listLeaveBalances(id);
      final ledger = await repo.listLeaveLedger(id);
      if (mounted) {
        setState(() {
          _balances = balances;
          _ledger = ledger.data;
          _hasMore = ledger.pagination?.hasNext ?? false;
        });
      }
    } catch (error) {
      if (mounted) setState(() => _error = error is ApiError ? error : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _loadMore() async {
    final id = _employeeId;
    if (id == null) return;
    setState(() => _loadingMore = true);
    try {
      final next = await ref.read(leaveRepositoryProvider).listLeaveLedger(id, page: _ledgerPage + 1);
      if (mounted) {
        setState(() {
          _ledger = [..._ledger, ...next.data];
          _ledgerPage += 1;
          _hasMore = next.pagination?.hasNext ?? false;
        });
      }
    } catch (error) {
      _toast(error is ApiError ? describeApiError(error) : 'Something went wrong.');
    } finally {
      if (mounted) setState(() => _loadingMore = false);
    }
  }

  void _toast(String m) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(m)));

  String _today() {
    final n = DateTime.now();
    return '${n.year.toString().padLeft(4, '0')}-${n.month.toString().padLeft(2, '0')}-${n.day.toString().padLeft(2, '0')}';
  }

  /// Shared dialog for encashment (positive days) and manual adjustment (signed amount).
  Future<void> _entryDialog(LeaveBalance balance, {required bool encash}) async {
    final amount = TextEditingController();
    final date = TextEditingController(text: _today());
    final reason = TextEditingController();
    String? error;
    final done = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) => AlertDialog(
          title: Text('${encash ? 'Encash' : 'Adjust'} ${balance.leaveTypeName}'),
          content: SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              if (error != null) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(error!, style: TextStyle(color: Theme.of(ctx).colorScheme.error))),
              AuthFormField(
                label: encash ? 'Days to encash' : 'Amount (days)',
                required: true,
                description: encash ? null : 'Positive credits, negative debits.',
                child: TextField(controller: amount, keyboardType: const TextInputType.numberWithOptions(decimal: true, signed: true)),
              ),
              const SizedBox(height: 12),
              AuthFormField(label: 'Effective date', required: true, description: 'YYYY-MM-DD', child: TextField(controller: date)),
              const SizedBox(height: 12),
              AuthFormField(label: 'Reason', required: !encash, child: TextField(controller: reason)),
            ]),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                final value = num.tryParse(amount.text.trim());
                if (value == null || (encash && value <= 0) || (!encash && value == 0)) {
                  setLocal(() => error = encash ? 'Enter the number of days to encash.' : 'Enter a non-zero amount.');
                  return;
                }
                if (DateTime.tryParse(date.text.trim()) == null) {
                  setLocal(() => error = 'Enter a valid effective date.');
                  return;
                }
                if (!encash && reason.text.trim().isEmpty) {
                  setLocal(() => error = 'A reason is required.');
                  return;
                }
                try {
                  final repo = ref.read(leaveRepositoryProvider);
                  if (encash) {
                    await repo.encashLeave(
                      employeeId: _employeeId!,
                      leaveTypeId: balance.leaveTypeId,
                      days: amount.text.trim(),
                      effectiveDate: date.text.trim(),
                      reason: reason.text.trim().isEmpty ? 'Encashment' : reason.text.trim(),
                    );
                  } else {
                    await repo.adjustLeave(
                      employeeId: _employeeId!,
                      leaveTypeId: balance.leaveTypeId,
                      amount: amount.text.trim(),
                      effectiveDate: date.text.trim(),
                      reason: reason.text.trim(),
                    );
                  }
                  if (ctx.mounted) Navigator.of(ctx).pop(true);
                } catch (e) {
                  setLocal(() => error = e is ApiError ? describeApiError(e) : 'Something went wrong.');
                }
              },
              child: const Text('Save'),
            ),
          ],
        ),
      ),
    );
    if (done == true) {
      _toast(encash ? 'Encashment recorded.' : 'Adjustment recorded.');
      await _load();
    }
  }

  String _typeName(String leaveTypeId) {
    for (final b in _balances) {
      if (b.leaveTypeId == leaveTypeId) return b.leaveTypeName;
    }
    return '';
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final canAdjust = (ref.watch(authControllerProvider).user?.permissions ?? const <String>[]).contains(leaveBalanceAdjust);
    return Scaffold(
      appBar: AppBar(title: const Text('Leave balances', style: TextStyle(fontSize: 18))),
      body: Column(
              children: [
                if (_canPick)
                  Padding(
                    padding: const EdgeInsets.all(12),
                    child: OutlinedButton.icon(
                      onPressed: _chooseEmployee,
                      icon: const Icon(Icons.person_search_outlined),
                      label: Align(
                        alignment: Alignment.centerLeft,
                        child: Text(_employeeName ?? (_employeeId == null ? 'Choose an employee' : 'You'), maxLines: 1, overflow: TextOverflow.ellipsis),
                      ),
                    ),
                  ),
                if (_employeeId == null)
                  Expanded(
                    child: _canPick
                        ? const StateMessage(icon: Icons.person_search_outlined, title: 'Choose an employee', message: 'Pick someone to see their leave balances and history.')
                        : const StateMessage(icon: Icons.person_off_outlined, title: 'No employee record', message: 'No employee record is linked to your account.'),
                  )
                else if (_loading)
                  const Expanded(child: ListSkeleton(count: 4))
                else if (_error != null)
                  Expanded(
                    child: StateMessage(
                      icon: Icons.error_outline_rounded,
                      tone: Tone.danger,
                      title: 'Couldn\'t load balances',
                      message: describeApiError(_error!),
                      actionLabel: 'Retry',
                      onAction: _load,
                    ),
                  )
                else
                  Expanded(
                    child: RefreshIndicator(
                      onRefresh: _load,
                      child: ListView(
                        padding: const EdgeInsets.all(16),
                        children: [
                          if (_balances.isEmpty)
                            const SizedBox(
                              height: 320,
                              child: StateMessage(icon: Icons.beach_access_outlined, title: 'No balances yet', message: 'No balance-backed leave types configured yet.'),
                            ),
                          if (_balances.isNotEmpty) ...[
                            Container(
                              padding: const EdgeInsets.all(16),
                              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: Sp.border)),
                              child: Row(children: [
                                Expanded(
                                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                    const Text('TOTAL AVAILABLE', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, letterSpacing: 0.8, color: Sp.slate500)),
                                    const SizedBox(height: 4),
                                    Text.rich(TextSpan(children: [
                                      TextSpan(text: '${_balances.fold<num>(0, (a, b) => a + b.balance)}', style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w700, color: Sp.ink)),
                                      const TextSpan(text: '  days', style: TextStyle(fontSize: 14, color: Sp.slate500)),
                                    ])),
                                    Text('Across ${_balances.length} leave ${_balances.length == 1 ? 'category' : 'categories'}', style: const TextStyle(fontSize: 12, color: Sp.slate500)),
                                  ]),
                                ),
                                Container(width: 40, height: 40, decoration: BoxDecoration(color: const Color(0xFFEFF6FF), borderRadius: BorderRadius.circular(8)), child: const Icon(Icons.event_available, color: Sp.primary)),
                              ]),
                            ),
                            const SizedBox(height: 16),
                            Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                              const Text('LEAVE CATEGORIES', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, letterSpacing: 0.8, color: Sp.slate500)),
                              Text('${_balances.length} types', style: const TextStyle(fontSize: 12, color: Sp.slate500)),
                            ]),
                            const SizedBox(height: 8),
                          ],
                          for (final balance in _balances)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 12),
                              child: Container(
                                padding: const EdgeInsets.all(16),
                                decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: Sp.border)),
                                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                  Row(children: [
                                    Container(width: 36, height: 36, decoration: BoxDecoration(color: const Color(0xFFEFF6FF), borderRadius: BorderRadius.circular(8)), child: const Icon(Icons.beach_access_outlined, size: 20, color: Sp.primary)),
                                    const SizedBox(width: 12),
                                    Expanded(
                                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                        Text(balance.leaveTypeName, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14, color: Sp.ink)),
                                        Text(balance.leaveTypeCode, style: const TextStyle(fontSize: 12, color: Sp.slate500)),
                                      ]),
                                    ),
                                    Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
                                      Text('${balance.balance}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 22, color: Sp.ink)),
                                      Text(balance.reservedBalance != 0 ? '${balance.reservedBalance} reserved' : 'days left', style: const TextStyle(fontSize: 11, color: Sp.slate500)),
                                    ]),
                                  ]),
                                  if (canAdjust)
                                    Padding(
                                      padding: const EdgeInsets.only(top: 12),
                                      child: Row(children: [
                                        OutlinedButton(onPressed: () => _entryDialog(balance, encash: true), child: const Text('Encash')),
                                        const SizedBox(width: 8),
                                        OutlinedButton(onPressed: () => _entryDialog(balance, encash: false), child: const Text('Adjust')),
                                      ]),
                                    ),
                                ]),
                              ),
                            ),
                          const SizedBox(height: 16),
                          SectionHeader(canAdjust ? 'Ledger (append-only — a correction is always a new entry)' : 'Ledger'),
                          if (_ledger.isEmpty) Text('No ledger activity yet.', style: TextStyle(color: scheme.onSurfaceVariant)),
                          for (final e in _ledger)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 8),
                              child: ListRowCard(
                                leading: IconBadge(
                                  icon: e.amount < 0 ? Icons.remove_rounded : Icons.add_rounded,
                                  tone: e.amount < 0 ? Tone.danger : Tone.success,
                                  size: 36,
                                ),
                                title: '${humanize(e.entryType)} · ${_typeName(e.leaveTypeId)}',
                                subtitle: '${e.effectiveDate}${e.reason != null ? ' · ${e.reason}' : ''}',
                                showChevron: false,
                                trailing: Text(e.amount > 0 ? '+${e.amount}' : '${e.amount}', style: TextStyle(fontWeight: FontWeight.w800, color: e.amount < 0 ? scheme.error : null)),
                              ),
                            ),
                          if (_hasMore)
                            Center(
                              child: TextButton(onPressed: _loadingMore ? null : _loadMore, child: Text(_loadingMore ? 'Loading…' : 'Load more')),
                            ),
                        ],
                      ),
                    ),
                  ),
              ],
            ),
    );
  }
}
