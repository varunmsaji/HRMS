import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/format.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/widgets/ui.dart';
import '../data/payroll_repository.dart';
import 'pay_runs_screen.dart' show payrollRepositoryProvider;
import 'payslip_screen.dart';

final _myPayslipsProvider = FutureProvider.autoDispose<List<PayslipSummary>>((ref) => ref.watch(payrollRepositoryProvider).listMyPayslips());

/// The signed-in employee's finalised payslips — `GET /me/payslips`, each opening the full
/// payslip (`/me/payslips/{run_id}`) with PDF share/print. Laid out as the Stitch "Payslips"
/// screen: a year-to-date card, then one card per month.
class MyPayslipsScreen extends ConsumerWidget {
  const MyPayslipsScreen({super.key});

  void _open(BuildContext context, WidgetRef ref, PayslipSummary p) => Navigator.of(context).push(MaterialPageRoute(
        builder: (_) => PayslipScreen(
          title: 'Payslip · ${formatPayMonth(p.month)}',
          load: () => ref.read(payrollRepositoryProvider).getMyPayslip(p.payRunId),
        ),
      ));

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final async = ref.watch(_myPayslipsProvider);
    Widget body;
    if (async.isLoading && !async.hasValue) {
      body = const ListSkeleton();
    } else if (async.hasError && !async.hasValue) {
      final error = async.error;
      body = StateMessage(
        icon: Icons.cloud_off_rounded,
        tone: Tone.danger,
        title: "Couldn't load this",
        message: error is ApiError ? describeApiError(error) : 'Something went wrong.',
        actionLabel: 'Try again',
        onAction: () => ref.invalidate(_myPayslipsProvider),
      );
    } else {
      final all = async.value ?? const <PayslipSummary>[];
      if (all.isEmpty) {
        body = const StateMessage(icon: Icons.inbox_outlined, title: 'No payslips yet — they appear once a pay run is finalised.');
      } else {
        final sorted = [...all]..sort((a, b) => b.month.compareTo(a.month));
        final year = sorted.first.month.split('-').first;
        final inYear = [for (final p in sorted) if (p.month.startsWith(year)) p];
        final ytd = inYear.fold<int>(0, (s, p) => s + p.netMinor);
        body = ListView(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
          children: [
            SpCard(
              padding: const EdgeInsets.all(16),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                  const Text('YEAR-TO-DATE SUMMARY', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, letterSpacing: 0.6, color: Sp.slate500)),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(color: const Color(0xFFEFF6FF), borderRadius: BorderRadius.circular(6)),
                    child: Text(year, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Sp.primary)),
                  ),
                ]),
                const SizedBox(height: 12),
                const Text('YTD Net Pay', style: TextStyle(fontSize: 12, color: Sp.slate500)),
                const SizedBox(height: 2),
                Text(formatInr(ytd), style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w700, color: Sp.ink)),
              ]),
            ),
            const SizedBox(height: 20),
            Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
              const Text('Monthly Payslips', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Sp.ink)),
              Text('${sorted.length} ${sorted.length == 1 ? 'statement' : 'statements'}', style: const TextStyle(fontSize: 12, color: Sp.slate500)),
            ]),
            const SizedBox(height: 10),
            for (final p in sorted) ...[
              Semantics(
                button: true,
                label: 'Payslip ${formatPayMonth(p.month)}, net ${formatInr(p.netMinor)}. Opens the payslip.',
                excludeSemantics: true,
                child: Material(
                  color: Colors.white,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8), side: const BorderSide(color: Sp.border)),
                  child: InkWell(
                    borderRadius: BorderRadius.circular(8),
                    onTap: () => _open(context, ref, p),
                    child: Padding(
                      padding: const EdgeInsets.fromLTRB(16, 14, 8, 14),
                      child: Row(children: [
                        Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Wrap(spacing: 8, crossAxisAlignment: WrapCrossAlignment.center, children: [
                              Text(formatPayMonth(p.month), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Sp.ink)),
                              SpChip(label: p.status == 'PAID' ? 'Paid' : _title(p.status)),
                            ]),
                            const SizedBox(height: 4),
                            Text(formatInr(p.netMinor), style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: Sp.ink)),
                            const SizedBox(height: 2),
                            Text(p.payDate == null ? 'Pay date not set' : 'Paid on ${formatFullDate(p.payDate!)}', style: const TextStyle(fontSize: 12, color: Sp.slate500)),
                          ]),
                        ),
                        const SizedBox(width: 48, height: 48, child: Icon(Icons.download_outlined, color: Sp.primary)),
                      ]),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 12),
            ],
          ],
        );
      }
    }
    return Scaffold(
      appBar: AppBar(title: const Text('Payslips')),
      body: RefreshIndicator(onRefresh: () async => ref.refresh(_myPayslipsProvider.future), child: body),
    );
  }

  static String _title(String s) => s.isEmpty ? s : s[0] + s.substring(1).toLowerCase();
}
