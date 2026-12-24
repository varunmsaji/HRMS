import 'package:flutter/material.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_set.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/api/api_error.dart';
import '../../../core/auth/permissions.dart';
import '../../../core/nav/nav_entries.dart' show menuAllows;
import '../../../core/providers.dart';
import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/employee_tokens.dart';
import '../../../core/time.dart' show businessToday, relativeTime;
import '../../../core/widgets/dashboard_kit.dart';
import '../../../core/widgets/ui.dart';
import '../../notifications/presentation/notification_bell.dart';
import '../../auth/state/auth_controller.dart';
import '../../attendance/domain/attendance_filters.dart';
import '../../attendance/data/attendance_repository.dart'
    show attendanceRepositoryProvider;
import '../../attendance/domain/attendance_insights.dart' show addDaysIso;
import '../../attendance/domain/attendance_totals.dart';
import '../data/dashboard_repository.dart';
import '../../../core/diagnostics/app_diagnostics.dart';

final dashboardRepositoryProvider = Provider<DashboardRepository>(
  (ref) => DashboardRepository(ref.watch(apiClientProvider)),
);

const _leaveApprove = 'LEAVE.APPLICATION_APPROVE';
const _regularizationApprove = 'ATTENDANCE.REGULARIZATION_APPROVE';
const _overtimeApprove = 'ATTENDANCE.OVERTIME_APPROVE';

/// Onboarding cases waiting on HR's review (web `ONBOARDING_HR_STATUSES`). Cases waiting on the
/// candidate (invited, in progress, changes requested) are not a decision for HR, so unlike web they
/// are not counted (audit MOB-UX-035).
const _onboardingHrStatuses = ['SUBMITTED', 'UNDER_REVIEW'];

/// Pending approvals by queue — web `usePendingApprovals`; a queue the viewer can't approve (or that
/// fails) is null and omitted.
class _Pending {
  const _Pending({
    this.leave,
    this.attendance,
    this.overtime,
    this.onboardingHr,
    this.failed = false,
  });
  final PendingQueue? leave;
  final PendingQueue? attendance;
  final PendingQueue? overtime;
  final int? onboardingHr;

  /// A queue the viewer may approve could not be read: the total is then a lower bound.
  final bool failed;
  int get total =>
      (leave?.total ?? 0) +
      (attendance?.total ?? 0) +
      (overtime?.total ?? 0) +
      (onboardingHr ?? 0);
  bool get any =>
      leave != null ||
      attendance != null ||
      overtime != null ||
      onboardingHr != null ||
      failed;

  /// How many queues hold something waiting (the tile's "Across N queues").
  int get queueCount =>
      [
        leave,
        attendance,
        overtime,
      ].where((q) => q != null && q.total > 0).length +
      ((onboardingHr ?? 0) > 0 ? 1 : 0);

  /// The non-empty queues as (label, count, kind), for the panel's chips. The icon and colours come
  /// from the same per-kind tables as the request rows; [onboardingHr] has no row, so its kind is 'onboarding'.
  List<(String, int, String)> get chips => [
    if ((leave?.total ?? 0) > 0) ('Leave', leave!.total, 'leave'),
    if ((attendance?.total ?? 0) > 0)
      ('Corrections', attendance!.total, 'regularization'),
    if ((overtime?.total ?? 0) > 0) ('Overtime', overtime!.total, 'overtime'),
    if ((onboardingHr ?? 0) > 0) ('Onboarding', onboardingHr!, 'onboarding'),
  ];

  /// Every part of [total], so the tile's figure and its hint add up.
  String get breakdown => [
    if (leave != null) '${leave!.total} Leave',
    if (attendance != null) '${attendance!.total} Corrections',
    if (overtime != null) '${overtime!.total} Overtime',
    if (onboardingHr != null) '$onboardingHr Onboarding',
  ].join(' · ');

  /// The four newest waiting requests across leave, regularization and overtime — web `pendingRows`.
  List<PendingItem> get newest {
    final all = [...?leave?.items, ...?attendance?.items, ...?overtime?.items]
      ..sort((a, b) => b.at.compareTo(a.at));
    return all.take(4).toList();
  }
}

/// Web's pending row titles and the queue each opens.
const _pendingTitle = {
  'leave': 'Leave',
  'regularization': 'Correction',
  'overtime': 'Overtime',
};
const _pendingRoute = {
  'leave': '/app/leave-applications',
  'regularization': '/app/regularizations',
  'overtime': '/app/overtime',
};
const _pendingIcon = {
  'leave': Icons.event_busy_outlined,
  'regularization': Icons.edit_calendar_outlined,
  'overtime': Icons.schedule_outlined,
};

/// Icon colour and its soft disc per kind (Stitch: leave violet, correction red, overtime amber).
const _pendingTint = {
  'leave': (Color(0xFF6D28D9), Color(0xFFF5F3FF)),
  'regularization': (Color(0xFFB91C1C), Color(0xFFFEE2E2)),
  'overtime': (Color(0xFFB45309), Color(0xFFFFFBEB)),
};

