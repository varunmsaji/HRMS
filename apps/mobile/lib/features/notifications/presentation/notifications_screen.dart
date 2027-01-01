import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../auth/state/auth_controller.dart';
import '../../../core/nav/nav_entries.dart';
import '../../../core/api/api_error.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/widgets/ui.dart';
import '../data/notification_repository.dart';
import '../domain/app_notification.dart';
import '../state/unread_count.dart';

/// The full notification list: newest first, All/Unread, pull to refresh, load more on scroll.
class NotificationsScreen extends ConsumerStatefulWidget {
  const NotificationsScreen({super.key});

  @override
  ConsumerState<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends ConsumerState<NotificationsScreen> {
  static const _perPage = 20;
  final _scroll = ScrollController();
  final _items = <AppNotification>[];
  bool _unreadOnly = false;
  bool _loading = true;
  bool _loadingMore = false;
  bool _moreFailed = false;
  bool _hasMore = false;
  int _page = 1;
  String? _error;

  @override
  void initState() {
    super.initState();
    _scroll.addListener(() {
      if (_scroll.position.pixels > _scroll.position.maxScrollExtent - 200) _loadMore();
    });
    _reload();
  }

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _reload() async {
    setState(() {
      _loading = _items.isEmpty;
      _error = null;
    });
    try {
      final env = await ref.read(notificationRepositoryProvider).list(page: 1, perPage: _perPage, unreadOnly: _unreadOnly);
      if (!mounted) return;
      setState(() {
        _items
          ..clear()
          ..addAll(env.data);
        _page = 1;
        _hasMore = env.pagination != null && env.pagination!.page < env.pagination!.totalPages;
      });
      ref.read(unreadCountProvider.notifier).refresh();
    } catch (e) {
      if (mounted) setState(() => _error = describeApiError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _loadMore() async {
    if (_loadingMore || !_hasMore || _loading) return;
    setState(() {
      _loadingMore = true;
      _moreFailed = false;
    });
    try {
      final env = await ref.read(notificationRepositoryProvider).list(page: _page + 1, perPage: _perPage, unreadOnly: _unreadOnly);
      if (!mounted) return;
      final known = _items.map((n) => n.id).toSet();
      setState(() {
        _items.addAll(env.data.where((n) => !known.contains(n.id)));
        _page += 1;
        _hasMore = env.pagination != null && env.pagination!.page < env.pagination!.totalPages;
      });
    } catch (_) {
      // Keep what is shown and say so at the end of the list (audit MOB-UX-036).
      if (mounted) setState(() => _moreFailed = true);
    } finally {
      if (mounted) setState(() => _loadingMore = false);
    }
  }

  Future<void> _open(AppNotification n) async {
    final path = safeNotificationPath(n.actionUrl, type: n.type, canSeeTeam: menuAllows(teamAttendancePath, ref.read(authControllerProvider).user?.permissions ?? const []));
    final repo = ref.read(notificationRepositoryProvider);
    if (!n.isRead) {
      // Persist "read" first (best effort) so the badge is right when the user comes back.
      try {
        await repo.markRead(n.id);
        if (mounted) {
          setState(() {
            final i = _items.indexWhere((x) => x.id == n.id);
            if (i >= 0) _items[i] = n.asRead();
          });
        }
      } catch (_) {/* navigation must not depend on it */}
      ref.read(unreadCountProvider.notifier).refresh();
    }
    if (path != null && mounted) {
      await context.push(path);
      if (mounted) ref.read(unreadCountProvider.notifier).refresh();
    }
  }

  Future<void> _markAll() async {
    try {
      final unread = await ref.read(notificationRepositoryProvider).markAllRead();
      ref.read(unreadCountProvider.notifier).set(unread);
      await _reload();
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(describeApiError(e))));
    }
  }

  @override
  Widget build(BuildContext context) {
    final unread = ref.watch(unreadCountProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Notifications'),
        actions: [TextButton(onPressed: unread > 0 ? _markAll : null, child: const Text('Mark all as read'))],
      ),
      body: Column(children: [
        Container(
          width: double.infinity,
          color: Colors.white,
          padding: const EdgeInsets.fromLTRB(16, 4, 16, 12),
          child: Wrap(spacing: 8, children: [
            for (final (label, unreadOnly) in const [('All', false), ('Unread', true)])
              ChoiceChip(
                label: Text(label),
                selected: _unreadOnly == unreadOnly,
                showCheckmark: false,
                shape: const StadiumBorder(),
                side: BorderSide(color: _unreadOnly == unreadOnly ? Sp.primary : Sp.border),
                backgroundColor: Colors.white,
                selectedColor: Sp.primary,
                labelStyle: TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: _unreadOnly == unreadOnly ? Colors.white : const Color(0xFF334155)),
                onSelected: (_) {
                  setState(() => _unreadOnly = unreadOnly);
                  _reload();
                },
              ),
          ]),
        ),
        Expanded(child: _body()),
      ]),
    );
  }

