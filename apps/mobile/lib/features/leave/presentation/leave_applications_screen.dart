import 'package:flutter/material.dart';
import '../../../core/widgets/ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/auth/permissions.dart';
import '../../../core/forms/choice_sources.dart';
import '../../../core/forms/form_spec.dart';
import '../../../core/forms/spec_form_screen.dart';
import '../../../core/format.dart';
import '../../../core/providers.dart';
import '../../../core/theme/employee_tokens.dart';
import '../../../core/widgets/employee/employee_status_chip.dart';
import '../../../core/widgets/employee/layout.dart';
import '../../../core/widgets/employee/leave_balance_strip.dart';
import '../../../core/widgets/employee/status_map.dart';
import '../../../core/widgets/list_filter.dart';
import 'package:go_router/go_router.dart';
import '../../auth/state/auth_controller.dart';
import '../../shell/more_action.dart';
import '../data/leave_repository.dart';
import '../domain/leave_application_form.dart';
import 'leave_application_detail_screen.dart';
import 'leave_apply_screen.dart';
import '../../../core/theme/employee_theme_scope.dart';
import '../../../core/diagnostics/app_diagnostics.dart';

/// Leave applications — mirrors `apps/web/src/app/app/leave-applications/page.tsx`. "Mine" and
/// "Team" are two filters over the same permission-scoped read: the server only returns what the
/// caller may see. Filter by date range, status and (for the team) employee.
class LeaveApplicationsScreen extends ConsumerStatefulWidget {
  const LeaveApplicationsScreen({super.key, this.decisionCenter});

  /// The approver's screen, offered beside Mine and Team when given.
  final Widget? decisionCenter;

  @override
  ConsumerState<LeaveApplicationsScreen> createState() => _LeaveApplicationsScreenState();
}

class _LeaveApplicationsScreenState extends ConsumerState<LeaveApplicationsScreen> {
  late bool _team;
  ListFilter _filter = const ListFilter();
  String get _status => _filter.group('status');
  String get _employee => _filter.employee;
  bool _loading = true;
  bool _loadingMore = false;
  ApiError? _error;
  List<LeaveApplication> _rows = const [];
  int _page = 1;
  bool _hasMore = false;
  bool _moreFailed = false;
  bool _decisions = false;
  int _decisionsKey = 0;
  List<Choice> _employees = const [];
  Map<String, String> _typeNames = const {};

  /// The signed-in employee's balances, shown above "Mine" (audit MOB-UX-011); null until read,
  /// and left null when they cannot be read (the list still works).
  List<LeaveBalance>? _balances;

  String? get _myEmployeeId => ref.read(authControllerProvider).user?.employeeId;

  List<String> get _permissions => ref.read(authControllerProvider).user?.permissions ?? const <String>[];

  @override
  void initState() {
    super.initState();
    // The company account has no employee record, so "Mine" would mean nothing: it starts on Team.
    _team = _permissions.contains(leaveApplicationApprove) || _myEmployeeId == null;
    // An approver starts on what is waiting for them, as on the web.
    _decisions = widget.decisionCenter != null && _permissions.contains(leaveApplicationApprove);
    _loadLookups();
    _loadBalances();
    if (!_decisions) _load();
  }

  Future<void> _loadBalances() async {
    final id = _myEmployeeId;
    if (id == null || !_permissions.contains(leaveBalanceView)) return;
    try {
      final balances = await ref.read(leaveRepositoryProvider).listLeaveBalances(id);
      if (mounted) setState(() => _balances = balances);
    } catch (e, s) { AppDiagnostics.instance.recordHandled(e, s); }
  }

  Future<void> _loadLookups() async {
    try {
      final c = await loadChoices(ref.read(apiClientProvider), [if (_permissions.contains(leaveApplicationApprove) || _permissions.contains(leaveApplicationSubmitOnBehalf)) 'employees', 'leave_types']);
      if (mounted) {
        setState(() {
          _employees = c['employees'] ?? const [];
          _typeNames = {for (final t in c['leave_types'] ?? const <Choice>[]) t.value: t.label};
        });
      }
    } catch (e, s) { AppDiagnostics.instance.recordHandled(e, s); }
  }

