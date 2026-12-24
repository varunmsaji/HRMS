import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../core/format.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_widget.dart';

/// What the deactivate dialog decided: [effectiveDate] is `yyyy-mm-dd` for a scheduled
/// deactivation, null for "now".
class DeactivateChoice {
  const DeactivateChoice(this.effectiveDate);
  final String? effectiveDate;
}

/// "Deactivate Anita?" with a choice between today and a later date. [today] is the company's
/// business date (`yyyy-mm-dd`), never the phone's. [scheduledDate] pre-fills the date when one is
/// already scheduled ("Change").
Future<DeactivateChoice?> showDeactivateDialog(
  BuildContext context, {
  required String name,
  required String today,
  String? scheduledDate,
}) {
  return showDialog<DeactivateChoice>(
    context: context,
    builder: (_) => _DeactivateDialog(name: name, today: today, scheduledDate: scheduledDate),
  );
}

String _addDays(String iso, int days) {
  final d = DateTime.parse(iso);
  final n = DateTime(d.year, d.month, d.day + days);
  return '${n.year.toString().padLeft(4, '0')}-${n.month.toString().padLeft(2, '0')}-${n.day.toString().padLeft(2, '0')}';
}

class _DeactivateDialog extends StatefulWidget {
  const _DeactivateDialog({required this.name, required this.today, this.scheduledDate});
  final String name;
  final String today;
  final String? scheduledDate;

  @override
  State<_DeactivateDialog> createState() => _DeactivateDialogState();
}

class _DeactivateDialogState extends State<_DeactivateDialog> {
  late bool _schedule = widget.scheduledDate != null;
  late String _date = widget.scheduledDate != null && widget.scheduledDate!.compareTo(widget.today) > 0 ? widget.scheduledDate! : _addDays(widget.today, 1);

  Future<void> _pick() async {
    final first = DateTime.parse(_addDays(widget.today, 1));
    final initial = DateTime.parse(_date);
    final picked = await showDatePicker(
      context: context,
      initialDate: initial.isBefore(first) ? first : initial,
      firstDate: first,
      lastDate: DateTime(first.year + 2, first.month, first.day),
    );
    if (picked == null || !mounted) return;
    setState(() => _date = '${picked.year.toString().padLeft(4, '0')}-${picked.month.toString().padLeft(2, '0')}-${picked.day.toString().padLeft(2, '0')}');
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final danger = theme.colorScheme.error;
    return AlertDialog(
      key: const Key('deactivate-dialog'),
      title: Text('Deactivate ${widget.name}?'),
      scrollable: true,
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('They will lose app access from the date you choose. Past payroll and attendance records stay intact.'),
          const SizedBox(height: 16),
          Text('When should this take effect?', style: theme.textTheme.labelLarge?.copyWith(fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          Row(children: [
            Expanded(child: _Choice(key: const Key('deactivate-today'), label: 'Today (${formatShortDate(widget.today)})', selected: !_schedule, onTap: () => setState(() => _schedule = false))),
            const SizedBox(width: 8),
            Expanded(child: _Choice(key: const Key('deactivate-schedule'), label: 'Schedule', selected: _schedule, onTap: () => setState(() => _schedule = true))),
          ]),
          if (_schedule) ...[
            const SizedBox(height: 12),
            Text('Effective date', style: theme.textTheme.labelMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
            const SizedBox(height: 4),
            OutlinedButton.icon(
              key: const Key('deactivate-date'),
              style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(48), alignment: Alignment.centerLeft),
              onPressed: _pick,
              icon: const AppIconView(AppIcon.calendarMonth, size: AppIconSize.md),
              label: Text(formatFullDate(_date)),
            ),
          ],
        ],
      ),
      actions: [
        TextButton(style: TextButton.styleFrom(minimumSize: const Size(64, 48)), onPressed: () => Navigator.of(context).pop(), child: const Text('Cancel')),
        FilledButton(
          key: const Key('deactivate-confirm'),
          style: FilledButton.styleFrom(minimumSize: const Size(64, 48), backgroundColor: danger, foregroundColor: theme.colorScheme.onError),
          onPressed: () => Navigator.of(context).pop(DeactivateChoice(_schedule ? _date : null)),
          child: Text(_schedule ? 'Schedule deactivation' : 'Deactivate employee'),
        ),
      ],
    );
  }
}

