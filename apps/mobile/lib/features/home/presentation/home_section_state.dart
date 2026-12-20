import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/server_reachability.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_widget.dart';
import '../../../core/time.dart';
import '../../../core/widgets/stitch_widgets.dart';
import 'dashboard_design.dart';

/// True when [a] has nothing to show because its read failed. A refresh that fails while an earlier
/// value is still held is not this: the held value stays on screen (see [HomeConnectionNotice]).
bool homeReadFailed(AsyncValue<Object?>? a) => a != null && a.hasError && !a.hasValue;

/// True when a refresh failed but an earlier value is still held, i.e. what is on screen is stale.
bool homeRefreshFailed(AsyncValue<Object?>? a) => a != null && a.hasError && a.hasValue;

/// A Home card that could not be loaded. It says so and offers to re-read just that resource, so a
/// failed read is never mistaken for "nothing here" and no default figure is shown in its place.
class HomeSectionError extends StatelessWidget {
  const HomeSectionError({super.key, required this.message, required this.onRetry});

  /// "Couldn't load payslips." style, naming what is missing.
  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => Semantics(
        container: true,
        liveRegion: true,
        child: SpCard(
          padding: const EdgeInsets.fromLTRB(16, 8, 8, 8),
          child: Row(children: [
            const AppIconView(AppIcon.loadError, size: AppIconSize.lg, color: Dd.red),
            const SizedBox(width: 12),
            Expanded(child: Text(message, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: Sp.ink))),
            // A 48 dp target at any text size, with the section named for screen readers.
            TextButton(
              onPressed: onRetry,
              style: TextButton.styleFrom(minimumSize: const Size(48, 48), padding: const EdgeInsets.symmetric(horizontal: 12)),
              child: Semantics(label: 'Retry. $message', excludeSemantics: true, child: const Text('Retry')),
            ),
          ]),
        ),
      );
}

/// Shown only while the app has actually failed to reach the server (a request got no response).
/// It does not claim the phone is offline, and it shows "last updated" only from a real timestamp.
/// An error *response* from a reachable server does not trigger it.
class HomeConnectionNotice extends StatelessWidget {
  const HomeConnectionNotice({super.key, required this.zone, required this.reconnecting, required this.onRetry});
  final String zone;

  /// A re-read is in flight, so say so instead of offering Retry again.
  final bool reconnecting;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final tracker = ServerReachabilityTracker.instance;
    return ValueListenableBuilder<ServerReachability>(
      valueListenable: tracker.status,
      builder: (context, status, _) {
        if (status != ServerReachability.unreachable) return const SizedBox.shrink();
        final last = tracker.lastSuccessAt;
        final updated = last == null ? null : 'Last updated ${formatClockTime(last.toUtc().toIso8601String(), zone, withZone: false)}';
        final title = reconnecting ? 'Reconnecting…' : "Can't reach the server";
        final detail = [if (!reconnecting) 'What you see may be out of date.', if (updated != null) updated].join(' ');
        return Semantics(
          container: true,
          liveRegion: true,
          child: Material(
            color: Dd.amberBg,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 4, 8, 4),
              child: Row(children: [
                const AppIconView(AppIcon.statusWarning, size: AppIconSize.md, color: Dd.amberFg),
                const SizedBox(width: 10),
                Expanded(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(vertical: 6),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(title, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: Dd.ink)),
                      if (detail.isNotEmpty) Text(detail, style: const TextStyle(fontSize: 12, color: Dd.ink)),
                    ]),
                  ),
                ),
                if (!reconnecting)
                  TextButton(onPressed: onRetry, style: TextButton.styleFrom(minimumSize: const Size(48, 48), foregroundColor: Dd.amberFg), child: const Text('Retry')),
              ]),
            ),
          ),
        );
      },
    );
  }
}