  Future<ListEnvelopeLike> _fetch(int page) async {
    final myEmployeeId = ref.read(authControllerProvider).user?.employeeId;
    final env = await ref.read(leaveRepositoryProvider).listLeaveApplicationsPage(
          employeeId: _team ? (_employee.isEmpty ? null : _employee) : myEmployeeId,
          dateFrom: _filter.from,
          dateTo: _filter.to,
          status: _status.isEmpty ? null : _status,
          page: page,
        );
    return (rows: env.data, hasNext: env.pagination?.hasNext ?? false);
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
      _page = 1;
    });
    try {
      final r = await _fetch(1);
      if (mounted) {
        setState(() {
          _rows = r.rows;
          _hasMore = r.hasNext;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _more() async {
    setState(() {
      _loadingMore = true;
      _moreFailed = false;
    });
    try {
      final r = await _fetch(_page + 1);
      if (mounted) {
        setState(() {
          _rows = [..._rows, ...r.rows];
          _page += 1;
          _hasMore = r.hasNext;
        });
      }
    } catch (_) {
      // Said at the end of the list, with a retry (audit MOB-UX-036).
      if (mounted) setState(() => _moreFailed = true);
    } finally {
      if (mounted) setState(() => _loadingMore = false);
    }
  }

  Future<void> _apply() async {
    final saved = await openLeaveApplicationForm(context, ref, onBehalf: _team || _decisions);
    if (saved && mounted) {
      _loadBalances();
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Leave application submitted.')));
      setState(() => _decisionsKey++);
      _load();
    }
  }

  static final _statusGroup = FilterGroup(key: 'status', label: 'Status', options: [for (final st in leaveApplicationStatuses) (st, leaveApplicationStatusLabels[st] ?? st)]);

  Future<void> _openFilter() async {
    final next = await showListFilterSheet(context, initial: _filter, defaults: const ListFilter(), groups: [_statusGroup], employees: _team ? _employees : null);
    if (next == null || next == _filter || !mounted) return;
    setState(() => _filter = next);
    _load();
  }

  String _filterSummary() => [
        describeDates(_filter.from, _filter.to),
        _status.isEmpty ? 'All statuses' : (leaveApplicationStatusLabels[_status] ?? _status),
        if (_team && _employee.isNotEmpty) _employeeName(_employee),
      ].join(' · ');

  /// Back from a request: re-reads only that one and updates it where it is, keeping the loaded
  /// pages and the scroll position (audit MOB-UX-010). Balances may have moved too.
  Future<void> _refreshRow(String id) async {
    _loadBalances();
    try {
      final fresh = await ref.read(leaveRepositoryProvider).getLeaveApplication(id);
      if (mounted) setState(() => _rows = [for (final r in _rows) r.id == id ? fresh : r]);
    } catch (e, s) {
      // Keep the row as it was; pull to refresh reloads everything.
      AppDiagnostics.instance.recordHandled(e, s);
    }
  }

  String _employeeName(String id) {
    for (final c in _employees) {
      if (c.value == id) return c.label;
    }
    return '';
  }

  String _typeName(LeaveApplication a) => _typeNames[a.leaveTypeId] ?? 'Leave';

  /// "22–24 Dec · 3 days".
  String _when(LeaveApplication a) => '${formatDateRange(a.startDate, a.endDate)}${a.totalDays != null ? ' · ${formatDayCount(a.totalDays!)}' : ''}';

  Future<void> _refresh() async {
    _loadBalances();
    await _load();
  }

  Future<void> _open(LeaveApplication a) async {
    await pushKeepingTheme<void>(context, (_) => LeaveApplicationDetailScreen(applicationId: a.id, initial: a));
    _refreshRow(a.id);
  }

  /// Mine: the leave type, with the dates under it. Team: who, with the type and dates under it,
  /// so neither is cut off on a phone.
  Widget _row(LeaveApplication a) {
    final who = _team ? _employeeName(a.employeeId) : '';
    return _LeaveRow(
      date: a.startDate,
      title: who.isEmpty ? _typeName(a) : who,
      caption: who.isEmpty ? _when(a) : '${_typeName(a)} · ${_when(a)}',
      status: statusForRequest(a.status, labels: leaveApplicationStatusLabels),
      onTap: () => _open(a),
    );
  }

  @override
  Widget build(BuildContext context) {
    final permissions = ref.watch(authControllerProvider).user?.permissions ?? const <String>[];
    final canApprove = permissions.contains(leaveApplicationApprove);
    final notMine = _team || _decisions;
    final canCreate = notMine ? permissions.contains(leaveApplicationSubmitOnBehalf) : permissions.contains(leaveApplicationSubmit);
    final scopes = [
      if (_myEmployeeId != null) const ButtonSegment(value: 'mine', label: Text('Mine')),
      if (widget.decisionCenter != null && canApprove) const ButtonSegment(value: 'decisions', label: Text('Decisions')),
      if (canApprove || permissions.contains(leaveApplicationSubmitOnBehalf)) const ButtonSegment(value: 'team', label: Text('Team')),
    ];
    return Scaffold(
      appBar: AppBar(
        title: const Text('Leave'),
        automaticallyImplyLeading: false,
        actions: [
          if (canCreate) _ApplyAction(onBehalf: notMine, onPressed: _apply),
          // The employee bar is navy: the More pill takes its light form there, or it is blue on navy.
          MoreAction(onDark: _barIsDark(context)),
        ],
      ),
      body: Column(children: [
        if (scopes.length > 1)
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
            child: SizedBox(
              width: double.infinity,
              child: SegmentedButton<String>(
                showSelectedIcon: false,
                segments: scopes,
                selected: {_decisions ? 'decisions' : (_team ? 'team' : 'mine')},
                onSelectionChanged: (s) {
                  setState(() {
                    _decisions = s.first == 'decisions';
                    _team = s.first == 'team';
                  });
                  if (!_decisions) _load();
                },
              ),
            ),
          ),
        Expanded(
          child: _decisions
              ? KeyedSubtree(key: ValueKey(_decisionsKey), child: widget.decisionCenter!)
              : RefreshIndicator(
                  onRefresh: _refresh,
                  child: ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.only(bottom: 32),
                    children: [
                      // Balances first, on Mine only (audit MOB-UX-011): one white sheet, the same
                      // width as the list below it.
                      if (!_team && (_balances?.isNotEmpty ?? false)) ...[
                        EmployeeSectionHeader('Balances', actionLabel: 'All balances', onAction: () => context.push('/app/leave-balances')),
                        _Sheet(
                          padding: const EdgeInsets.symmetric(vertical: 16),
                          child: LeaveBalanceStrip(
                            flat: true,
                            items: [for (final b in _balances!) LeaveBalanceItem(name: b.leaveTypeName, balance: formatLeaveDays(b.balance), reserved: b.reservedBalance == 0 ? null : formatLeaveDays(b.reservedBalance))],
                          ),
                        ),
                      ],
                      _ListHeader(
                        title: _team ? 'Team applications' : 'Applications',
                        summary: _filterSummary(),
                        activeCount: _filter.countAgainst(const ListFilter()),
                        onFilter: _openFilter,
                      ),
                      if (_loading)
                        const _RowsSkeleton()
                      else if (_error != null)
                        EmployeeEmptyState(icon: Icons.cloud_off_rounded, title: 'Couldn\'t load leave', message: describeApiError(_error!), actionLabel: 'Try again', onAction: _load)
                      else if (_rows.isEmpty)
                        EmployeeEmptyState(
                          icon: Icons.event_available_outlined,
                          title: 'No leave applications',
                          // Says what would appear here and how to make it appear (MOB-UX-044).
                          message: _filter.countAgainst(const ListFilter()) > 0
                              ? 'Nothing matches these filters. Change them with Filter.'
                              : _team
                                  ? 'Your team\'s leave applications will appear here.'
                                  : 'Your leave applications will appear here.',
                          actionLabel: canCreate && _filter.countAgainst(const ListFilter()) == 0 ? (notMine ? 'Apply on behalf' : 'Apply for leave') : null,
                          onAction: _apply,
                        )
                      else ...[
                        EmployeeListGroup(children: [for (final a in _rows) _row(a)]),
                        if (_hasMore)
                          Padding(
                            padding: const EdgeInsets.only(top: 8),
                            child: Center(
                              child: _moreFailed
                                  ? TextButton.icon(onPressed: _more, icon: const Icon(Icons.refresh_rounded), label: const Text('Couldn\'t load more · Try again'))
                                  : TextButton(onPressed: _loadingMore ? null : _more, child: Text(_loadingMore ? 'Loading…' : 'Load more')),
                            ),
                          ),
                      ],
                    ],
                  ),
                ),
        ),
      ]),
    );
  }
}

/// Opens the apply-for-leave form ([onBehalf] adds the employee picker). Resolves to true once a
/// request was submitted. Shared by the Leave tab and Home's "Apply Leave" shortcut, which opens
/// the form directly rather than the list (MOB-UX-007).
///
/// Self-service opens the dedicated [LeaveApplyScreen] (balances on the type chips, one date-range
/// picker, a day summary). Applying on behalf keeps the generic form with its employee picker.
Future<bool> openLeaveApplicationForm(BuildContext context, WidgetRef ref, {bool onBehalf = false}) async {
  if (!onBehalf) return (await pushKeepingTheme<bool>(context, (_) => const LeaveApplyScreen())) == true;
  final client = ref.read(apiClientProvider);
  return openSpecForm(
    context,
    title: onBehalf ? 'Apply on behalf' : 'Apply for leave',
    spec: leaveApplicationSpec(onBehalf: onBehalf),
    submitLabel: 'Submit request',
    loadChoices: () => loadChoices(client, [if (onBehalf) 'employees', 'leave_types']),
    onSubmit: (payload, _) async => ref.read(leaveRepositoryProvider).submitLeaveApplication(payload),
  );
}

bool _barIsDark(BuildContext context) =>
    ThemeData.estimateBrightnessForColor(AppBarTheme.of(context).backgroundColor ?? Theme.of(context).colorScheme.surface) == Brightness.dark;

typedef ListEnvelopeLike = ({List<LeaveApplication> rows, bool hasNext});

class _StatusChip extends StatelessWidget {
  const _StatusChip({required this.status});
  final String status;

  @override
  Widget build(BuildContext context) =>
      StatusChip.request(status);
}

/// Shared with the detail screen.
class LeaveStatusChip extends StatelessWidget {
  const LeaveStatusChip({super.key, required this.status});
  final String status;

  @override
  Widget build(BuildContext context) => _StatusChip(status: status);
}

/// "Apply" in the app bar (S16: no floating button). A solid pill so it reads as the screen's one
/// action next to the quieter More pill, on the navy employee bar and on the light admin bar.
class _ApplyAction extends StatelessWidget {
  const _ApplyAction({required this.onBehalf, required this.onPressed});
  final bool onBehalf;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final bar = AppBarTheme.of(context).backgroundColor ?? theme.colorScheme.surface;
    final onDark = _barIsDark(context);
    final label = onBehalf ? 'Apply on behalf' : 'Apply for leave';
    return Tooltip(
      message: label,
      child: Semantics(
        button: true,
        label: label,
        excludeSemantics: true,
        child: MediaQuery.withClampedTextScaling(
          maxScaleFactor: 1.3,
          child: FilledButton.icon(
            onPressed: onPressed,
            icon: const Icon(Icons.add_rounded, size: 20),
            // One short word so "Leave" keeps its room; the tooltip and screen reader say it in full,
            // and the form it opens is titled "Apply on behalf" when it is.
            label: const Text('Apply'),
            style: FilledButton.styleFrom(
              backgroundColor: onDark ? Colors.white : theme.colorScheme.primary,
              foregroundColor: onDark ? bar : theme.colorScheme.onPrimary,
              minimumSize: const Size(0, 36),
              padding: const EdgeInsets.fromLTRB(10, 0, 14, 0),
              shape: const StadiumBorder(),
              textStyle: theme.textTheme.labelLarge?.copyWith(fontWeight: FontWeight.w700),
            ),
          ),
        ),
      ),
    );
  }
}

