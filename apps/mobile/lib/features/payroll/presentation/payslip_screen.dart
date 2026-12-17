import 'package:flutter/material.dart';
import 'package:printing/printing.dart';

import '../../../core/api/api_error.dart';
import '../../../core/format.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/widgets/ui.dart';
import '../data/payroll_repository.dart';
import 'payslip_pdf.dart';

/// A payslip rendered natively — mirrors `apps/web/src/components/payroll/payslip-view.tsx`,
/// with "Share / save as PDF" and "Print" in place of the browser print dialog. Used for both
/// the HR view of any employee's payslip and an employee's own (`/me/payslips/{run}`).
class PayslipScreen extends StatefulWidget {
  const PayslipScreen({super.key, required this.load, this.title = 'Payslip'});

  final Future<Payslip> Function() load;
  final String title;

  @override
  State<PayslipScreen> createState() => _PayslipScreenState();
}

class _PayslipScreenState extends State<PayslipScreen> {
  bool _loading = true;
  Payslip? _payslip;
  ApiError? _error;

  @override
  void initState() {
    super.initState();
    _fetch();
  }

  Future<void> _fetch() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final p = await widget.load();
      if (mounted) setState(() => _payslip = p);
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  String get _filename {
    final p = _payslip!;
    final who = (p.employeeCode ?? p.employeeName ?? 'employee').replaceAll(RegExp(r'[^A-Za-z0-9_-]'), '_');
    return 'payslip-${p.month}-$who.pdf';
  }

  Future<void> _share() async {
    final bytes = await buildPayslipPdf(_payslip!);
    await Printing.sharePdf(bytes: bytes, filename: _filename);
  }

  Future<void> _print() async {
    final payslip = _payslip!;
    await Printing.layoutPdf(name: _filename, onLayout: (_) => buildPayslipPdf(payslip));
  }

  @override
  Widget build(BuildContext context) {
    final p = _payslip;
    return Scaffold(
      appBar: AppBar(
        title: Text(p == null ? widget.title : '${widget.title} · ${formatPayMonth(p.month)}', style: const TextStyle(fontSize: 18)),
        centerTitle: true,
        actions: [
          if (p != null) IconButton(tooltip: 'Share / save as PDF', icon: const Icon(Icons.download_outlined, color: Sp.primary), onPressed: _share),
          if (p != null) IconButton(tooltip: 'Print', icon: const Icon(Icons.print_outlined), onPressed: _print),
        ],
      ),
      bottomNavigationBar: p == null
          ? null
          : SafeArea(
              child: Container(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
                decoration: const BoxDecoration(color: Colors.white, border: Border(top: BorderSide(color: Sp.border))),
                child: SizedBox(
                  height: 52,
                  child: FilledButton.icon(
                    style: FilledButton.styleFrom(backgroundColor: Sp.primary, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8))),
                    onPressed: _share,
                    icon: const Icon(Icons.download, size: 20),
                    label: const Text('Download PDF', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600)),
                  ),
                ),
              ),
            ),
      body: _loading
          ? const ListSkeleton(count: 4)
          : _error != null
              ? StateMessage(
                  icon: Icons.error_outline_rounded,
                  tone: Tone.danger,
                  title: 'Couldn\'t load payslip',
                  message: describeApiError(_error!),
                  actionLabel: 'Retry',
                  onAction: _fetch,
                )
              : PayslipView(payslip: p!),
    );
  }
}

class PayslipView extends StatelessWidget {
  const PayslipView({super.key, required this.payslip});
  final Payslip payslip;

