import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart' show SystemUiOverlayStyle;

import '../theme/employee_tokens.dart';

/// Shared building blocks for the employee Home and the employer dashboard, so both read as one
/// product: navy header, stat tiles, white panels and two compact charts. Colours come from
/// [EmployeeTokens] (which falls back to the active scheme) except the brand accents below.
const dashNavy = Color(0xFF0B1D4D);
const dashBlue = Color(0xFF2563EB);
const dashCyan = Color(0xFF00C2FF);

/// Brand navy behind the dashboard header (Stitch `brand-navy`).
const dashHeaderNavy = Color(0xFF102A43);

/// Navy header with a title, a subtitle line and an optional trailing widget.
class DashHeader extends StatelessWidget {
  const DashHeader({super.key, required this.title, this.subtitle, this.detail, this.trailing, this.leading, this.color = dashHeaderNavy, this.borderColor});

  /// Header fill; the employer dashboard uses the Stitch action blue.
  final Color color;
  final Color? borderColor;

  final String title;
  final String? subtitle;
  final String? detail;
  final Widget? trailing;

  /// Shown before the title block, e.g. a [CompanyBadge].
  final Widget? leading;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: DecoratedBox(
        decoration: BoxDecoration(color: color, border: Border(bottom: BorderSide(color: borderColor ?? color))),
        child: SafeArea(
          bottom: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 12, 12),
            child: Row(crossAxisAlignment: CrossAxisAlignment.center, children: [
              if (leading != null) Padding(padding: const EdgeInsets.only(right: 12), child: leading!),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(title, maxLines: 1, overflow: TextOverflow.ellipsis, style: theme.textTheme.titleMedium?.copyWith(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w700)),
                  if (subtitle != null) Padding(padding: const EdgeInsets.only(top: 2), child: Text(subtitle!, style: theme.textTheme.bodyMedium?.copyWith(color: const Color(0xFFCBD5E1)))),
                  if (detail != null) Padding(padding: const EdgeInsets.only(top: 2), child: Text(detail!, style: theme.textTheme.bodySmall?.copyWith(color: const Color(0xFF94A3B8)))),
                ]),
              ),
              if (trailing != null) trailing!,
            ]),
          ),
        ),
      ),
    );
  }
}

/// The company's logo in a white rounded tile, for use on the dark [DashHeader]. Falls back to the
/// company's initials when there is no logo, or it is neither an uploaded image (`data:` URI) nor
/// http(s), or the image fails to load.
class CompanyBadge extends StatelessWidget {
  const CompanyBadge({super.key, required this.name, this.logoUrl, this.size = 52});

  final String name;
  final String? logoUrl;
  final double size;

  String get _initials {
    final words = name.trim().split(RegExp(r'\s+')).where((w) => w.isNotEmpty).toList();
    if (words.isEmpty) return '?';
    if (words.length == 1) return words.first.substring(0, math.min(2, words.first.length)).toUpperCase();
    return (words.first[0] + words[1][0]).toUpperCase();
  }

  /// The image inside an uploaded logo, or null when the logo is absent, an address or damaged.
  static Uint8List? uploadedLogoBytes(String? url) {
    if (url == null || !url.startsWith('data:image/')) return null;
    try {
      return base64Decode(url.substring(url.indexOf(',') + 1));
    } on FormatException {
      return null;
    }
  }

  @override
  Widget build(BuildContext context) {
    final url = logoUrl;
    final uploaded = uploadedLogoBytes(url);
    final remote = url != null && (url.startsWith('https://') || url.startsWith('http://'));
    final usable = uploaded != null || remote;
    final fallback = Center(
      child: Text(_initials, style: TextStyle(color: dashNavy, fontWeight: FontWeight.w800, fontSize: size * 0.36, letterSpacing: 0.5)),
    );
    return Semantics(
      label: '$name logo',
      image: true,
      child: Container(
        width: size,
        height: size,
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(size * 0.28),
          border: Border.all(color: Colors.white.withValues(alpha: 0.6), width: 1.5),
        ),
        padding: usable ? EdgeInsets.all(size * 0.12) : EdgeInsets.zero,
        child: uploaded != null
            ? Image.memory(uploaded, fit: BoxFit.contain, gaplessPlayback: true, errorBuilder: (_, __, ___) => fallback)
            : remote
            ? Image.network(
                url,
                fit: BoxFit.contain,
                errorBuilder: (_, __, ___) => fallback,
                loadingBuilder: (context, child, progress) => progress == null ? child : fallback,
              )
            : fallback,
      ),
    );
  }
}

