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
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Material(
        color: Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8), side: const BorderSide(color: Sp.border)),
        child: InkWell(
          borderRadius: BorderRadius.circular(8),
          onTap: () => _open(a),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Row(children: [
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Wrap(spacing: 8, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
                    Text(who.isEmpty ? _typeName(a) : who, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Sp.ink)),
                    SpChip(label: chip),
                  ]),
                  const SizedBox(height: 6),
                  Text('${who.isEmpty ? '' : '${_typeName(a)} • '}$dates$days', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: Color(0xFF475569))),
                  if ((a.reason ?? '').isNotEmpty) ...[
                    const SizedBox(height: 6),
                    Text(a.reason!, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 14, color: Sp.slate500)),
                  ],
                ]),
              ),
              const Icon(Icons.chevron_right_rounded, size: 20, color: Sp.slate400),
            ]),
          ),
        ),
      ),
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
    return Scaffold(
      appBar: AppBar(
        title: const Text('Leave'),
        automaticallyImplyLeading: false,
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
                    padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
                    children: [
                      Container(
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
                                    decoration: BoxDecoration(color: _tab == key ? Sp.primary : Colors.transparent, borderRadius: BorderRadius.circular(8)),
                                    child: Text(label, style: TextStyle(fontSize: 14, fontWeight: _tab == key ? FontWeight.w600 : FontWeight.w500, color: _tab == key ? Colors.white : const Color(0xFF475569))),
                                  ),
                                ),
                              ),
                            ),
                        ]),
                      ),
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