/// Icon and tint for a Recent Activities row, by what the event says (Stitch: onboarding green,
/// payroll blue, leave violet, roster sky).
(IconData, Color, Color) _activityLook(String title) {
  final t = title.toLowerCase();
  if (t.contains('onboard') || t.contains('joiner')) {
    return (
      Icons.person_add_alt_1_outlined,
      const Color(0xFF15803D),
      const Color(0xFFF0FDF4),
    );
  }
  if (t.contains('payroll') || t.contains('payslip')) {
    return (
      Icons.payments_outlined,
      const Color(0xFF2563EB),
      const Color(0xFFEFF6FF),
    );
  }
  if (t.contains('leave')) {
    return (
      Icons.event_available_outlined,
      const Color(0xFF6D28D9),
      const Color(0xFFF5F3FF),
    );
  }
  if (t.contains('roster') || t.contains('shift')) {
    return (
      Icons.calendar_month_outlined,
      const Color(0xFF0369A1),
      const Color(0xFFE0F2FE),
    );
  }
  return (Icons.history, const Color(0xFF2563EB), const Color(0xFFEFF6FF));
}

/// "01 Oct 2026 – 31 Oct 2026" — web `periodLabel`.
String _periodLabel(String start, String end) {
  const mo = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];
  String f(String iso) {
    final p = iso.split('-');
    return p.length < 3 ? iso : '${p[2]} ${mo[int.parse(p[1]) - 1]} ${p[0]}';
  }

  return '${f(start)} – ${f(end)}';
}

/// The company dashboard on mobile: the web dashboard's figures in one column. Growth,
/// birthdays and the department table stay web-only (they need the width); every figure shown is
/// the backend's, and a block whose source the viewer can't read is left out, never shown as 0.
class DashboardScreen extends ConsumerStatefulWidget {
  const DashboardScreen({super.key});

  @override
  ConsumerState<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends ConsumerState<DashboardScreen> {
  bool _loading = true;
  CompanyDashboardSummary? _dashboard;
  CompanyProfileSummary? _profile;
  AttendanceOverviewSummary? _overview;
  CompanyInsights? _insights;
  _Pending _pending = const _Pending();
  Map<String, String> _names = const {};

  /// Web's Leave Statistics switch: 'month' or 'year'.
  String _leaveScope = 'month';

  /// Web's branch picker: null = all branches. Narrows the attendance overview and the insights.
  String? _branchId;
  List<({String id, String name})> _branches = const [];

  /// Bumped by every full load, so the weekly panel (which reads for itself) reads again too.
  int _loadCount = 0;
  bool _insightsLoading = false;
  ApiError? _error;

  /// Blocks the viewer may see whose read failed (not refused): each shows "Couldn't load" with a
  /// retry instead of silently disappearing (audit MOB-UX-033).
  Set<String> _failed = const {};

  @override
  void initState() {
    super.initState();
    _load();
  }

  /// Each resource is fetched independently and concurrently. A 404 ("not available for this
  /// company") resolves to null data; only the core dashboard/profile reads can fail the page.
  /// The extra blocks (attendance, insights, approvals) fail silently into omission.
  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final repository = ref.read(dashboardRepositoryProvider);
    final permissions =
        ref.read(authControllerProvider).user?.permissions ?? const <String>[];

    Future<({T? data, ApiError? error})> fetch<T>(
      Future<T> Function() call,
    ) async {
      try {
        return (data: await call(), error: null);
      } on ApiError catch (error) {
        return (data: null, error: error.status == 404 ? null : error);
      } catch (_) {
        return (
          data: null,
          error: ApiError(
            status: 0,
            code: 'UNKNOWN_ERROR',
            message: 'Something went wrong.',
          ),
        );
      }
    }

    Future<T?> quiet<T>(Future<T> Function() call) async {
      try {
        return await call();
      } catch (_) {
        return null;
      }
    }

    // Like [quiet], but a failure other than "not allowed" or "not available" is remembered under
    // [block], so the panel can say it couldn't load rather than vanish.
    final failed = <String>{};
    Future<T?> soft<T>(String block, Future<T> Function() call) async {
      try {
        return await call();
      } on ApiError catch (e) {
        if (e.status != 403 && e.status != 404) failed.add(block);
        return null;
      } catch (_) {
        failed.add(block);
        return null;
      }
    }

    Future<PendingQueue?> queue(
      bool allowed,
      String kind,
      String path,
      Map<String, dynamic> filters, {
      String timeField = 'submitted_at',
    }) async =>
        allowed
            ? soft(
              'pending',
              () => repository.pendingQueue(
                kind,
                path,
                filters,
                timeField: timeField,
              ),
            )
            : null;

    // One onboarding bucket spans several statuses and the list filters on one, so the totals add.
    final onboarding =
        permissions.contains(onboardingReview) &&
        permissions.contains(onboardingView);
    Future<int?> onboardingCount(List<String> statuses) async {
      if (!onboarding) return null;
      final parts = await Future.wait([
        for (final s in statuses)
          soft(
            'pending',
            () => repository.countPending('/onboarding-cases', {'status': s}),
          ),
      ]);
      return parts.every((p) => p == null)
          ? null
          : parts.fold<int>(0, (sum, p) => sum + (p ?? 0));
    }

    final branchId = _branchId;
    // Best-effort, as on web: without it the picker is simply not shown. Started alongside the
    // rest (a record `.wait` takes at most nine futures).
    final branchesFuture = quiet(repository.activeBranches);
    final (
      dashboard,
      profile,
      overview,
      insights,
      leave,
      attendance,
      overtime,
      onboardingHr,
    ) = await (
          fetch(repository.getCompanyDashboard),
          fetch(repository.getCompanyProfile),
          permissions.contains(attendanceView)
              ? soft(
                'attendance',
                () => repository.getAttendanceOverview(branchId: branchId),
              )
              : Future<AttendanceOverviewSummary?>.value(null),
          soft(
            'insights',
            () => repository.getInsights(
              leaveScope: _leaveScope,
              branchId: branchId,
            ),
          ),
          queue(
            permissions.contains(_leaveApprove),
            'leave',
            '/leave-applications',
            {'application_status': 'SUBMITTED'},
          ),
          queue(
            permissions.contains(_regularizationApprove),
            'regularization',
            '/regularizations',
            {'request_status': 'SUBMITTED'},
          ),
          queue(
            permissions.contains(_overtimeApprove),
            'overtime',
            '/overtime',
            {'record_status': 'PENDING'},
            timeField: 'created_at',
          ),
          onboardingCount(_onboardingHrStatuses),
        ).wait;

    final branches = await branchesFuture;
    if (!mounted) return;
    final pending = _Pending(
      leave: leave,
      attendance: attendance,
      overtime: overtime,
      onboardingHr: onboardingHr,
      failed: failed.contains('pending'),
    );
    setState(() {
      _failed = failed;
      _dashboard = dashboard.data;
      _profile = profile.data;
      _overview = overview;
      _insights = insights;
      _branches = branches ?? const [];
      _pending = pending;
      _error = dashboard.error ?? profile.error;
      _loading = false;
      _loadCount++;
    });
    final names = await quiet(
      () => repository.employeeNames(pending.newest.map((i) => i.employeeId)),
    );
    if (mounted && names != null) setState(() => _names = names);
  }