/// One headline figure: icon disc, small caps label, large value, one-line hint.
class StatTile extends StatelessWidget {
  const StatTile({super.key, required this.icon, required this.label, required this.value, this.hint, this.accent = dashBlue, this.onTap, this.wide = false});

  /// Opens the list behind the figure (Present Today -> Team attendance).
  final VoidCallback? onTap;
  final IconData icon;
  final String label;
  final String value;
  final String? hint;
  final Color accent;

  /// A full-width read-out: label and hint on the left, the figure large on the right.
  final bool wide;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    final radius = BorderRadius.circular(8);
    const slate = Color(0xFF64748B);
    final head = Row(children: [
      Icon(icon, size: 18, color: accent),
      const SizedBox(width: 4),
      Expanded(child: Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: theme.textTheme.bodySmall?.copyWith(color: slate, fontSize: 13))),
    ]);
    final hintText = hint == null ? null : Text(hint!, maxLines: 2, overflow: TextOverflow.ellipsis, style: theme.textTheme.bodySmall?.copyWith(color: slate, fontSize: 12));
    final content = Padding(
      padding: const EdgeInsets.all(12),
      child: wide
          ? Row(children: [
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [head, if (hintText != null) Padding(padding: const EdgeInsets.only(top: 4), child: hintText)])),
              const SizedBox(width: 12),
              Text(value, style: theme.textTheme.headlineSmall?.copyWith(color: const Color(0xFF0F172A), fontSize: 22, fontWeight: FontWeight.w600)),
            ])
          : Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
              head,
              const SizedBox(height: 4),
              FittedBox(fit: BoxFit.scaleDown, alignment: Alignment.centerLeft, child: Text(value, style: theme.textTheme.titleMedium?.copyWith(color: const Color(0xFF0F172A), fontSize: 18, fontWeight: FontWeight.w700))),
              if (hintText != null) Padding(padding: const EdgeInsets.only(top: 4), child: hintText),
            ]),
    );
    return Material(
      color: t.sheet,
      shape: RoundedRectangleBorder(borderRadius: radius, side: BorderSide(color: t.line)),
      clipBehavior: Clip.antiAlias,
      child: onTap == null ? content : InkWell(onTap: onTap, child: Semantics(button: true, child: content)),
    );
  }
}

/// Two columns of [StatTile]s.
class StatGrid extends StatelessWidget {
  const StatGrid({super.key, required this.tiles});
  final List<StatTile> tiles;

  @override
  Widget build(BuildContext context) {
    final rows = <Widget>[];
    void gap() {
      if (rows.isNotEmpty) rows.add(const SizedBox(height: 12));
    }

    final pair = <StatTile>[];
    void flush() {
      if (pair.isEmpty) return;
      gap();
      rows.add(IntrinsicHeight(
        child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Expanded(child: pair[0]),
          const SizedBox(width: 12),
          Expanded(child: pair.length > 1 ? pair[1] : const SizedBox.shrink()),
        ]),
      ));
      pair.clear();
    }

    for (final tile in tiles) {
      if (tile.wide) {
        flush();
        gap();
        rows.add(tile);
      } else {
        pair.add(tile);
        if (pair.length == 2) flush();
      }
    }
    flush();
    return Padding(padding: const EdgeInsets.symmetric(horizontal: 16), child: Column(children: rows));
  }
}

/// White rounded panel with a title and an optional trailing action.
class DashPanel extends StatelessWidget {
  const DashPanel({super.key, required this.title, required this.child, this.caption, this.actionLabel, this.onAction});

  final String title;
  final String? caption;
  final String? actionLabel;
  final VoidCallback? onAction;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: t.sheet, borderRadius: BorderRadius.circular(12), border: Border.all(color: const Color(0xFFD5DBE3))),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Semantics(header: true, child: Text(title, style: theme.textTheme.titleMedium?.copyWith(color: const Color(0xFF0F172A), fontSize: 18, fontWeight: FontWeight.w700))),
                if (caption != null) Text(caption!, style: theme.textTheme.bodySmall?.copyWith(color: t.inkSecondary)),
              ]),
            ),
            if (actionLabel != null) TextButton(onPressed: onAction, child: Text(actionLabel!)),
          ]),
          const SizedBox(height: 12),
          child,
        ]),
      ),
    );
  }
}

/// One slice of a [DonutChart].
class DonutSegment {
  const DonutSegment(this.label, this.value, this.color);
  final String label;
  final num value;
  final Color color;
}

/// Ring chart with the total in the middle and a legend underneath (a legend, not side labels,
/// so it fits a phone width).
class DonutChart extends StatelessWidget {
  const DonutChart({super.key, required this.segments, required this.centerLabel, this.semanticLabel, this.gridLegend = false, this.legendValueSuffix = '', this.sideLegend = false});