/// A white surface on the canvas, aligned with [EmployeeListGroup].
class _Sheet extends StatelessWidget {
  const _Sheet({required this.child, this.padding = EdgeInsets.zero});
  final Widget child;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    return Container(
      margin: const EdgeInsets.symmetric(horizontal: 16),
      padding: padding,
      decoration: BoxDecoration(
        color: t.sheet,
        borderRadius: BorderRadius.circular(EmployeeTokens.radiusSurface),
        border: Border.all(color: t.line),
      ),
      child: child,
    );
  }
}

/// The list's heading: what it shows in words ("Any date · All statuses") and the Filter button,
/// tinted while any filter is on.
class _ListHeader extends StatelessWidget {
  const _ListHeader({required this.title, required this.summary, required this.activeCount, required this.onFilter});
  final String title;
  final String summary;
  final int activeCount;
  final VoidCallback onFilter;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    final label = activeCount == 0 ? 'Filter' : 'Filter ($activeCount)';
    final button = Semantics(
      label: activeCount == 0 ? 'Filter' : 'Filter, $activeCount ${activeCount == 1 ? 'filter' : 'filters'} on',
      button: true,
      excludeSemantics: true,
      child: activeCount == 0
          ? TextButton.icon(onPressed: onFilter, icon: const Icon(Icons.tune_rounded, size: 18), label: Text(label))
          : FilledButton.tonalIcon(onPressed: onFilter, icon: const Icon(Icons.tune_rounded, size: 18), label: Text(label)),
    );
    final text = Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Semantics(header: true, child: Text(title.toUpperCase(), style: theme.textTheme.labelMedium?.copyWith(color: t.inkSecondary))),
      const SizedBox(height: 2),
      Text(summary, maxLines: 2, overflow: TextOverflow.ellipsis, style: theme.textTheme.bodySmall?.copyWith(color: t.inkSecondary)),
    ]);
    // At large text the button goes under the words instead of squeezing them.
    final large = MediaQuery.textScalerOf(context).scale(16) / 16 >= 1.4;
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 20, 8, 8),
      child: large
          ? Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Padding(padding: const EdgeInsets.only(right: 8), child: text), button])
          : Row(children: [Expanded(child: text), const SizedBox(width: 8), button]),
    );
  }
}