  Future<void> _setLeaveScope(String scope) async {
    if (scope == _leaveScope) return;
    setState(() {
      _leaveScope = scope;
      _insightsLoading = true;
    });
    CompanyInsights? insights;
    try {
      insights = await ref
          .read(dashboardRepositoryProvider)
          .getInsights(leaveScope: scope, branchId: _branchId);
    } catch (e, s) {
      // Keep the figures already shown; the switch shows the period they cover.
      AppDiagnostics.instance.recordHandled(e, s);
    }
    if (!mounted || scope != _leaveScope) return;
    setState(() {
      if (insights != null) _insights = insights;
      _insightsLoading = false;
    });
  }

  /// Re-reads only what the branch narrows (attendance overview and insights), as web does.
  Future<void> _setBranch(String? branchId) async {
    if (branchId == _branchId) return;
    setState(() {
      _branchId = branchId;
      _insightsLoading = true;
    });
    final repository = ref.read(dashboardRepositoryProvider);
    final canAttendance =
        ref
            .read(authControllerProvider)
            .user
            ?.permissions
            .contains(attendanceView) ??
        false;
    Future<T?> quiet<T>(Future<T> Function() call) async {
      try {
        return await call();
      } catch (_) {
        return null;
      }
    }

    final (overview, insights) =
        await (
          canAttendance
              ? quiet(
                () => repository.getAttendanceOverview(branchId: branchId),
              )
              : Future<AttendanceOverviewSummary?>.value(null),
          quiet(
            () => repository.getInsights(
              leaveScope: _leaveScope,
              branchId: branchId,
            ),
          ),
        ).wait;
    if (!mounted || branchId != _branchId) return;
    setState(() {
      // A failed read keeps nothing stale for the new branch: it is omitted, like on first load.
      _overview = overview;
      _insights = insights;
      _insightsLoading = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    final hasPermission =
        ref
            .watch(authControllerProvider)
            .user
            ?.permissions
            .contains(dashboardCompanyView) ??
        false;

    if (!hasPermission) {
      return const _DashboardScaffold(
        child: StateMessage(
          icon: Icons.lock_outline_rounded,
          tone: Tone.warning,
          title: 'No access',
          message: 'You do not have permission to view the company dashboard.',
        ),
      );
    }

    if (_loading) {
      return const _DashboardScaffold(child: ListSkeleton(count: 4));
    }

    if (_error != null) {
      final forbidden = _error!.status == 403;
      return _DashboardScaffold(
        child: StateMessage(
          icon:
              forbidden ? Icons.lock_outline_rounded : Icons.cloud_off_rounded,
          tone: forbidden ? Tone.warning : Tone.danger,
          title: forbidden ? 'No access' : 'Couldn\'t load the dashboard',
          message:
              forbidden
                  ? 'You do not have permission to view the company dashboard.'
                  : describeApiError(_error!),
          actionLabel: forbidden ? null : 'Try again',
          onAction: _load,
        ),
      );
    }

    final dashboard = _dashboard;
    if (dashboard == null) {
      return _DashboardScaffold(
        onRefresh: _load,
        child: const StateMessage(
          icon: Icons.space_dashboard_outlined,
          title: 'Dashboard not ready yet',
          message:
              'Company stats appear here once your plan is set up. Pull down to refresh.',
        ),
      );
    }

    final session = ref.watch(authControllerProvider).session;
    String? sessionCompanyName;
    if (session != null) {
      for (final company in session.companies) {
        if (company.id == session.companyId) {
          sessionCompanyName = company.name;
          break;
        }
      }
    }
    final companyName = _profile?.name ?? sessionCompanyName ?? 'Your company';
    final t = EmployeeTokens.of(context);
    final overview = _overview;
    final insights = _insights;
    final permissions =
        ref.watch(authControllerProvider).user?.permissions ?? const <String>[];
    const leaveColours = <Color>[
      Color(0xFF1668E3),
      Color(0xFF16A34A),
      Color(0xFFF59E0B),
      Color(0xFF8B5CF6),
      Color(0xFF0EA5E9),
      Color(0xFF64748B),
    ];

    return Scaffold(
      backgroundColor: t.canvas,
      body: RefreshIndicator(
        onRefresh: _load,
        edgeOffset: MediaQuery.paddingOf(context).top,
        child: ListView(
          padding: EdgeInsets.zero,
          physics: const AlwaysScrollableScrollPhysics(),
          children: [
            DashHeader(
              title: companyName,
              color: const Color(0xFF2563EB),
              borderColor: const Color(0xFF1D4ED8),
              leading: CompanyBadge(
                name: companyName,
                logoUrl: _profile?.logoUrl,
                size: 36,
              ),
              trailing: NotificationBell(
                color: Colors.white,
                onPressed: () => context.push('/app/notifications'),
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Dashboard',
                    style: TextStyle(
                      fontSize: 20,
                      height: 1.3,
                      letterSpacing: -0.3,
                      fontWeight: FontWeight.w700,
                      color: Color(0xFF0F172A),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Flexible(
                    child: Text(
                      'Today, ${overview?.total ?? dashboard.employeeCount ?? '—'} total staff',
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        fontSize: 13,
                        color: Color(0xFF52606D),
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),
            if (_branches.length > 1)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                child: Container(
                  constraints: const BoxConstraints(minHeight: 48),
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: const Color(0xFFCBD2D9)),
                  ),
                  child: DropdownButtonHideUnderline(
                    child: DropdownButton<String?>(
                      key: const Key('dashboard-branch'),
                      isExpanded: true,
                      value: _branchId,
                      onChanged: _setBranch,
                      icon: const Icon(
                        Icons.expand_more_rounded,
                        size: 20,
                        color: Color(0xFF64748B),
                      ),
                      style: const TextStyle(
                        fontSize: 14,
                        color: Color(0xFF0F172A),
                      ),
                      items: [
                        const DropdownMenuItem<String?>(
                          value: null,
                          child: Text('All branches'),
                        ),
                        for (final b in _branches)
                          DropdownMenuItem<String?>(
                            value: b.id,
                            child: Text(
                              b.name,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                      ],
                    ),
                  ),
                ),
              ),
            if (!dashboard.setupProgress.isComplete)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                child: _SetupProgressCard(
                  progress: dashboard.setupProgress,
                  companyName: companyName,
                ),
              ),
            const SizedBox(height: 12),
            StatGrid(
              tiles: [
                if (overview != null)
                  StatTile(
                    icon: Icons.check_circle_outline,
                    label: 'Present today',
                    value: '${overview.present}',
                    hint: _hint(
                      trendOf(
                        overview.present,
                        insights?.yesterdayPresent,
                        'vs yesterday',
                      ),
                      overview.halfDay > 0
                          ? '${overview.halfDay} half-day, counted separately'
                          : (overview.late > 0
                              ? '${overview.late} late arrivals'
                              : null),
                    ),
                    accent: const Color(0xFF16A34A),
                    onTap: () => context.push('/app/team-attendance'),
                  ),
                if (overview != null)
                  StatTile(
                    icon: Icons.cancel_outlined,
                    label: 'Absent',
                    value: '${overview.absent}',
                    hint: 'View team status',
                    accent: const Color(0xFFDC2626),
                    onTap: () => context.push('/app/team-attendance'),
                  ),
                if (overview != null)
                  StatTile(
                    icon: Icons.event_busy_outlined,
                    label: 'On leave',
                    value: '${overview.onLeave}',
                    hint: _hint(
                      trendOf(
                        overview.onLeave,
                        insights?.yesterdayOnLeave,
                        'vs yesterday',
                      ),
                      overview.halfDayLeave > 0
                          ? '${overview.halfDayLeave} half-day'
                          : null,
                    ),
                    accent: const Color(0xFF8B5CF6),
                    onTap: () => context.push('/app/team-attendance'),
                  ),
                if (_pending.any)
                  StatTile(
                    icon: Icons.pending_actions_outlined,
                    label: 'Pending approvals',
                    value: '${_pending.total}${_pending.failed ? '+' : ''}',
                    hint:
                        _pending.queueCount == 0
                            ? null
                            : 'Across ${_pending.queueCount} ${_pending.queueCount == 1 ? 'queue' : 'queues'}',
                    accent: const Color(0xFFD97706),
                    onTap: () => context.push('/app/approvals'),
                  ),
                StatTile(
                  icon: Icons.groups_outlined,
                  label: 'Total Employees',
                  wide: true,
                  accent: const Color(0xFF0F172A),
                  // Web counts from today's attendance overview; without attendance access, the company count.
                  value: '${overview?.total ?? dashboard.employeeCount ?? '—'}',
                  hint: _hint(
                    trendOf(
                      overview?.total,
                      insights?.headcountPrevMonthEnd,
                      'vs last month',
                    ),
                    overview == null
                        ? null
                        : '${overview.expectedEmployees} expected to work today',
                  ),
                ),
              ],
            ),
            // What needs a decision comes first, then today's figures, then the charts (audit
            // MOB-UX-008).
            if (_pending.any)
              DashPanel(
                title: 'Waiting for you',
                caption:
                    _pending.total == 0
                        ? null
                        : '${_pending.total}${_pending.failed ? '+' : ''} ${_pending.total == 1 && !_pending.failed ? 'needs' : 'need'} your decision',
                actionLabel: 'View all',
                // Every kind in one place, not just leave (MOB-UX-001).
                onAction: () => context.push('/app/approvals'),
                child:
                    _pending.newest.isEmpty
                        ? (_pending.failed
                            ? _PanelRetry(onRetry: _load)
                            : Padding(
                              padding: const EdgeInsets.symmetric(vertical: 8),
                              child: Text(
                                _pending.total > 0
                                    ? 'Open the Approvals inbox to see them.'
                                    : 'Nothing waiting for you.',
                                style: Theme.of(context).textTheme.bodySmall,
                              ),
                            ))
                        : Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            if (_pending.chips.isNotEmpty) ...[
                              _PendingChips(_pending.chips),
                              const SizedBox(height: 4),
                            ],
                            ...dashDivided([
                              for (final p in _pending.newest)
                                DashListRow(
                                  icon: _pendingIcon[p.kind]!,
                                  iconColor: _pendingTint[p.kind]!.$1,
                                  iconBackground: _pendingTint[p.kind]!.$2,
                                  title:
                                      '${_pendingTitle[p.kind]!} · ${_names[p.employeeId] ?? 'Employee'}',
                                  caption:
                                      p.at.isEmpty ? null : relativeTime(p.at),
                                  // The request itself, not its list (MOB-UX-003).
                                  onTap:
                                      () => context.push(
                                        '${_pendingRoute[p.kind]!}/${p.id}',
                                      ),
                                ),
                            ]),
                          ],
                        ),
              ),
            if (_pending.any) const SizedBox(height: 16),
            if (overview != null)
              DashPanel(
                title: 'Attendance Overview',
                actionLabel: 'View all',
                onAction: () => context.push('/app/team-attendance'),
                child:
                    overview.nobodyRecorded
                        ? _NoCheckIns(overview: overview)
                        : DonutChart(
                          centerLabel: 'Staff',
                          gridLegend: true,
                          segments: [
                            DonutSegment(
                              'Present',
                              overview.present,
                              const Color(0xFF16A34A),
                            ),
                            DonutSegment(
                              'Half day',
                              overview.halfDay,
                              const Color(0xFF84CC16),
                            ),
                            DonutSegment(
                              'On leave',
                              overview.onLeave,
                              const Color(0xFF8B5CF6),
                            ),
                            DonutSegment(
                              'Absent',
                              overview.absent,
                              const Color(0xFFEF4444),
                            ),
                            DonutSegment(
                              'WFH',
                              overview.remoteWork,
                              const Color(0xFF0D9488),
                            ),
                            DonutSegment(
                              'On duty',
                              overview.onDuty,
                              const Color(0xFF0EA5E9),
                            ),
                            DonutSegment(
                              'Others',
                              overview.others,
                              const Color(0xFF94A3B8),
                            ),
                          ],
                        ),
              ),
            if (_failed.contains('attendance'))
              DashPanel(
                title: 'Attendance Overview',
                child: _PanelRetry(onRetry: _load),
              ),
            if (permissions.contains(attendanceViewAll))
              _WeeklyAttendance(
                key: ValueKey('weekly:${_branchId ?? ''}'),
                branchId: _branchId,
                loadCount: _loadCount,
                zone:
                    ref.read(authControllerProvider).user?.companyTimezone ??
                    'Asia/Kolkata',
              ),
            if (insights == null && _failed.contains('insights'))
              DashPanel(
                title: 'Leave Statistics',
                child: _PanelRetry(onRetry: _load),
              ),
            if (insights != null)
              DashPanel(
                title: 'Leave Statistics',
                caption:
                    insights.leavePeriodStart != null &&
                            insights.leavePeriodEnd != null
                        ? _periodLabel(
                          insights.leavePeriodStart!,
                          insights.leavePeriodEnd!,
                        )
                        : null,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Container(
                      padding: const EdgeInsets.all(4),
                      decoration: BoxDecoration(
                        color: const Color(0xFFF7F8FA),
                        borderRadius: BorderRadius.circular(999),
                        border: Border.all(color: const Color(0xFFE4E7EB)),
                      ),
                      child: Row(
                        children: [
                          for (final (value, label) in const [
                            ('month', 'This Month'),
                            ('year', 'This Year'),
                          ])
                            Expanded(
                              child: Material(
                                color:
                                    _leaveScope == value
                                        ? const Color(0xFF2563EB)
                                        : Colors.transparent,
                                borderRadius: BorderRadius.circular(999),
                                child: InkWell(
                                  borderRadius: BorderRadius.circular(999),
                                  onTap:
                                      _insightsLoading
                                          ? null
                                          : () => _setLeaveScope(value),
                                  child: Container(
                                    constraints: const BoxConstraints(
                                      minHeight: 40,
                                    ),
                                    alignment: Alignment.center,
                                    child: Text(
                                      label,
                                      style: TextStyle(
                                        fontSize: 13,
                                        fontWeight: FontWeight.w600,
                                        color:
                                            _leaveScope == value
                                                ? Colors.white
                                                : const Color(0xFF52606D),
                                      ),
                                    ),
                                  ),
                                ),
                              ),
                            ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 12),
                    if (insights.leaveByType.isEmpty)
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 16),
                        child: Text(
                          'No approved leave in this period.',
                          textAlign: TextAlign.center,
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      )
                    else
                      DonutChart(
                        centerLabel: 'Days',
                        sideLegend: true,
                        legendValueSuffix: 'd',
                        segments: [
                          for (var i = 0; i < insights.leaveByType.length; i++)
                            DonutSegment(
                              insights.leaveByType[i].name.replaceAll(
                                RegExp(r' Leave$'),
                                '',
                              ),
                              insights.leaveByType[i].days,
                              leaveColours[i % leaveColours.length],
                            ),
                        ],
                      ),
                  ],
                ),
              ),
            if (insights != null && insights.recentActivities.isNotEmpty)
              DashPanel(
                title: 'Recent Activities',
                child: Column(
                  children: dashDivided([
                    for (final a in insights.recentActivities.take(4))
                      () {
                        final (icon, fg, bg) = _activityLook(a.title);
                        return DashListRow(
                          icon: icon,
                          iconColor: fg,
                          iconBackground: bg,
                          title:
                              a.subject == null
                                  ? a.title
                                  : '${a.title} · ${a.subject}',
                          caption: a.detail,
                        );
                      }(),
                  ]),
                ),
              ),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
              child: _QuickActions(permissions: permissions),
            ),
            const SizedBox(height: 28),
            const _KrewoxaFooter(),
            const SizedBox(height: 28),
          ],
        ),
      ),
    );
  }
}

/// Stitch's "Weekly attendance" bars and "Headcount by department", from `/attendance/summary`
/// (its per-day series and department breakdown). Hidden when the summary can't be read.
class _WeeklyAttendance extends ConsumerStatefulWidget {
  const _WeeklyAttendance({super.key, required this.zone, required this.branchId, required this.loadCount});
  final String zone;
  final String? branchId;
  final int loadCount;