  Widget _fact(BuildContext context, String label, String? value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Expanded(flex: 4, child: Text(label, style: const TextStyle(fontSize: 14, color: Sp.slate500))),
          Expanded(
            flex: 5,
            child: Text((value == null || value.isEmpty) ? '—' : value, textAlign: TextAlign.end, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: Sp.ink)),
          ),
        ]),
      );

  Widget _card({required Widget child, EdgeInsets padding = const EdgeInsets.all(16)}) => Container(
        width: double.infinity,
        padding: padding,
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: Sp.border)),
        child: child,
      );

  Widget _lines(BuildContext context, String title, List<PayslipLine> rows, int total, {bool showFull = false}) {
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: _card(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(title.toUpperCase(), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 0.6, color: Sp.slate500)),
          const SizedBox(height: 10),
          if (rows.isEmpty) const Text('None', style: TextStyle(color: Sp.slate500)),
          for (final r in rows)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 6),
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(r.componentName, style: const TextStyle(fontSize: 14, color: Color(0xFF334155))),
                    if (r.note != null) Text(r.note!, style: const TextStyle(fontSize: 12, color: Sp.slate500)),
                    if (showFull && r.fullMonthlyMinor != null && r.fullMonthlyMinor != r.amountMinor)
                      Text('Full month ${formatInr(r.fullMonthlyMinor!)}', style: const TextStyle(fontSize: 12, color: Sp.slate500)),
                  ]),
                ),
                Text(formatInr(r.amountMinor), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: Sp.ink)),
              ]),
            ),
          const Divider(color: Sp.border),
          Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
            Text(title.startsWith('Employer') ? 'Total' : 'Total $title', style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Sp.ink)),
            Text(formatInr(total), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Sp.ink)),
          ]),
        ]),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final p = payslip;
    final employerTotal = p.employerContributions.fold<int>(0, (s, l) => s + l.amountMinor);
    final paidBy = p.paymentMode == 'BANK' ? '${p.bankName ?? 'Bank'} ····${p.accountLast4 ?? ''}' : p.paymentMode;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        if (!p.isFinal)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(color: toneColors(context, Tone.warning).bg, borderRadius: BorderRadius.circular(12)),
              child: Row(children: [
                Icon(Icons.info_outline_rounded, size: 18, color: toneColors(context, Tone.warning).fg),
                const SizedBox(width: 8),
                const Expanded(child: Text('Preview — this pay run is not finalised yet')),
              ]),
            ),
          ),
        _card(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text(p.legalEntityName ?? p.companyName ?? 'Net pay', style: const TextStyle(fontSize: 14, color: Sp.slate500))),
              SpChip(label: p.isFinal ? 'Paid' : 'Draft'),
            ]),
            const SizedBox(height: 4),
            const Text('Net pay', style: TextStyle(fontSize: 14, color: Sp.slate500)),
            Text(formatInr(p.netMinor), style: const TextStyle(fontSize: 32, fontWeight: FontWeight.w700, color: Sp.ink, letterSpacing: -0.5)),
            if (p.netInWords.isNotEmpty) Text(p.netInWords, style: const TextStyle(fontSize: 12, color: Sp.slate500)),
            const SizedBox(height: 6),
            Text('Payslip for ${formatPayMonth(p.month)}${p.isFinal ? '' : ' (preview)'}', style: const TextStyle(fontSize: 12, color: Sp.slate500)),
            Text('Paid on ${p.payDate}', style: const TextStyle(fontSize: 12, color: Sp.slate500)),
          ]),
        ),
        const SizedBox(height: 12),
        _card(
          child: Row(mainAxisAlignment: MainAxisAlignment.spaceAround, children: [
            Text.rich(TextSpan(children: [const TextSpan(text: 'Days Paid: ', style: TextStyle(color: Color(0xFF475569))), TextSpan(text: '${p.paidDays}', style: const TextStyle(fontWeight: FontWeight.w700, color: Sp.ink))]), style: const TextStyle(fontSize: 14)),
            Container(width: 1, height: 20, color: Sp.border),
            Text.rich(TextSpan(children: [const TextSpan(text: 'LOP: ', style: TextStyle(color: Color(0xFF475569))), TextSpan(text: '${p.lopDays} days', style: const TextStyle(fontWeight: FontWeight.w700, color: Sp.ink))]), style: const TextStyle(fontSize: 14)),
          ]),
        ),
        _lines(context, 'Earnings', p.earnings, p.grossMinor, showFull: true),
        _lines(context, 'Deductions', p.deductions, p.deductionsMinor),
        if (p.employerContributions.isNotEmpty)
          _lines(context, 'Employer contributions (not part of net pay)', p.employerContributions, employerTotal),
        const SizedBox(height: 12),
        _card(
          child: Column(children: [
            _fact(context, 'Employee', p.employeeName),
            _fact(context, 'Employee code', p.employeeCode),
            _fact(context, 'Designation', p.designation),
            _fact(context, 'Department', p.department),
            _fact(context, 'Date of joining', p.dateOfJoining),
            _fact(context, 'PAN', p.panMasked),
            _fact(context, 'UAN', p.uanNumber),
            if (p.esiIpNumber != null) _fact(context, 'ESI IP number', p.esiIpNumber),
            _fact(context, 'Paid by', paidBy),
            _fact(context, 'Days in month', '${p.daysInMonth}'),
            _fact(context, 'Pay date', p.payDate),
          ]),
        ),
        if (p.leaveBalances.isNotEmpty) ...[
          const SizedBox(height: 12),
          _card(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Leave balance on ${p.periodEnd}', style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Sp.ink)),
              const SizedBox(height: 8),
              Wrap(spacing: 8, runSpacing: 8, children: [
                for (final b in p.leaveBalances) StatusChip(label: '${b.name}: ${b.balance}', tone: Tone.accent, dot: false),
              ]),
            ]),
          ),
        ],
        const SizedBox(height: 16),
        Center(child: Text('This is a computer-generated payslip and does not need a signature.', style: TextStyle(fontSize: 11, color: Sp.slate500), textAlign: TextAlign.center)),
      ],
    );
  }
}