const _months = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];

/// The first day of the leave as a small calendar leaf ("22 / DEC"), so the list can be scanned by
/// date. The full range is in the caption beside it.
class _DateTile extends StatelessWidget {
  const _DateTile({required this.iso});
  final String iso;

  @override
  Widget build(BuildContext context) {
    final d = DateTime.tryParse(iso);
    if (d == null) return const SizedBox.shrink();
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    return ExcludeSemantics(
      child: Container(
        width: 44,
        padding: const EdgeInsets.symmetric(vertical: 6),
        decoration: BoxDecoration(color: t.inset, borderRadius: BorderRadius.circular(EmployeeTokens.radiusControl), border: Border.all(color: t.line)),
        child: MediaQuery.withClampedTextScaling(
          maxScaleFactor: 1.3,
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Text('${d.day}', style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700, height: 1.1, color: t.ink)),
            Text(_months[d.month - 1], style: theme.textTheme.labelSmall?.copyWith(color: t.inkSecondary, fontWeight: FontWeight.w600, letterSpacing: 0.4)),
          ]),
        ),
      ),
    );
  }
}

/// Grey rows standing in for the list while it loads.
class _RowsSkeleton extends StatelessWidget {
  const _RowsSkeleton();

  @override
  Widget build(BuildContext context) => EmployeeListGroup(children: [
        for (var i = 0; i < 4; i++)
          const Padding(
            padding: EdgeInsets.symmetric(horizontal: 16, vertical: 14),
            child: Row(children: [
              SkeletonBlock(width: 44, height: 44, radius: 8),
              SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  SkeletonBlock(width: 140, height: 14),
                  SizedBox(height: 8),
                  SkeletonBlock(width: 100, height: 12),
                ]),
              ),
              SkeletonBlock(width: 72, height: 22, radius: 999),
            ]),
          ),
      ]);
}

