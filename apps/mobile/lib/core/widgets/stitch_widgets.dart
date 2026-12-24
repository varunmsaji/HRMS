import 'package:flutter/material.dart';

/// Colours and building blocks of the Stitch "Employee Home" design (white surfaces, slate text,
/// one blue action colour). Presentation only: values come from the screen.
abstract final class Sp {
  static const primary = Color(0xFF2563EB);
  static const canvas = Color(0xFFF6F6F8);
  static const ink = Color(0xFF0F172A);
  static const slate500 = Color(0xFF64748B);
  static const slate400 = Color(0xFF94A3B8);
  static const border = Color(0xFFE2E8F0);
  static const divider = Color(0xFFF1F5F9);
  static const green = Color(0xFF16A34A);
  static const amber = Color(0xFFD97706);
}

/// White card, 1 px slate border, 8 px radius, hairline shadow.
class SpCard extends StatelessWidget {
  const SpCard({super.key, required this.child, this.padding = EdgeInsets.zero});
  final Widget child;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) => Container(
        width: double.infinity,
        padding: padding,
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: Sp.border),
          boxShadow: const [BoxShadow(color: Color(0x0D000000), blurRadius: 2, offset: Offset(0, 1))],
        ),
        child: child,
      );
}

/// Grey inset tile with a small blue icon, a caption and a bold value ("Clocked-in 09:02 AM").
class SpStat extends StatelessWidget {
  const SpStat({super.key, required this.icon, required this.label, required this.value});
  final IconData icon;
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(color: const Color(0xFFF8FAFC), borderRadius: BorderRadius.circular(8)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Icon(icon, size: 16, color: Sp.primary),
            const SizedBox(width: 6),
            Expanded(child: Text(label, maxLines: 2, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: Sp.slate500, height: 1.2))),
          ]),
          const SizedBox(height: 4),
          Text(value, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: Sp.ink)),
        ]),
      );
}

/// Quick-action tile: blue-tinted icon square above a semibold label.
class SpQuickAction extends StatelessWidget {
  const SpQuickAction({super.key, required this.icon, required this.label, required this.onTap});
  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Semantics(
        button: true,
        label: label,
        excludeSemantics: true,
        child: Material(
          color: Colors.white,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8), side: const BorderSide(color: Sp.border)),
          child: InkWell(
            borderRadius: BorderRadius.circular(8),
            onTap: onTap,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 84),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Container(
                    width: 36,
                    height: 36,
                    decoration: BoxDecoration(color: const Color(0xFFEFF6FF), borderRadius: BorderRadius.circular(8)),
                    child: Icon(icon, size: 20, color: Sp.primary),
                  ),
                  const SizedBox(height: 8),
                  Text(label, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Sp.ink)),
                ]),
              ),
            ),
          ),
        ),
      );
}

/// One row of "Pending for you": title + caption on the left, a status chip on the right.
class SpPendingRow extends StatelessWidget {
  const SpPendingRow({super.key, required this.title, required this.caption, required this.status, this.onTap});
  final String title;
  final String caption;
  final String status;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final (bg, fg, border) = switch (status) {
      'Approved' => (const Color(0xFFF0FDF4), const Color(0xFF15803D), const Color(0x9985EFAC)),
      'Rejected' => (const Color(0xFFFEF2F2), const Color(0xFFB91C1C), const Color(0x99FCA5A5)),
      _ => (const Color(0xFFFFFBEB), const Color(0xFFB45309), const Color(0x99FDE68A)),
    };
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Row(children: [
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(title, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Sp.ink)),
              const SizedBox(height: 2),
              Text(caption, style: const TextStyle(fontSize: 12, color: Sp.slate500)),
            ]),
          ),
          const SizedBox(width: 12),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
            decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(999), border: Border.all(color: border)),
            child: Text(status, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: fg)),
          ),
        ]),
      ),
    );
  }
}

/// Small status chip ("Paid", "Pending", "Approved", "Rejected") in the Stitch tints.
class SpChip extends StatelessWidget {
  const SpChip({super.key, required this.label});
  final String label;

  @override
  Widget build(BuildContext context) {
    final (bg, fg, border) = switch (label) {
      'Paid' || 'Approved' || 'Active' => (const Color(0xFFF0FDF4), const Color(0xFF15803D), const Color(0x9985EFAC)),
      'Rejected' || 'Cancelled' => (const Color(0xFFFEF2F2), const Color(0xFFB91C1C), const Color(0x99FCA5A5)),
      'Pending' || 'Draft' => (const Color(0xFFFFFBEB), const Color(0xFFB45309), const Color(0x99FDE68A)),
      _ => (const Color(0xFFF1F5F9), const Color(0xFF475569), const Color(0xFFE2E8F0)),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(999), border: Border.all(color: border)),
      child: Text(label, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: fg)),
    );
  }
}

/// The full-width blue primary action Stitch docks at the bottom of list screens (Invite user,
/// New roster, Add geofence). Still a [FloatingActionButton], placed with
/// `FloatingActionButtonLocation.centerFloat`.
class StitchFab extends StatelessWidget {
  const StitchFab({super.key, required this.onPressed, required this.icon, required this.label});
  final VoidCallback? onPressed;
  final Widget icon;
  final Widget label;

  @override
  Widget build(BuildContext context) => ConstrainedBox(
        constraints: BoxConstraints.tightFor(width: MediaQuery.sizeOf(context).width - 32, height: 52),
        child: FloatingActionButton.extended(onPressed: onPressed, icon: icon, label: label, elevation: 0, focusElevation: 0, hoverElevation: 0, highlightElevation: 0, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8))),
      );
}