  Widget _body() {
    // The shared loading, error and empty visuals (audit MOB-UX-044).
    if (_loading) return const ListSkeleton(count: 6);
    if (_error != null) {
      return StateMessage(icon: Icons.cloud_off_rounded, tone: Tone.danger, title: 'Couldn\'t load notifications', message: _error, actionLabel: 'Try again', onAction: _reload);
    }
    return RefreshIndicator(
      onRefresh: _reload,
      child: _items.isEmpty
          ? ListView(controller: _scroll, physics: const AlwaysScrollableScrollPhysics(), children: [
              SizedBox(
                height: 360,
                child: StateMessage(
                  icon: Icons.notifications_none_rounded,
                  title: _unreadOnly ? 'No unread notifications' : 'No notifications yet',
                  message: _unreadOnly ? 'Everything here has been read.' : 'You\'ll be told here when a request is decided or something needs you.',
                ),
              ),
            ])
          : _grouped(),
    );
  }
}

extension on _NotificationsScreenState {
  /// Today / Earlier sections, as the Stitch list shows them. Rows are the same tiles as before.
  Widget _grouped() {
    final now = DateTime.now();
    bool today(AppNotification n) {
      final t = DateTime.tryParse(n.createdAt)?.toLocal();
      return t != null && t.year == now.year && t.month == now.month && t.day == now.day;
    }

    final rows = <Object>[];
    String? last;
    for (final n in _items) {
      final section = today(n) ? 'TODAY' : 'EARLIER';
      if (section != last) rows.add(section);
      last = section;
      rows.add(n);
    }
    return ListView.builder(
      controller: _scroll,
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      itemCount: rows.length + (_loadingMore || _moreFailed ? 1 : 0),
      itemBuilder: (context, i) {
        if (i == rows.length) {
          return _moreFailed
              ? Center(child: TextButton.icon(onPressed: _loadMore, icon: const Icon(Icons.refresh_rounded), label: const Text('Couldn\'t load more · Try again')))
              : const Padding(padding: EdgeInsets.all(16), child: Center(child: CircularProgressIndicator()));
        }
        final row = rows[i];
        if (row is String) return Padding(padding: const EdgeInsets.fromLTRB(4, 4, 0, 8), child: Text(row, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, letterSpacing: 0.6, color: Sp.slate500)));
        final n = row as AppNotification;
        return Padding(padding: const EdgeInsets.only(bottom: 12), child: _NotificationTile(notification: n, onTap: () => _open(n)));
      },
    );
  }
}

class _NotificationTile extends StatelessWidget {
  const _NotificationTile({required this.notification, required this.onTap});
  final AppNotification notification;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final n = notification;
    final scheme = Theme.of(context).colorScheme;
    return Material(
      color: n.isRead ? Colors.white : const Color(0xFFEFF6FF),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8), side: BorderSide(color: n.isRead ? Sp.border : const Color(0xFFBFDBFE))),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            CircleAvatar(
              radius: 18,
              backgroundColor: n.isRead ? scheme.surfaceContainerHighest : scheme.primary.withValues(alpha: 0.12),
              child: Icon(n.type == 'FACE_ENROLLMENT_REQUESTED' ? Icons.face_retouching_natural : Icons.notifications_none_rounded, size: 20, color: n.isRead ? scheme.onSurfaceVariant : scheme.primary),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Expanded(child: Text(n.title, style: TextStyle(fontWeight: n.isRead ? FontWeight.w500 : FontWeight.w700))),
                  if (!n.isRead) Container(key: const Key('unread-dot'), margin: const EdgeInsets.only(top: 6, left: 8), width: 8, height: 8, decoration: BoxDecoration(color: scheme.primary, shape: BoxShape.circle)),
                ]),
                const SizedBox(height: 2),
                Text(n.body, style: TextStyle(fontSize: 13, color: scheme.onSurfaceVariant)),
                const SizedBox(height: 4),
                Row(children: [
                  Text(notificationAge(n.createdAt), style: TextStyle(fontSize: 11, color: scheme.onSurfaceVariant)),
                  if (!n.isRead && n.actionLabel != null) ...[
                    const SizedBox(width: 8),
                    Flexible(child: Text('${n.actionLabel} →', overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: scheme.primary))),
                  ],
                ]),
              ]),
            ),
          ]),
        ),
      ),
    );
  }
}
