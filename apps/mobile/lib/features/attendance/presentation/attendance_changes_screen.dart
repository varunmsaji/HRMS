import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/api_error.dart';
import '../../../core/auth/permissions.dart';
import '../../../core/format.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_set.dart';
import '../../../core/icons/app_icon_widget.dart';
import '../../../core/providers.dart';
import '../../../core/time.dart';
import '../../../core/widgets/ui.dart';
import '../../auth/state/auth_controller.dart';
import '../../employees/presentation/employee_picker_sheet.dart';
import '../domain/punch_change.dart';
import '../domain/roster_views.dart' show addDaysIso;

enum _Range { week, month, lastMonth, custom }

const _rangeLabels = {_Range.week: 'Last 7 days', _Range.month: 'This month', _Range.lastMonth: 'Last month', _Range.custom: 'Custom'};

const _perPage = 25;

/// Who changed which punch, when and why. Mirrors web `app/attendance/changes`. Read only; the
/// server limits it to the viewer's attendance scope. The dates are those of the punches changed.
class AttendanceChangesScreen extends ConsumerStatefulWidget {
  const AttendanceChangesScreen({super.key, this.now});

  /// The current instant (tests pin it).
  final DateTime? now;

  @override
  ConsumerState<AttendanceChangesScreen> createState() => _AttendanceChangesScreenState();
}

class _AttendanceChangesScreenState extends ConsumerState<AttendanceChangesScreen> {
  _Range _range = _Range.month;
  late String _from;
  late String _to;
  String? _employeeId;
  String? _employeeName;

  List<PunchChange>? _items;
  int _page = 1;
  int _total = 0;
  bool _hasMore = false;
  bool _loadingMore = false;
  ApiError? _error;

  /// Bumped by every filter change, so a late answer to an earlier filter is dropped.
  int _request = 0;

  String get _zone => ref.read(authControllerProvider).user?.companyTimezone ?? 'Asia/Kolkata';

  @override
  void initState() {
    super.initState();
    _setRange(_Range.month);
    _load();
  }

  void _setRange(_Range range) {
    final today = businessToday(_zone, now: widget.now);
    final monthStart = '${today.substring(0, 7)}-01';
    final lastMonthEnd = addDaysIso(monthStart, -1);
    final (from, to) = switch (range) {
      _Range.week => (addDaysIso(today, -6), today),
      _Range.lastMonth => ('${lastMonthEnd.substring(0, 7)}-01', lastMonthEnd),
      _ => (monthStart, today),
    };
    _range = range;
    _from = from;
    _to = to;
  }

  static String _keyOf(PunchChange c) => '${c.kind}-${c.id}';