  final List<DonutSegment> segments;
  final String centerLabel;
  final String? semanticLabel;

  /// Legend as a two-column grid, label left and figure right (attendance); else a wrapped row.
  final bool gridLegend;
  final String legendValueSuffix;

  /// Smaller donut on the left and a one-column legend on the right (Stitch Leave Statistics).
  final bool sideLegend;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    final total = segments.fold<num>(0, (s, e) => s + e.value);
    final shown = segments.where((s) => s.value > 0).toList();
    if (sideLegend) {
      return Semantics(
        label: semanticLabel ?? '$centerLabel ${_n(total)}: ${shown.map((s) => '${s.label} ${_n(s.value)}').join(', ')}',
        child: Row(children: [
          SizedBox(
            width: 112,
            height: 112,
            child: Stack(alignment: Alignment.center, children: [
              CustomPaint(size: const Size.square(112), painter: _DonutPainter(shown, t.line, stroke: 13)),
              Column(mainAxisSize: MainAxisSize.min, children: [
                Text(_n(total), style: theme.textTheme.titleMedium?.copyWith(color: t.ink, fontWeight: FontWeight.w700)),
                Text(centerLabel, style: theme.textTheme.labelSmall?.copyWith(color: t.inkSecondary)),
              ]),
            ]),
          ),
          const SizedBox(width: 20),
          Expanded(
            child: Column(children: [
              for (final s in segments)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 3),
                  child: Row(children: [
                    Container(width: 10, height: 10, decoration: BoxDecoration(color: s.color, shape: BoxShape.circle)),
                    const SizedBox(width: 6),
                    Expanded(child: Text(s.label, maxLines: 1, overflow: TextOverflow.ellipsis, style: theme.textTheme.bodySmall?.copyWith(color: t.inkSecondary, fontSize: 13))),
                    Text('${_n(s.value)}$legendValueSuffix', style: theme.textTheme.bodyMedium?.copyWith(color: const Color(0xFF0F172A), fontWeight: FontWeight.w600)),
                  ]),
                ),
            ]),
          ),
        ]),
      );
    }
    return Semantics(
      label: semanticLabel ?? '$centerLabel ${_n(total)}: ${shown.map((s) => '${s.label} ${_n(s.value)}').join(', ')}',
      child: Column(children: [
        SizedBox(
          width: 150,
          height: 150,
          child: Stack(alignment: Alignment.center, children: [
            CustomPaint(size: const Size.square(150), painter: _DonutPainter(shown, t.line)),
            Column(mainAxisSize: MainAxisSize.min, children: [
              Text(_n(total), style: theme.textTheme.headlineSmall?.copyWith(color: t.ink, fontWeight: FontWeight.w800)),
              Text(centerLabel.toUpperCase(), style: theme.textTheme.labelSmall?.copyWith(color: t.inkSecondary, letterSpacing: 0.6)),
            ]),
          ]),
        ),
        const SizedBox(height: 12),
        if (gridLegend)
          Wrap(runSpacing: 8, children: [
            for (final s in segments)
              FractionallySizedBox(
                widthFactor: 0.5,
                child: Padding(
                  padding: EdgeInsets.only(right: segments.indexOf(s).isEven ? 16 : 0, left: segments.indexOf(s).isEven ? 0 : 16),
                  child: Row(children: [
                    Container(width: 10, height: 10, decoration: BoxDecoration(color: s.color, shape: BoxShape.circle)),
                    const SizedBox(width: 4),
                    Expanded(child: Text(s.label, maxLines: 1, overflow: TextOverflow.ellipsis, style: theme.textTheme.bodySmall?.copyWith(color: t.inkSecondary, fontSize: 13))),
                    Text('${_n(s.value)}$legendValueSuffix', style: theme.textTheme.bodyMedium?.copyWith(color: const Color(0xFF0F172A), fontWeight: FontWeight.w600)),
                  ]),
                ),
              ),
          ])
        else
        Wrap(spacing: 16, runSpacing: 6, alignment: WrapAlignment.center, children: [
          for (final s in shown)
            Row(mainAxisSize: MainAxisSize.min, children: [
              Container(width: 8, height: 8, decoration: BoxDecoration(color: s.color, shape: BoxShape.circle)),
              const SizedBox(width: 6),
              Text('${s.label} ${_n(s.value)}', style: theme.textTheme.bodySmall?.copyWith(color: t.inkSecondary)),
            ]),
        ]),
      ]),
    );
  }
}

String _n(num v) => v == v.roundToDouble() ? v.toInt().toString() : v.toStringAsFixed(1);

