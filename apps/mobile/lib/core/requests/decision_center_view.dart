import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../api/api_error.dart';
import '../icons/app_icon.dart';
import '../icons/app_icon_widget.dart';
import '../theme/app_theme.dart';
import '../widgets/ui.dart';

/// One headline figure at the top of a decision centre.
class DecisionStat {
  const DecisionStat(this.label, this.value, {this.note, this.needsAction = false, this.icon, this.accent});
  final String label;
  final AppIcon? icon;

  /// Colour of the tile's icon (the dashboard's stat-tile accent).
  final Color? accent;
  final String value;
  final String? note;
  final bool needsAction;
}

/// The frame shared by the approver screens for leave and attendance corrections (web
/// `components/*/decision-center.tsx`): headline figures, status tabs with counts, and the request
/// cards of the chosen tab. Every figure is the backend's; a slower answer for a tab the user has
/// left never overwrites the current one.
class DecisionCenterView<T> extends StatefulWidget {
  const DecisionCenterView({
    super.key,
    required this.tabs,
    required this.load,
    required this.stats,
    required this.count,
    required this.cards,
    required this.forbiddenMessage,
    required this.narrowHint,
    required this.emptyIcon,
    this.pendingHint,
  });

  /// Tab key and label.
  final List<(String, String)> tabs;
  final Future<T> Function(String tab) load;
  final List<DecisionStat> Function(T data) stats;

  /// How many requests the tab holds in all (the server sends at most a page of them).
  final int Function(T data, String tab) count;

  /// The cards of the current answer. Call the callback after a decision to refresh.
  final List<Widget> Function(BuildContext context, T data, VoidCallback reload) cards;
  final String forbiddenMessage;

  /// Where to go for the rest when the server sent only part of a tab.
  final String narrowHint;
  final IconData emptyIcon;

  /// A line shown above the cards of the pending tab (how to use the swipe shortcut).
  final String? pendingHint;

  @override
  State<DecisionCenterView<T>> createState() => _DecisionCenterViewState<T>();
}

class _DecisionCenterViewState<T> extends State<DecisionCenterView<T>> {
  late String _tab = widget.tabs.first.$1;
  T? _data;
  bool _loading = true;
  ApiError? _error;
  int _request = 0;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final mine = ++_request;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await widget.load(_tab);
      if (mounted && mine == _request) setState(() => _data = data);
    } catch (e) {
      if (mounted && mine == _request) setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'));
    } finally {
      if (mounted && mine == _request) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final data = _data;
    final scheme = Theme.of(context).colorScheme;
    final cards = data == null || _loading ? const <Widget>[] : widget.cards(context, data, _load);
    final tabStrip = DecisionTabBar(
      tabs: [for (final (key, label) in widget.tabs) (key, data == null ? label : '$label (${widget.count(data, key)})')],
      selected: _tab,
      onSelected: (key) {
        setState(() => _tab = key);
        _load();
      },
    );
    return Column(children: [
      tabStrip,
      Expanded(
        child: RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
        children: [
          if (data != null) _StatGrid(stats: widget.stats(data)),
          const SizedBox(height: 16),
          if (_error != null)
            StateMessage(icon: Icons.cloud_off_rounded, tone: Tone.danger, title: 'Couldn\'t load requests', message: _error!.status == 403 ? widget.forbiddenMessage : describeApiError(_error!), actionLabel: 'Try again', onAction: _load)
          else if (_loading)
            const ListSkeleton(count: 3, embedded: true)
          else if (cards.isEmpty)
            _tab == 'pending'
                ? StateMessage(icon: widget.emptyIcon, tone: Tone.success, title: 'Nothing awaiting your decision', message: 'New requests appear here as soon as they are submitted.')
                : StateMessage(icon: widget.emptyIcon, title: 'Nothing here yet', message: 'Requests appear here once they are decided.')
          else ...[
            if (_tab == 'pending' && widget.pendingHint != null)
              Padding(padding: const EdgeInsets.only(bottom: 10, left: 2), child: Text(widget.pendingHint!, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: Color(0xFF52606D)))),
            for (final card in cards) Padding(padding: const EdgeInsets.only(bottom: 16), child: card),
            if (data != null && widget.count(data, _tab) > cards.length)
              Text('Showing ${cards.length} of ${widget.count(data, _tab)}. ${widget.narrowHint}', textAlign: TextAlign.center, style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant)),
          ],
        ],
      ),
    ),
      ),
    ]);
  }
}

