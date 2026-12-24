import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import '../../../core/widgets/ui.dart';
import '../../../core/requests/decision_center_view.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/auth/permissions.dart';
import '../../../core/auth/surface.dart';
import '../../../core/forms/choice_sources.dart';
import '../../../core/forms/form_spec.dart';
import '../../../core/forms/spec_form_screen.dart';
import '../../../core/format.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/employee/layout.dart';
import '../../../core/widgets/employee/status_map.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/time.dart';
import '../../../core/widgets/list_filter.dart';
import '../../auth/state/auth_controller.dart';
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
  String _tab = 'upcoming';
  int _decisionsKey = 0;
  List<Choice> _employees = const [];
  Map<String, String> _typeNames = const {};
  List<LeaveBalance> _balances = const [];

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

  /// The signed-in employee's balances, shown as a strip above the list. Quiet on failure: the
  /// list works without it and the Balances screen says why.
  Future<void> _loadBalances() async {
    final id = _myEmployeeId;
    if (id == null || !_permissions.contains(leaveBalanceView)) return;
    try {
      final b = await ref.read(leaveRepositoryProvider).listLeaveBalances(id);
      if (mounted) setState(() => _balances = b);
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

  /// Back from a request: re-reads only that one and updates it where it is, keeping the loaded
  /// pages and the scroll position (audit MOB-UX-010). Balances may have moved too.
  Future<void> _refreshRow(String id) async {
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
    final label = statusForRequest(a.status, labels: leaveApplicationStatusLabels).label;
    final chip = switch (a.status) {
      'APPROVED' => 'Approved',
      'REJECTED' => 'Rejected',
      'SUBMITTED' => 'Pending',
      _ => label,
    };
    final dates = a.startDate == a.endDate ? _stitchDate(a.startDate, year: true) : '${_stitchDate(a.startDate)} – ${_stitchDate(a.endDate, year: true)}';
    final days = a.totalDays == null ? '' : ' • ${formatDayCount(a.totalDays!)}';
    final accent = switch (a.status) {
      'APPROVED' => const Color(0xFF16A34A),
      'REJECTED' => const Color(0xFFDC2626),
      'SUBMITTED' => const Color(0xFFD97706),
      _ => Sp.slate500,
    };
    final start = DateTime.tryParse(a.startDate);
    if (!usesEmployeeSurface(ref.read(authControllerProvider).user)) return _adminRow(a, who: who, dates: dates);
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Material(
        color: Colors.white,
        clipBehavior: Clip.antiAlias,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12), side: const BorderSide(color: Sp.border)),
        child: InkWell(
          onTap: () => _open(a),
          child: IntrinsicHeight(
            child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Container(width: 4, color: accent),
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 14, 0, 14),
                child: Container(
                  width: 52,
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  decoration: BoxDecoration(color: accent.withValues(alpha: 0.10), borderRadius: BorderRadius.circular(10)),
                  child: start == null
                      ? Icon(Icons.event_rounded, color: accent)
                      : Column(mainAxisSize: MainAxisSize.min, children: [
                          Text(_mon[start.month - 1].toUpperCase(), style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, letterSpacing: 0.6, color: accent)),
                          Text('${start.day}', style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w700, height: 1.15, color: Sp.ink)),
                        ]),
                ),
              ),
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(12, 14, 8, 14),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Expanded(child: Text(who.isEmpty ? _typeName(a) : who, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Sp.ink))),
                      const SizedBox(width: 8),
                      SpChip(label: chip),
                    ]),
                    const SizedBox(height: 4),
                    Text('${who.isEmpty ? '' : '${_typeName(a)} • '}$dates$days', maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w500, color: Color(0xFF475569))),
                    const SizedBox(height: 4),
                    // Always present so every card has the same three lines and the same height.
                    Text((a.reason ?? '').isNotEmpty ? a.reason! : 'No reason given', maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 13, fontStyle: (a.reason ?? '').isNotEmpty ? FontStyle.normal : FontStyle.italic, color: Sp.slate500)),
                  ]),
                ),
              ),
              const Padding(padding: EdgeInsets.only(right: 10), child: Center(child: Icon(Icons.chevron_right_rounded, size: 20, color: Sp.slate400))),
            ]),
          ),
        ),
      ),
    );
  }

  /// Upcoming / Pending / Past as a segmented pill, for the employee surface.
  Widget _tabPills() => Container(
        padding: const EdgeInsets.all(4),
        decoration: BoxDecoration(color: const Color(0xB3E2E8F0), borderRadius: BorderRadius.circular(8)),
        child: Row(children: [
          for (final (key, label) in const [('upcoming', 'Upcoming'), ('pending', 'Pending'), ('past', 'Past')])
            Expanded(
              child: Semantics(
                button: true,
                selected: _tab == key,
                child: InkWell(
                  borderRadius: BorderRadius.circular(8),
                  onTap: () => setState(() => _tab = key),
                  child: Container(
                    height: 40,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(color: _tab == key ? const Color(0xFF2563EB) : Colors.transparent, borderRadius: BorderRadius.circular(8)),
                    child: Text(label, style: TextStyle(fontSize: 14, fontWeight: _tab == key ? FontWeight.w600 : FontWeight.w500, color: _tab == key ? Colors.white : const Color(0xFF475569))),
                  ),
                ),
              ),
            ),
        ]),
      );

  /// The administrator's card: the same Stitch layout as the decision centre.
  Widget _adminRow(LeaveApplication a, {required String who, required String dates}) {
    final start = DateTime.tryParse(a.startDate);
    const months = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: () => _open(a),
        child: DecisionCardShell(
          header: DecisionCardHeader(name: who.isEmpty ? _typeName(a) : who, lines: const [], status: _StatusChip(status: a.status)),
          children: [
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(color: const Color(0xFFF7F8FA), borderRadius: BorderRadius.circular(12), border: Border.all(color: const Color(0xFFE4E7EB))),
              child: Row(children: [
                DecisionDateTile(month: start == null ? '' : months[start.month - 1], day: start == null ? '–' : '${start.day}'),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Expanded(child: Text(_typeName(a), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Color(0xFF0F172A)))),
                      if (a.totalDays != null) ...[
                        const SizedBox(width: 8),
                        Flexible(
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                            decoration: BoxDecoration(color: const Color(0xFFEFF6FF), borderRadius: BorderRadius.circular(6)),
                            child: FittedBox(fit: BoxFit.scaleDown, child: Text(formatDayCount(a.totalDays!), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF2563EB)))),
                          ),
                        ),
                      ],
                    ]),
                    const SizedBox(height: 2),
                    Text(dates, style: const TextStyle(fontSize: 13, color: Color(0xFF52606D))),
                  ]),
                ),
              ]),
            ),
            // Always present, so a request without a reason is not a shorter card than the rest.
            const SizedBox(height: 14),
            DecisionQuote(text: (a.reason ?? '').isNotEmpty ? a.reason! : 'No reason given'),
          ],
        ),
      ),
    );
  }

  /// Days left per leave type, scrolling sideways; tapping opens the full balances and ledger.
  Widget _balanceStrip() {
    final shown = [for (final b in _balances) if (b.balance != 0 || b.reservedBalance != 0) b];
    if (_team || shown.isEmpty) return const SizedBox.shrink();
        return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          const Expanded(child: Text('YOUR BALANCE', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 0.8, color: Sp.slate500))),
          TextButton(onPressed: () => context.push('/app/leave-balances'), style: TextButton.styleFrom(minimumSize: const Size(48, 32), padding: const EdgeInsets.symmetric(horizontal: 8)), child: const Text('View all')),
        ]),
        SizedBox(
          height: 92,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            itemCount: shown.length,
            separatorBuilder: (_, __) => const SizedBox(width: 10),
            itemBuilder: (_, i) {
              final b = shown[i];
              return Material(
                color: Colors.white,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12), side: const BorderSide(color: Color(0xFFE4E7EB))),
                child: InkWell(
                  borderRadius: BorderRadius.circular(12),
                  onTap: () => context.push('/app/leave-balances'),
                  child: Container(
                    width: 132,
                    padding: const EdgeInsets.all(12),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                      Text(b.leaveTypeName, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: const Color(0xFF64748B))),
                      Row(crossAxisAlignment: CrossAxisAlignment.baseline, textBaseline: TextBaseline.alphabetic, children: [
                        Text(formatLeaveDays(b.balance), style: TextStyle(fontSize: 26, fontWeight: FontWeight.w700, color: const Color(0xFF2563EB))),
                        const SizedBox(width: 4),
                        Text('days left', style: TextStyle(fontSize: 11, color: const Color(0xFF64748B))),
                      ]),
                    ]),
                  ),
                ),
              );
            },
          ),
        ),
      ]),
    );
  }

  static const _mon = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  static String _stitchDate(String iso, {bool year = false}) {
    final d = DateTime.tryParse(iso);
    if (d == null) return iso;
    return '${_mon[d.month - 1]} ${d.day.toString().padLeft(2, '0')}${year ? ', ${d.year}' : ''}';
  }

  /// The Upcoming / Pending / Past tabs: Upcoming is what has not finished and was not turned
  /// down; Pending is what still waits for a decision; Past is what has ended or was rejected.
  List<LeaveApplication> _inTab(String today) => [
        for (final a in _rows)
          if (switch (_tab) {
            'pending' => a.status == 'SUBMITTED',
            'past' => a.endDate.compareTo(today) < 0 || a.status == 'REJECTED' || a.status == 'CANCELLED',
            _ => a.endDate.compareTo(today) >= 0 && a.status != 'REJECTED' && a.status != 'CANCELLED',
          })
            a,
      ];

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
    final today = businessToday(ref.watch(authControllerProvider).user?.companyTimezone ?? 'Asia/Kolkata');
    final shown = _inTab(today);
    final adminChrome = !usesEmployeeSurface(ref.watch(authControllerProvider).user);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Leave'),
        automaticallyImplyLeading: false,
        // Administrators get the dashboard's blue header; the employee surface keeps its own bar.
        backgroundColor: adminChrome ? const Color(0xFF2563EB) : null,
        foregroundColor: adminChrome ? Colors.white : null,
        systemOverlayStyle: adminChrome ? SystemUiOverlayStyle.light : null,
        titleTextStyle: adminChrome ? Theme.of(context).appBarTheme.titleTextStyle?.copyWith(color: Colors.white) : null,
        actionsIconTheme: adminChrome ? const IconThemeData(color: Colors.white) : null,
        actions: [
          IconButton(
            tooltip: 'Filter leave applications',
            onPressed: _openFilter,
            icon: Badge(isLabelVisible: _filter.countAgainst(const ListFilter()) > 0, child: const Icon(Icons.filter_list_rounded)),
          ),
          const SizedBox(width: 4),
        ],
      ),
      floatingActionButton: canCreate
          ? FloatingActionButton.extended(
              onPressed: _apply,
              tooltip: notMine ? 'Apply on behalf' : 'Apply for leave',
              icon: const Icon(Icons.add_rounded),
              label: Text(notMine ? 'Apply on behalf' : 'Apply leave'),
            )
          : null,
      body: Column(children: [
        if (scopes.length > 1)
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
            child: SizedBox(
              width: double.infinity,
              child: SegmentedButton<String>(
                showSelectedIcon: false,
                style: SegmentedButton.styleFrom(backgroundColor: Colors.white, selectedBackgroundColor: const Color(0xFFEFF6FF), selectedForegroundColor: const Color(0xFF2563EB), foregroundColor: const Color(0xFF475569)),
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
        if (!_decisions && adminChrome)
          DecisionTabBar(tabs: const [('upcoming', 'Upcoming'), ('pending', 'Pending'), ('past', 'Past')], selected: _tab, onSelected: (k) => setState(() => _tab = k)),
        Expanded(
          child: _decisions
              ? KeyedSubtree(key: ValueKey(_decisionsKey), child: widget.decisionCenter!)
              : RefreshIndicator(
                  onRefresh: _refresh,
                  child: ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
                    children: [
                      _balanceStrip(),
                      if (!adminChrome) _tabPills(),
                      const SizedBox(height: 16),
                      if (_loading)
                        const _RowsSkeleton()
                      else if (_error != null)
                        EmployeeEmptyState(icon: Icons.cloud_off_rounded, title: 'Couldn\'t load leave', message: describeApiError(_error!), actionLabel: 'Try again', onAction: _load)
                      else if (shown.isEmpty)
                        EmployeeEmptyState(
                          icon: Icons.event_available_outlined,
                          title: _rows.isEmpty ? 'No leave applications' : 'Nothing under ${_tab[0].toUpperCase()}${_tab.substring(1)}',
                          message: _filter.countAgainst(const ListFilter()) > 0
                              ? 'Nothing matches these filters. Change them with the filter button.'
                              : _team
                                  ? 'Your team\'s leave applications will appear here.'
                                  : 'Your leave applications will appear here.',
                          actionLabel: canCreate && _rows.isEmpty && _filter.countAgainst(const ListFilter()) == 0 ? (notMine ? 'Apply on behalf' : 'Apply for leave') : null,
                          onAction: _apply,
                        )
                      else ...[
                        for (final a in shown) _row(a),
                        if (_hasMore)
                          Center(
                            child: _moreFailed
                                ? TextButton.icon(onPressed: _more, icon: const Icon(Icons.refresh_rounded), label: const Text('Couldn\'t load more · Try again'))
                                : TextButton(onPressed: _loadingMore ? null : _more, child: Text(_loadingMore ? 'Loading…' : 'Load more')),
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