/// One application: date leaf, title with the status beside it, and the dates under both, so the
/// caption gets the full width and never wraps after "3". At large text the status moves under the
/// caption.
class _LeaveRow extends StatelessWidget {
  const _LeaveRow({required this.date, required this.title, required this.caption, required this.status, required this.onTap});
  final String date;
  final String title;
  final String caption;
  final EmployeeStatus status;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    final large = MediaQuery.textScalerOf(context).scale(16) / 16 >= 1.4;
    final chip = EmployeeStatusChip(status: status);
    final titleText = Text(title, maxLines: large ? 3 : 1, overflow: TextOverflow.ellipsis, style: theme.textTheme.bodyLarge?.copyWith(fontWeight: FontWeight.w600));
    return InkWell(
      onTap: onTap,
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 72),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 8, 12),
          child: Row(children: [
            _DateTile(iso: date),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
                if (large)
                  titleText
                else
                  Row(children: [
                    Expanded(child: titleText),
                    const SizedBox(width: 8),
                    ConstrainedBox(constraints: const BoxConstraints(maxWidth: 140), child: chip),
                  ]),
                const SizedBox(height: 2),
                Text(caption, style: theme.textTheme.bodySmall?.copyWith(color: t.inkSecondary)),
                if (large) ...[const SizedBox(height: 8), chip],
              ]),
            ),
            const SizedBox(width: 4),
            ExcludeSemantics(child: Icon(Icons.chevron_right_rounded, color: t.inkTertiary)),
          ]),
        ),
      ),
    );
  }
}