/// The white underlined tab strip under the app bar (Stitch decision centre).
class DecisionTabBar extends StatelessWidget {
  const DecisionTabBar({super.key, required this.tabs, required this.selected, required this.onSelected});
  final List<(String, String)> tabs;
  final String selected;
  final ValueChanged<String> onSelected;

  @override
  Widget build(BuildContext context) => Container(
        width: double.infinity,
        decoration: const BoxDecoration(color: Colors.white, border: Border(bottom: BorderSide(color: _line))),
        child: SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          padding: const EdgeInsets.symmetric(horizontal: 16),
          child: Row(children: [
            for (final (key, label) in tabs)
              Semantics(
                button: true,
                selected: selected == key,
                child: InkWell(
                  onTap: () => onSelected(key),
                  child: Container(
                    constraints: const BoxConstraints(minHeight: 48),
                    margin: const EdgeInsets.only(right: 20),
                    alignment: Alignment.center,
                    decoration: BoxDecoration(border: Border(bottom: BorderSide(width: 2, color: selected == key ? _blue : Colors.transparent))),
                    child: Text(label, style: TextStyle(fontSize: 14, fontWeight: selected == key ? FontWeight.w600 : FontWeight.w400, color: selected == key ? _blue : const Color(0xFF64748B))),
                  ),
                ),
              ),
          ]),
        ),
      );
}

const _blue = Color(0xFF2563EB);
const _line = Color(0xFFE4E7EB);
const _inset = Color(0xFFF7F8FA);

class _StatGrid extends StatelessWidget {
  const _StatGrid({required this.stats});
  final List<DecisionStat> stats;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, box) {
        final width = (box.maxWidth - 10) / 2;
        return Wrap(spacing: 10, runSpacing: 10, children: [
          for (final s in stats)
            SizedBox(
              width: width,
              child: Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(12), border: Border.all(color: _line)),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Expanded(child: Text(s.label, style: const TextStyle(fontSize: 13, color: Color(0xFF64748B)))),
                    if (s.icon != null) Padding(padding: const EdgeInsets.only(left: 4), child: AppIconView(s.icon!, size: AppIconSize.smPlus, color: s.needsAction ? const Color(0xFFB45309) : (s.accent ?? _blue))),
                  ]),
                  const SizedBox(height: 6),
                  Text(s.value, style: TextStyle(fontSize: 22, height: 1.25, fontWeight: FontWeight.w700, fontFeatures: const [FontFeature.tabularFigures()], color: s.needsAction ? const Color(0xFFB45309) : const Color(0xFF0F172A))),
                  if (s.needsAction) const Padding(padding: EdgeInsets.only(top: 4), child: Text('Action required', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFFB45309)))),
                  if (s.note != null) Padding(padding: const EdgeInsets.only(top: 4), child: Text(s.note!, style: const TextStyle(fontSize: 12, color: Color(0xFF64748B)))),
                ]),
              ),
            ),
        ]);
      },
    );
  }
}

/// The request card of the Stitch design: white, 1px line, a header band with a bottom border, then
/// the body.
class DecisionCardShell extends StatelessWidget {
  const DecisionCardShell({super.key, required this.header, required this.children});
  final Widget header;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(12), border: Border.all(color: _line), boxShadow: const [BoxShadow(color: Color(0x0D000000), blurRadius: 2, offset: Offset(0, 1))]),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Container(padding: const EdgeInsets.fromLTRB(16, 16, 16, 14), decoration: const BoxDecoration(border: Border(bottom: BorderSide(color: _line))), child: header),
        Padding(padding: const EdgeInsets.all(16), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: children)),
      ]),
    );
  }
}

/// The blue calendar tile ("DEC / 22") beside a request's date.
class DecisionDateTile extends StatelessWidget {
  const DecisionDateTile({super.key, required this.month, required this.day});
  final String month;
  final String day;

  @override
  Widget build(BuildContext context) => Container(
        width: 48,
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(borderRadius: BorderRadius.circular(8), border: Border.all(color: const Color(0x331D4ED8))),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Container(width: double.infinity, color: const Color(0xFF1D4ED8), padding: const EdgeInsets.symmetric(vertical: 2), child: Text(month, textAlign: TextAlign.center, style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700, letterSpacing: 0.8, color: Colors.white))),
          Container(width: double.infinity, color: _blue, padding: const EdgeInsets.symmetric(vertical: 6), child: Text(day, textAlign: TextAlign.center, style: const TextStyle(fontSize: 18, height: 1, fontWeight: FontWeight.w700, color: Colors.white))),
        ]),
      );
}