  Future<void> _load({bool more = false}) async {
    final request = more ? _request : ++_request;
    final page = more ? _page + 1 : 1;
    setState(() {
      _error = null;
      if (more) {
        _loadingMore = true;
      } else {
        _items = null;
        _loadingMore = false;
      }
    });
    try {
      final env = await ref.read(apiClientProvider).getList<PunchChange>(
            '/attendance/punch-changes',
            query: PageQuery(page: page, perPage: _perPage),
            filters: {'date_from': _from, 'date_to': _to, if (_employeeId != null) 'employee_id': _employeeId},
            parseItem: (d) => PunchChange.fromJson(d as Map<String, dynamic>),
          );
      if (!mounted || request != _request) return;
      setState(() {
        // A change made since the first page moves the rest down by one, so the next page can begin
        // with an entry already on screen.
        final shown = {if (more) for (final c in _items ?? const <PunchChange>[]) _keyOf(c)};
        _items = [if (more) ...?_items, for (final c in env.data) if (!shown.contains(_keyOf(c))) c];
        _page = page;
        _total = env.pagination?.total ?? _items!.length;
        _hasMore = env.pagination?.hasNext ?? false;
        _loadingMore = false;
      });
    } catch (e) {
      if (!mounted || request != _request) return;
      final error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.');
      setState(() {
        _loadingMore = false;
        if (more) {
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(describeApiError(error))));
        } else {
          _error = error;
        }
      });
    }
  }

  Future<void> _choose(_Range range) async {
    if (range == _Range.custom) {
      final today = DateTime.parse(businessToday(_zone, now: widget.now));
      final picked = await showDateRangePicker(context: context, firstDate: DateTime(2020), lastDate: today, initialDateRange: DateTimeRange(start: DateTime.parse(_from), end: DateTime.parse(_to)));
      if (picked == null || !mounted) return;
      String iso(DateTime d) => d.toIso8601String().substring(0, 10);
      _range = range;
      _from = iso(picked.start);
      _to = iso(picked.end);
    } else {
      _setRange(range);
    }
    await _load();
  }

  Future<void> _chooseEmployee() async {
    final employee = await pickEmployee(context);
    if (employee == null || !mounted) return;
    _employeeId = employee.id;
    _employeeName = employee.fullName.isEmpty ? employee.employeeCode : employee.fullName;
    await _load();
  }

  Widget _filters(BuildContext context, {required bool canPickEmployee}) => Padding(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Wrap(spacing: 8, runSpacing: 4, children: [
            for (final range in _Range.values) ChoiceChip(label: Text(_rangeLabels[range]!), selected: _range == range, onSelected: (_) => _choose(range)),
          ]),
          const SizedBox(height: 4),
          Text('Punches from ${formatFullDate(_from)} to ${formatFullDate(_to)}', style: Theme.of(context).textTheme.bodySmall),
          if (canPickEmployee) ...[
            const SizedBox(height: 8),
            InputChip(
              avatar: const AppIconView(AppIcon.person, size: AppIconSize.sm),
              label: Text(_employeeName ?? 'All employees'),
              onPressed: _chooseEmployee,
              onDeleted: _employeeId == null
                  ? null
                  : () {
                      _employeeId = null;
                      _employeeName = null;
                      _load();
                    },
            ),
          ],
        ]),
      );

  Widget _card(BuildContext context, PunchChange change) {
    final theme = Theme.of(context);
    final handoff = describeCorrectionHandoff(change);
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(punchChangeKindLabels[change.kind] ?? change.kind, style: theme.textTheme.labelMedium?.copyWith(color: theme.colorScheme.primary, fontWeight: FontWeight.w700)),
          if (change.employeeName != null) Text(change.employeeName!, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 4),
          Text(describePunchChange(change, _zone), style: theme.textTheme.bodyMedium),
          if (handoff != null) Text(handoff, style: theme.textTheme.bodySmall),
          Text('Reason: ${change.reason == null || change.reason!.isEmpty ? 'none given' : change.reason}', style: theme.textTheme.bodySmall),
          const SizedBox(height: 4),
          Text('Changed ${formatDateTime(change.changedAt, _zone)}', style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
        ]),
      ),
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
        message: forbidden ? 'You do not have permission to view this.' : describeApiError(error),
        actionLabel: forbidden ? null : 'Try again',
        onAction: _load,
      );
    }
    final items = _items;
    if (items == null) return const ListSkeleton();
    if (items.isEmpty) {
      return StateMessage(icon: AppIcon.emptyList.data(), title: 'No manual changes', message: 'Punches added, corrected or dismissed by hand are listed here, with who did it and why.');
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
        children: [
          for (final change in items) _card(context, change),
          if (_hasMore) OutlinedButton(onPressed: _loadingMore ? null : () => _load(more: true), child: Text(_loadingMore ? 'Loading…' : 'Load more'))
          // Every page is loaded, so what is missing was added at the top since: start again there.
          else if (items.length < _total)
            OutlinedButton(onPressed: _load, child: const Text('Show newer changes')),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final permissions = ref.watch(authControllerProvider).user?.permissions ?? const <String>[];
    final canPickEmployee = permissions.contains(attendanceViewAll) || permissions.contains(attendancePunchOnBehalf);
    return Scaffold(
      appBar: AppBar(title: const Text('Attendance changes')),
      body: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        _filters(context, canPickEmployee: canPickEmployee),
        Expanded(child: _body(context)),
      ]),
    );
  }
}