class _DonutPainter extends CustomPainter {
  _DonutPainter(this.segments, this.track, {this.stroke = 16});
  final List<DonutSegment> segments;
  final Color track;
  final double stroke;

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Offset.zero & size;
    final arc = rect.deflate(stroke / 2);
    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke;
    canvas.drawArc(arc, 0, math.pi * 2, false, paint..color = track);
    final total = segments.fold<num>(0, (s, e) => s + e.value);
    if (total <= 0) return;
    var start = -math.pi / 2;
    for (final s in segments) {
      final sweep = (s.value / total) * math.pi * 2;
      canvas.drawArc(arc, start, math.max(sweep - (segments.length > 1 ? 0.03 : 0), 0.001), false, paint..color = s.color);
      start += sweep;
    }
  }

  @override
  bool shouldRepaint(_DonutPainter old) => old.segments != segments || old.track != track;
}

/// One bar of a [BarChart].
class BarDatum {
  const BarDatum(this.label, this.value, {this.highlight = false});
  final String label;
  final double value;
  final bool highlight;
}

/// Simple vertical bars with the value above each non-zero bar; the highlighted one is cyan.
class BarChart extends StatelessWidget {
  const BarChart({super.key, required this.bars, this.height = 150, this.unit = 'h', this.semanticLabel});

  final List<BarDatum> bars;
  final double height;
  final String unit;
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    final max = bars.fold<double>(8, (m, b) => math.max(m, b.value));
    return Semantics(
      label: semanticLabel ?? bars.map((b) => '${b.label} ${_n(b.value)}$unit').join(', '),
      child: SizedBox(
        height: height + 22,
        child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
          for (final b in bars)
            Expanded(
              child: Column(mainAxisAlignment: MainAxisAlignment.end, children: [
                if (b.value > 0) Text('${_n(b.value)}$unit', maxLines: 1, style: theme.textTheme.labelSmall?.copyWith(color: t.inkSecondary, fontSize: 11)),
                const SizedBox(height: 2),
                Container(
                  width: 18,
                  height: math.max(b.value / max * (height - 16), b.value > 0 ? 3 : 2),
                  decoration: BoxDecoration(
                    color: b.value == 0 ? t.line : (b.highlight ? dashCyan : dashBlue),
                    borderRadius: const BorderRadius.vertical(top: Radius.circular(5)),
                  ),
                ),
                const SizedBox(height: 4),
                Text(b.label, style: theme.textTheme.labelSmall?.copyWith(color: b.highlight ? t.ink : t.inkSecondary, fontWeight: b.highlight ? FontWeight.w700 : FontWeight.w400)),
              ]),
            ),
        ]),
      ),
    );
  }
}

/// Compact row for short lists inside a [DashPanel] (needs-attention, activity, approvals).
class DashListRow extends StatelessWidget {
  const DashListRow({super.key, required this.icon, required this.title, this.caption, this.trailing, this.onTap, this.iconColor, this.iconBackground});

  /// Round tinted icon (Stitch); both null keeps the default blue rounded square.
  final Color? iconColor;
  final Color? iconBackground;

  final IconData icon;
  final String title;
  final String? caption;
  final Widget? trailing;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(12),
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 48),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 8),
          child: Row(children: [
            Container(
              width: 36,
              height: 36,
              decoration: BoxDecoration(color: iconBackground ?? t.actionSubtle, shape: iconBackground == null ? BoxShape.rectangle : BoxShape.circle, borderRadius: iconBackground == null ? BorderRadius.circular(8) : null),
              child: Icon(icon, size: 18, color: iconColor ?? t.action),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(title, maxLines: 2, overflow: TextOverflow.ellipsis, style: theme.textTheme.bodyMedium?.copyWith(color: const Color(0xFF0F172A), fontWeight: FontWeight.w600)),
                if (caption != null) Text(caption!, maxLines: 1, overflow: TextOverflow.ellipsis, style: theme.textTheme.bodySmall?.copyWith(color: const Color(0xFF64748B), fontSize: 13)),
              ]),
            ),
            if (trailing != null) trailing! else if (onTap != null) Icon(Icons.chevron_right, color: t.inkTertiary),
          ]),
        ),
      ),
    );
  }
}

/// The hairline between two list rows inside a [DashPanel] (Stitch `divide-y divide-line`).
class DashRowDivider extends StatelessWidget {
  const DashRowDivider({super.key});

  @override
  Widget build(BuildContext context) => const Divider(height: 1, thickness: 1, color: Color(0xFFDDE3EA));
}

/// [rows] with a [DashRowDivider] between each pair.
List<Widget> dashDivided(List<Widget> rows) => [
      for (var i = 0; i < rows.length; i++) ...[if (i > 0) const DashRowDivider(), rows[i]],
    ];