/// A pale banner with an icon and a line of text (clash / info).
class DecisionBanner extends StatelessWidget {
  const DecisionBanner({super.key, required this.icon, required this.text, required this.bg, required this.fg, this.border});
  final AppIcon icon;
  final String text;
  final Color bg;
  final Color fg;
  final Color? border;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(8), border: Border.all(color: border ?? fg.withValues(alpha: 0.2))),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          AppIconView(icon, size: AppIconSize.smPlus, color: fg),
          const SizedBox(width: 10),
          Expanded(child: Text(text, style: TextStyle(fontSize: 13, fontWeight: FontWeight.w500, color: fg))),
        ]),
      );
}

/// "Reason" quote with a blue left rule.
class DecisionQuote extends StatelessWidget {
  const DecisionQuote({super.key, required this.text});
  final String text;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        decoration: const BoxDecoration(color: Color(0x99F3F3FE), border: Border(left: BorderSide(width: 2, color: _blue)), borderRadius: BorderRadius.horizontal(right: Radius.circular(8))),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const AppIconView(AppIcon.quote, size: AppIconSize.smPlus, color: _blue),
          const SizedBox(width: 10),
          Expanded(child: Text('“$text”', style: const TextStyle(fontSize: 13, color: Color(0xFF0F172A)))),
        ]),
      );
}

/// A small boxed figure ("Current / 6.0d") in a row of three.
class DecisionCell extends StatelessWidget {
  const DecisionCell({super.key, required this.label, required this.value, this.fg, this.bg = _inset, this.border});
  final String label;
  final String value;
  final Color? fg;
  final Color bg;
  final Color? border;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 8),
        decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(8), border: border == null ? null : Border.all(color: border!)),
        child: Column(children: [
          Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 11, color: fg ?? const Color(0xFF52606D))),
          const SizedBox(height: 2),
          Text(value, textAlign: TextAlign.center, style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: fg ?? const Color(0xFF0F172A))),
        ]),
      );
}

/// A labelled block inside a request card.
class DecisionBlock extends StatelessWidget {
  const DecisionBlock({super.key, required this.title, required this.children, this.trailing, this.accent = false});
  final String title;
  final String? trailing;
  final List<Widget> children;

  /// The blue "requested" variant.
  final bool accent;

  @override
  Widget build(BuildContext context) {
    final fg = accent ? _blue : const Color(0xFF52606D);
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: accent ? const Color(0x99EFF6FF) : _inset,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: accent ? const Color(0x402563EB) : _line),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Expanded(child: Text(title.toUpperCase(), style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, letterSpacing: 0.5, color: fg))),
          if (trailing != null) Flexible(child: Text(trailing!, textAlign: TextAlign.end, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: _blue))),
        ]),
        const SizedBox(height: 10),
        ...children,
      ]),
    );
  }
}

/// Who is asking, shown at the top of a request card.
class DecisionCardHeader extends StatelessWidget {
  const DecisionCardHeader({super.key, required this.name, this.code, required this.lines, required this.status});
  final String name;
  final String? code;
  final List<String> lines;
  final Widget status;

  String get _initials {
    final w = name.trim().split(RegExp(r'\s+')).where((x) => x.isNotEmpty).toList();
    if (w.isEmpty) return '?';
    return (w.first[0] + (w.length > 1 ? w[1][0] : '')).toUpperCase();
  }

  @override
  Widget build(BuildContext context) {
    return Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Container(
        width: 40,
        height: 40,
        alignment: Alignment.center,
        decoration: const BoxDecoration(shape: BoxShape.circle, color: Color(0xFFF5F3FF)),
        child: Text(_initials, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Color(0xFF6D28D9))),
      ),
      const SizedBox(width: 12),
      Expanded(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Wrap(spacing: 6, runSpacing: 2, crossAxisAlignment: WrapCrossAlignment.center, children: [
            Text(name, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: Color(0xFF0F172A))),
            if (code != null) Container(padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2), decoration: BoxDecoration(color: _inset, border: Border.all(color: _line), borderRadius: BorderRadius.circular(6)), child: Text(code!, style: const TextStyle(fontSize: 12, color: Color(0xFF52606D)))),
          ]),
          for (final l in lines) Padding(padding: const EdgeInsets.only(top: 2), child: Text(l, style: const TextStyle(fontSize: 13, color: Color(0xFF52606D)))),
          const SizedBox(height: 8),
          // A chip does not wrap; on a narrow phone at large text it shrinks instead of overflowing.
          FittedBox(fit: BoxFit.scaleDown, alignment: Alignment.centerLeft, child: status),
        ]),
      ),
    ]);
  }
}

