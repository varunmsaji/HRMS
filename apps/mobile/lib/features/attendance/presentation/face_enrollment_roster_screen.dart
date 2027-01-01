import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_set.dart';
import '../../../core/theme/employee_theme_scope.dart';
import '../../../core/widgets/ui.dart';
import '../../auth/state/auth_controller.dart';
import '../data/attendance_repository.dart';
import '../domain/face_roster.dart';
import 'face_enrollment_admin_card.dart';

/// Also the most people opened in one request (the server allows 100), so "select everyone on this
/// page" always fits.
const _perPage = 50;

/// Whose face photos wait for approval, who has not enrolled yet, and opening it for several people
/// at once. Mirrors web `app/attendance/face-enrollment`. The server limits the lists to the
/// viewer's scope and decides every action.
class FaceEnrollmentRosterScreen extends ConsumerStatefulWidget {
  const FaceEnrollmentRosterScreen({super.key});

  @override
  ConsumerState<FaceEnrollmentRosterScreen> createState() => _FaceEnrollmentRosterScreenState();
}

class _FaceEnrollmentRosterScreenState extends ConsumerState<FaceEnrollmentRosterScreen> {
  FaceRosterView _view = FaceRosterView.pendingApproval;
  int _page = 1;
  int _total = 0;
  List<FaceRosterEntry>? _items;
  ApiError? _error;
  Set<String> _selected = {};
  List<({String name, String message})> _refused = const [];
  bool _busy = false;

  /// Bumped by every load, so a late answer to an earlier list is dropped.
  int _request = 0;

  AttendanceRepository get _repo => ref.read(attendanceRepositoryProvider);
  String get _zone => ref.read(authControllerProvider).user?.companyTimezone ?? 'Asia/Kolkata';
  int get _pages => (_total / _perPage).ceil().clamp(1, 1 << 30);

  @override
  void initState() {
    super.initState();
    _load();
  }

  /// [quiet] keeps the rows on screen while they are read again.
  Future<void> _load({bool quiet = false}) async {
    final request = ++_request;
    setState(() {
      _error = null;
      _selected = {};
      if (!quiet) _items = null;
    });
    try {
      var result = await _repo.listFaceRoster(_view, page: _page, perPage: _perPage);
      // Deciding everyone on the last page leaves it empty: step back to one that has people.
      if (result.items.isEmpty && _page > 1 && mounted && request == _request) {
        _page = (result.total / _perPage).ceil().clamp(1, _page - 1);
        result = await _repo.listFaceRoster(_view, page: _page, perPage: _perPage);
      }
      if (!mounted || request != _request) return;
      setState(() {
        _items = result.items;
        _total = result.total;
      });
    } catch (e) {
      if (!mounted || request != _request) return;
      setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'));
    }
  }

  void _show(FaceRosterView view, {int page = 1}) {
    _view = view;
    _page = page;
    _refused = const [];
    _load();
  }

  Future<void> _review(FaceRosterEntry entry) async {
    await pushKeepingTheme<void>(context, (_) => _FaceReviewPage(entry: entry));
    if (mounted) await _load(quiet: true);
  }