class _Choice extends StatelessWidget {
  const _Choice({super.key, required this.label, required this.selected, required this.onTap});
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Semantics(
      button: true,
      selected: selected,
      child: InkWell(
        borderRadius: BorderRadius.circular(8),
        onTap: onTap,
        child: Container(
          constraints: const BoxConstraints(minHeight: 48),
          alignment: Alignment.center,
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
          decoration: BoxDecoration(
            color: selected ? scheme.primary.withValues(alpha: 0.08) : null,
            borderRadius: BorderRadius.circular(8),
            border: Border.all(color: selected ? scheme.primary : scheme.outlineVariant, width: selected ? 2 : 1),
          ),
          child: Text(label, textAlign: TextAlign.center, style: TextStyle(fontWeight: selected ? FontWeight.w700 : FontWeight.w500, color: selected ? scheme.primary : scheme.onSurface)),
        ),
      ),
    );
  }
}

/// A two-button confirmation. Returns true on the affirmative button.
Future<bool> showConfirmDialog(
  BuildContext context, {
  required String title,
  required String message,
  required String confirmLabel,
  String cancelLabel = 'Cancel',
  bool destructive = false,
  Key? confirmKey,
}) async {
  final scheme = Theme.of(context).colorScheme;
  final yes = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text(title),
      scrollable: true,
      content: Text(message),
      actions: [
        TextButton(style: TextButton.styleFrom(minimumSize: const Size(64, 48)), onPressed: () => Navigator.of(ctx).pop(false), child: Text(cancelLabel)),
        FilledButton(
          key: confirmKey,
          style: FilledButton.styleFrom(minimumSize: const Size(64, 48), backgroundColor: destructive ? scheme.error : null, foregroundColor: destructive ? scheme.onError : null),
          onPressed: () => Navigator.of(ctx).pop(true),
          child: Text(confirmLabel),
        ),
      ],
    ),
  );
  return yes == true;
}

/// "Confirm Arjun's employment?" — [probationEnd] (`yyyy-mm-dd`) is named when it is known.
Future<bool> showConfirmEmploymentDialog(BuildContext context, {required String name, String? probationEnd}) => showConfirmDialog(
  context,
  title: "Confirm $name's employment?",
  message: [
    if (probationEnd != null && probationEnd.isNotEmpty) 'Probation ends on ${formatFullDate(probationEnd)}.',
    'Ends probation: the status changes from Probation to Active.',
  ].join(' '),
  confirmLabel: 'Confirm employment',
  cancelLabel: 'Keep on probation',
  confirmKey: const Key('confirm-employment-yes'),
);

/// The invite could not be emailed: hand HR the one-time link to share, with a copy button.
Future<void> showInviteLinkDialog(BuildContext context, {required String name, required String email, required String url, required void Function(String) onCopied}) {
  return showDialog<void>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text('Invite $name to log in'),
      scrollable: true,
      content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
        Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(color: const Color(0xFFFFFBEB), border: Border.all(color: const Color(0xFFFCD34D)), borderRadius: BorderRadius.circular(8)),
          child: Text("We couldn't send the invite email to $email. Share this sign-in link with them directly.", style: const TextStyle(color: Color(0xFF451A03))),
        ),
        const SizedBox(height: 12),
        SelectableText(url, key: const Key('employee-invite-link'), style: const TextStyle(fontSize: 12.5)),
      ]),
      actions: [
        TextButton(style: TextButton.styleFrom(minimumSize: const Size(64, 48)), onPressed: () => Navigator.of(ctx).pop(), child: const Text('Close')),
        FilledButton.icon(
          style: FilledButton.styleFrom(minimumSize: const Size(64, 48)),
          icon: const AppIconView(AppIcon.copyLink, size: AppIconSize.smPlus),
          label: const Text('Copy invite link'),
          onPressed: () async {
            await Clipboard.setData(ClipboardData(text: url));
            if (ctx.mounted) Navigator.of(ctx).pop();
            onCopied('Link copied.');
          },
        ),
      ],
    ),
  );
}