  @override
  ConsumerState<_WeeklyAttendance> createState() => _WeeklyAttendanceState();
}

class _WeeklyAttendanceState extends ConsumerState<_WeeklyAttendance> {
  AttendanceTotals? _totals;
  int _request = 0;

  @override
  void initState() {
    super.initState();
    _fetch();
  }

  @override
  void didUpdateWidget(_WeeklyAttendance oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.loadCount != widget.loadCount) _fetch();
  }

  Future<void> _fetch() async {
    final request = ++_request;
    try {
      final to = businessToday(widget.zone);
      final totals = await ref
          .read(attendanceRepositoryProvider)
          .attendanceSummary(dateFrom: addDaysIso(to, -6), dateTo: to, filters: AttendanceFilters(branchId: widget.branchId));
      if (mounted && request == _request) setState(() => _totals = totals);
    } catch (e, st) {
      if (mounted && request == _request) setState(() => _totals = null);
      AppDiagnostics.instance.recordHandled(
        e,
        st,
      ); // the panel is simply left out
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = _totals;
    if (t == null) return const SizedBox.shrink();
    final groups =
        t.byDepartment.where((g) => g.headcount > 0).toList()
          ..sort((a, b) => b.headcount.compareTo(a.headcount));
    final maxHead = groups.isEmpty ? 1 : groups.first.headcount;
    return Column(
      children: [
        DashPanel(
          title: 'Weekly Attendance',
          caption: 'Present rate, last 7 days',
          child: SizedBox(
            height: 148,
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                for (final d in t.daily)
                  Expanded(
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.end,
                      children: [
                        Text(
                          d.rate == null ? '–' : '${d.rate!.round()}%',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w500,
                            color:
                                d.date == t.focusDate
                                    ? const Color(0xFF2563EB)
                                    : const Color(0xFF64748B),
                          ),
                        ),
                        const SizedBox(height: 4),
                        Container(
                          margin: const EdgeInsets.symmetric(horizontal: 8),
                          height:
                              d.rate == null
                                  ? 4
                                  : (d.rate! / 100 * 80)
                                      .clamp(4, 80)
                                      .toDouble(),
                          decoration: BoxDecoration(
                            color:
                                d.rate == null
                                    ? const Color(0xFFE2E8F0)
                                    : (d.date == t.focusDate
                                        ? const Color(0xFF2563EB)
                                        : const Color(0xFFBFDBFE)),
                            borderRadius: const BorderRadius.vertical(
                              top: Radius.circular(4),
                            ),
                          ),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          const [
                            'Mon',
                            'Tue',
                            'Wed',
                            'Thu',
                            'Fri',
                            'Sat',
                            'Sun',
                          ][DateTime.parse(d.date).weekday - 1],
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w500,
                            color:
                                d.date == t.focusDate
                                    ? const Color(0xFF2563EB)
                                    : const Color(0xFF64748B),
                          ),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
          ),
        ),
        if (groups.isNotEmpty)
          DashPanel(
            title: 'Headcount by Department',
            child: Column(
              children: [
                for (final g in groups.take(6))
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 6),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: Text(
                                g.name,
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(
                                  fontSize: 13,
                                  color: Color(0xFF0F172A),
                                ),
                              ),
                            ),
                            Text(
                              '${g.headcount}',
                              style: const TextStyle(
                                fontSize: 14,
                                fontWeight: FontWeight.w600,
                                color: Color(0xFF0F172A),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        ClipRRect(
                          borderRadius: BorderRadius.circular(4),
                          child: LinearProgressIndicator(
                            value: g.headcount / maxHead,
                            minHeight: 8,
                            backgroundColor: const Color(0xFFE2E8F0),
                            color: const Color(0xFF2563EB),
                          ),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
          ),
      ],
    );
  }
}

/// A panel whose figures could not be read: says so, with a retry (audit MOB-UX-033).
class _PanelRetry extends StatelessWidget {
  const _PanelRetry({required this.onRetry});
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 4),
    child: Row(
      children: [
        Icon(
          Icons.cloud_off_rounded,
          size: 18,
          color: Theme.of(context).colorScheme.error,
        ),
        const SizedBox(width: 8),
        Expanded(
          child: Text(
            'Couldn\'t load this.',
            style: Theme.of(context).textTheme.bodyMedium,
          ),
        ),
        TextButton(onPressed: onRetry, child: const Text('Try again')),
      ],
    ),
  );
}

/// A trend ("+5% vs yesterday") and a note on one line, either optional.
String? _hint(({int pct, String label})? trend, String? note) {
  final parts = [if (trend != null) trendText(trend), if (note != null) note];
  return parts.isEmpty ? null : parts.join(' · ');
}

/// Web `NoCheckIns`: nobody is in a tracked status yet, so no chart.
class _NoCheckIns extends StatelessWidget {
  const _NoCheckIns({required this.overview});
  final AttendanceOverviewSummary overview;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 16),
      child: Column(
        children: [
          Icon(
            Icons.monitor_heart_outlined,
            color: theme.colorScheme.onSurfaceVariant,
          ),
          const SizedBox(height: 8),
          Text(
            'No check-ins recorded yet',
            style: theme.textTheme.bodyMedium?.copyWith(
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            '${overview.total} employees · ${overview.expectedEmployees} expected to work today',
            textAlign: TextAlign.center,
            style: theme.textTheme.bodySmall,
          ),
        ],
      ),
    );
  }
}

/// Used for the permission/loading/error/empty states, which keep a plain app bar.
class _DashboardScaffold extends StatelessWidget {
  const _DashboardScaffold({required this.child, this.onRefresh});