  Future<void> _openSelected() async {
    if (_busy || _selected.isEmpty) return;
    final names = {for (final e in _items ?? const <FaceRosterEntry>[]) e.employeeId: e.employeeName};
    setState(() {
      _busy = true;
      _refused = const [];
    });
    String message;
    try {
      final result = await _repo.openFaceEnrollmentWindows(_selected.toList());
      if (!mounted) return;
      _refused = [for (final r in result.refused) (name: names[r.employeeId] ?? 'Employee', message: r.message)];
      message = 'Face enrollment opened for ${result.opened} ${result.opened == 1 ? 'person' : 'people'}.'
          '${result.notEmailed > 0 ? ' ${result.notEmailed} of them could not be emailed. Please tell them yourself.' : ''}';
      await _load(quiet: true);
    } catch (e) {
      message = 'Could not open face enrollment. ${e is ApiError ? describeApiError(e) : ''}'.trim();
    }
    if (!mounted) return;
    setState(() => _busy = false);
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  Widget _refusals(BuildContext context) => AppCard(
        margin: const EdgeInsets.only(bottom: 12),
        child: Semantics(
          liveRegion: true,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('Not opened for ${_refused.length}:', style: Theme.of(context).textTheme.titleSmall),
            const SizedBox(height: 4),
            for (final r in _refused) Text('${r.name}: ${r.message}'),
          ]),
        ),
      );

  Widget _bulkBar(List<FaceRosterEntry> items) {
    final selectable = {for (final e in items) if (e.hasLogin) e.employeeId};
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      CheckboxListTile(
        contentPadding: EdgeInsets.zero,
        controlAffinity: ListTileControlAffinity.leading,
        title: const Text('Select everyone on this page'),
        value: selectable.isNotEmpty && _selected.containsAll(selectable),
        onChanged: _busy || selectable.isEmpty ? null : (on) => setState(() => _selected = on == true ? selectable : {}),
      ),
      FilledButton(
        onPressed: _busy || _selected.isEmpty ? null : _openSelected,
        child: Text(_busy ? 'Opening…' : 'Open enrollment${_selected.isEmpty ? '' : ' for ${_selected.length}'}'),
      ),
      const SizedBox(height: 12),
    ]);
  }

  Widget _row(BuildContext context, FaceRosterEntry entry) {
    final theme = Theme.of(context);
    final (:label, :detail) = faceRosterSituation(entry, _zone);
    final tone = switch (_view) { FaceRosterView.pendingApproval => Tone.warning, FaceRosterView.open => Tone.info, FaceRosterView.needsOpening => Tone.neutral };
    return AppCard(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(12),
      onTap: _busy ? null : () => _review(entry),
      child: Row(children: [
        if (_view == FaceRosterView.needsOpening)
          Checkbox(
            semanticLabel: 'Select ${entry.employeeName}',
            value: _selected.contains(entry.employeeId),
            onChanged: _busy || !entry.hasLogin
                ? null
                : (on) => setState(() => _selected = on == true ? {..._selected, entry.employeeId} : ({..._selected}..remove(entry.employeeId))),
          ),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(entry.employeeName, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
            Text(entry.employeeCode, style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
            const SizedBox(height: 6),
            StatusChip(label: label, tone: tone, dot: false),
            const SizedBox(height: 4),
            Text(detail, style: theme.textTheme.bodySmall),
            if (_view == FaceRosterView.pendingApproval)
              Text('Review photos', style: theme.textTheme.labelLarge?.copyWith(color: theme.colorScheme.primary)),
          ]),
        ),
        Icon(AppIcon.chevronRight.data(), color: theme.colorScheme.onSurfaceVariant),
      ]),
    );
  }

  Widget _body(BuildContext context) {
    final error = _error;
    if (error != null) {
      final forbidden = error.status == 403;
      return StateMessage(
        icon: forbidden ? AppIcon.accessDenied.data() : AppIcon.loadError.data(),
        tone: forbidden ? Tone.warning : Tone.danger,
        title: forbidden ? 'No access' : 'Couldn\'t load this',
        message: forbidden ? 'You do not have permission to manage face enrollment.' : describeApiError(error),
        actionLabel: forbidden ? null : 'Try again',
        onAction: _load,
      );
    }
    final items = _items;
    if (items == null) return const ListSkeleton();
    return RefreshIndicator(
      onRefresh: () => _load(quiet: true),
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
        children: [
          if (_refused.isNotEmpty) _refusals(context),
          if (items.isEmpty)
            StateMessage(icon: AppIcon.emptyList.data(), title: _view.emptyTitle, message: _view.emptyMessage)
          else ...[
            if (_view == FaceRosterView.needsOpening) _bulkBar(items),
            for (final entry in items) _row(context, entry),
            if (_pages > 1) ...[
              Text('Page $_page of $_pages · $_total people', textAlign: TextAlign.center),
              Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                TextButton(onPressed: _busy || _page <= 1 ? null : () => _show(_view, page: _page - 1), child: const Text('Previous')),
                TextButton(onPressed: _busy || _page >= _pages ? null : () => _show(_view, page: _page + 1), child: const Text('Next')),
              ]),
            ],
          ],
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Face enrollment')),
        body: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
            child: Wrap(spacing: 8, runSpacing: 4, children: [
              for (final view in FaceRosterView.values)
                ChoiceChip(label: Text(view.label), selected: _view == view, onSelected: _busy ? null : (_) => _show(view)),
            ]),
          ),
          Expanded(child: _body(context)),
        ]),
      );
}

/// One person's photos and the approve, reject, open and revoke actions: the card their employee
/// record shows, without needing the rest of the record.
class _FaceReviewPage extends StatelessWidget {
  const _FaceReviewPage({required this.entry});

  final FaceRosterEntry entry;

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(entry.employeeName)),
        body: ListView(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
          children: [
            Text('Employee ID ${entry.employeeCode}', style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: 8),
            FaceEnrollmentAdminCard(employeeId: entry.employeeId, employeeLabel: entry.employeeName),
          ],
        ),
      );
}