/// "View details", and Decline and Approve for someone who may decide it.
class DecisionCardFooter extends StatelessWidget {
  const DecisionCardFooter({super.key, required this.detailsLabel, required this.onDetails, required this.approveLabel, this.onDecline, this.onApprove});
  final String detailsLabel;
  final VoidCallback onDetails;
  final String approveLabel;
  final VoidCallback? onDecline;
  final VoidCallback? onApprove;

  @override
  Widget build(BuildContext context) {
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      if (onApprove != null) ...[
        Row(children: [
          Expanded(
            child: OutlinedButton(
              style: OutlinedButton.styleFrom(minimumSize: const Size(0, 48), foregroundColor: const Color(0xFFB91C1C), side: const BorderSide(color: Color(0xFFCBD2D9)), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)), padding: const EdgeInsets.symmetric(horizontal: 8)),
              onPressed: onDecline,
              child: const FittedBox(fit: BoxFit.scaleDown, child: Row(mainAxisSize: MainAxisSize.min, children: [AppIconView(AppIcon.decisionReject, size: AppIconSize.smPlus), SizedBox(width: 6), Text('Reject')])),
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size(0, 48), backgroundColor: _blue, foregroundColor: Colors.white, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)), padding: const EdgeInsets.symmetric(horizontal: 8)),
              onPressed: onApprove,
              child: FittedBox(fit: BoxFit.scaleDown, child: Row(mainAxisSize: MainAxisSize.min, children: [const AppIconView(AppIcon.decisionApprove, size: AppIconSize.smPlus), const SizedBox(width: 6), Text(approveLabel)])),
            ),
          ),
        ]),
        const SizedBox(height: 6),
      ],
      Center(
        child: TextButton(
          style: TextButton.styleFrom(foregroundColor: _blue),
          onPressed: onDetails,
          child: Row(mainAxisSize: MainAxisSize.min, children: [Flexible(child: Text(detailsLabel)), const AppIconView(AppIcon.chevronRight, size: AppIconSize.smPlus)]),
        ),
      ),
    ]);
  }
}


/// A shortcut for the Reject and Approve buttons of a request card: swipe right to approve, left to
/// reject.
///
/// A swipe never decides anything by itself. It opens exactly what the button opens (the review
/// dialog, with its rules, its optional comment and the required reason for a rejection), and the
/// card springs back until that is confirmed. So an accidental swipe costs one dismissed dialog,
/// not a decision that moves a leave balance or a payroll input. The buttons stay on the card for
/// anyone who prefers them or uses a screen reader.
class SwipeToDecide extends StatelessWidget {
  const SwipeToDecide({super.key, required this.id, required this.enabled, required this.approveLabel, required this.onApprove, required this.onReject, required this.child});

  /// The request's id, so each card is its own swipe target.
  final String id;

  /// False when the viewer cannot decide this request (not pending, or their own).
  final bool enabled;
  final String approveLabel;
  final VoidCallback onApprove;
  final VoidCallback onReject;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    if (!enabled) return child;
    final approve = toneColors(context, Tone.success);
    final reject = toneColors(context, Tone.danger);
    Widget hint(Color bg, Color fg, IconData icon, String label, Alignment align) => Container(
          alignment: align,
          padding: const EdgeInsets.symmetric(horizontal: 20),
          decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(AppRadii.card)),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            if (align == Alignment.centerLeft) Icon(icon, color: fg),
            const SizedBox(width: 8),
            Text(label, style: TextStyle(color: fg, fontWeight: FontWeight.w700)),
            const SizedBox(width: 8),
            if (align == Alignment.centerRight) Icon(icon, color: fg),
          ]),
        );
    return Dismissible(
      key: ValueKey('swipe-decide-$id'),
      background: hint(approve.bg, approve.fg, Icons.check_circle_outline_rounded, approveLabel, Alignment.centerLeft),
      secondaryBackground: hint(reject.bg, reject.fg, Icons.cancel_outlined, 'Reject', Alignment.centerRight),
      dismissThresholds: const {DismissDirection.startToEnd: 0.4, DismissDirection.endToStart: 0.4},
      confirmDismiss: (direction) async {
        HapticFeedback.selectionClick();
        // Open the same step the button opens, then let the card go back where it was.
        if (direction == DismissDirection.startToEnd) {
          onApprove();
        } else {
          onReject();
        }
        return false;
      },
      child: child,
    );
  }
}