  final Widget child;
  final Future<void> Function()? onRefresh;

  @override
  Widget build(BuildContext context) {
    final body =
        onRefresh == null
            ? child
            : RefreshIndicator(onRefresh: onRefresh!, child: child);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Dashboard'),
        automaticallyImplyLeading: false,
      ),
      body: body,
    );
  }
}

/// A soft card surface shared by every dashboard section.
class _Panel extends StatelessWidget {
  const _Panel({required this.child, this.padding = const EdgeInsets.all(16)});

  final Widget child;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final dark = scheme.brightness == Brightness.dark;
    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: dark ? scheme.surfaceContainer : scheme.surfaceContainerLowest,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: scheme.outlineVariant.withValues(alpha: 0.6)),
        boxShadow: [
          if (!dark)
            BoxShadow(
              color: AppBrand.navy.withValues(alpha: 0.05),
              blurRadius: 12,
              offset: const Offset(0, 2),
            ),
        ],
      ),
      child: child,
    );
  }
}

class _SetupProgressCard extends StatelessWidget {
  const _SetupProgressCard({required this.progress, required this.companyName});

  final DashboardSetupProgress progress;
  final String companyName;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final status = theme.extension<AppStatusColors>() ?? AppStatusColors.light;
    if (progress.isComplete) {
      return _Panel(
        child: Row(
          children: [
            Container(
              width: 40,
              height: 40,
              decoration: BoxDecoration(
                color: status.successSubtle,
                shape: BoxShape.circle,
              ),
              child: Icon(Icons.check_rounded, color: status.success),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Setup complete', style: theme.textTheme.headlineSmall),
                  const SizedBox(height: 2),
                  Text(
                    '$companyName is fully configured. Keep contact and locale details current in the company profile.',
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: scheme.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      );
    }
    final share =
        progress.stepsTotal == 0
            ? 0.0
            : progress.stepsCompleted / progress.stepsTotal;
    return _Panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              SizedBox(
                width: 56,
                height: 56,
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    CircularProgressIndicator(
                      value: share,
                      strokeWidth: 6,
                      strokeCap: StrokeCap.round,
                      backgroundColor: scheme.surfaceContainerHigh,
                    ),
                    Center(
                      child: Text(
                        '${(share * 100).round()}%',
                        style: theme.textTheme.labelMedium?.copyWith(
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Finish setting up $companyName',
                      style: theme.textTheme.headlineSmall,
                    ),
                    const SizedBox(height: 2),
                    Text(
                      '${progress.stepsCompleted} of ${progress.stepsTotal} steps complete',
                      style: theme.textTheme.bodyMedium?.copyWith(
                        color: scheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          FilledButton.icon(
            onPressed: () => context.push('/app/setup'),
            style: FilledButton.styleFrom(
              minimumSize: const Size.fromHeight(44),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(AppRadii.xl),
              ),
            ),
            icon: const Icon(Icons.arrow_forward_rounded, size: 18),
            label: const Text('Continue setup'),
          ),
        ],
      ),
    );
  }
}

class _QuickAction {
  const _QuickAction(this.label, this.icon, this.route, this.color);
  final String label;
  final IconData icon;
  final String route;
  final Color color;
}

/// Only the shortcuts the viewer can open, as web's action tiles; each follows the menu's rule.
class _QuickActions extends StatelessWidget {
  const _QuickActions({required this.permissions});

  final List<String> permissions;

  static const _actions = [
    _QuickAction(
      'Employees',
      Icons.people_alt_outlined,
      '/app/employees',
      Color(0xFF2563EB),
    ),
    _QuickAction(
      'Onboarding',
      Icons.person_add_alt_1_outlined,
      '/app/onboarding',
      Color(0xFF0D9488),
    ),
    _QuickAction(
      'Attendance',
      Icons.fact_check_outlined,
      '/app/team-attendance',
      Color(0xFF16A34A),
    ),
    _QuickAction(
      'Balances',
      Icons.beach_access_outlined,
      '/app/leave-balances',
      Color(0xFF8B5CF6),
    ),
    _QuickAction(
      'Payroll',
      Icons.payments_outlined,
      '/app/payroll/pay-runs',
      Color(0xFFF59E0B),
    ),
    _QuickAction(
      'Rosters',
      Icons.event_available_outlined,
      '/app/schedule',
      Color(0xFF0EA5E9),
    ),
    _QuickAction(
      'Corrections',
      Icons.edit_note_rounded,
      '/app/regularizations',
      Color(0xFFEF4444),
    ),
    _QuickAction(
      'Company',
      Icons.apartment_outlined,
      '/app/company',
      Color(0xFF64748B),
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final dark = theme.brightness == Brightness.dark;
    final shown = [
      for (final a in _actions)
        if (menuAllows(a.route, permissions)) a,
    ];
    if (shown.isEmpty) return const SizedBox.shrink();
    return _Panel(
      padding: const EdgeInsets.fromLTRB(8, 16, 8, 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Padding(
            padding: EdgeInsets.fromLTRB(8, 0, 8, 12),
            child: Text(
              'Quick actions',
              style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: Color(0xFF0F172A),
              ),
            ),
          ),
          GridView.count(
            crossAxisCount: 4,
            padding: EdgeInsets.zero,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 12,
            childAspectRatio: 0.9,
            children: [
              for (final action in shown)
                InkWell(
                  onTap: () => context.push(action.route),
                  borderRadius: BorderRadius.circular(12),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Container(
                        width: 48,
                        height: 48,
                        decoration: BoxDecoration(
                          color: action.color.withValues(
                            alpha: dark ? 0.2 : 0.1,
                          ),
                          borderRadius: BorderRadius.circular(14),
                        ),
                        child: Icon(
                          action.icon,
                          color:
                              dark
                                  ? Color.lerp(action.color, Colors.white, 0.3)
                                  : action.color,
                        ),
                      ),
                      const SizedBox(height: 8),
                      Text(
                        action.label,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: theme.textTheme.bodySmall?.copyWith(
                          fontWeight: FontWeight.w500,
                          color: theme.colorScheme.onSurface,
                        ),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

/// "Powered by" and the Krewoxa wordmark, quietly at the foot of the dashboard.
class _KrewoxaFooter extends StatelessWidget {
  const _KrewoxaFooter();

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: const [
        Text(
          'Powered by',
          style: TextStyle(
            fontSize: 11,
            letterSpacing: 0.4,
            color: Color(0xFF94A3B8),
          ),
        ),
        SizedBox(height: 6),
        Image(
          image: ResizeImage(
            AssetImage('assets/brand/krewoxa-wordmark.png'),
            width: 420,
          ),
          width: 104,
          semanticLabel: 'Krewoxa',
          color: Color(0xFF64748B),
          colorBlendMode: BlendMode.srcIn,
        ),
      ],
    );
  }
}

/// The waiting queues as small coloured chips ("3 Leave"), so the panel shows where the work is at a
/// glance instead of one long line of text.
class _PendingChips extends StatelessWidget {
  const _PendingChips(this.chips);
  final List<(String, int, String)> chips;

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        for (final (label, count, kind) in chips) _chip(label, count, kind),
      ],
    );
  }

  static Widget _chip(String label, int count, String kind) {
    final icon = _pendingIcon[kind] ?? AppIcon.onboarding.data();
    final (ink, bg) =
        _pendingTint[kind] ??
        (const Color(0xFF15803D), const Color(0xFFF0FDF4));
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(999),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 16, color: ink),
          const SizedBox(width: 6),
          Text(
            '$count',
            style: TextStyle(
              color: ink,
              fontSize: 14,
              fontWeight: FontWeight.w800,
            ),
          ),
          const SizedBox(width: 4),
          Text(
            label,
            style: TextStyle(
              color: ink,
              fontSize: 13,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }
}
