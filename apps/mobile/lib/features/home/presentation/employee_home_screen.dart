import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart' show SystemUiOverlayStyle;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/auth/permissions.dart';
import '../../../core/nav/nav_entries.dart' show kPayrollInRelease;
import '../../../core/theme/employee_theme_scope.dart';
import '../../../core/time.dart';
import '../../attendance/data/attendance_repository.dart';
import '../../attendance/domain/face_enrollment_window.dart';
import '../../attendance/domain/today_state.dart';
import '../../attendance/presentation/context_punch_ui.dart';
import '../../attendance/presentation/face_enrollment_screen.dart';
import '../../attendance/presentation/raise_correction.dart';
import '../../approvals/data/approvals_repository.dart' show canApproveAnything;
import '../../approvals/presentation/approvals_screen.dart' show pendingApprovalsCountProvider;
import '../../leave/presentation/leave_applications_screen.dart' show openLeaveApplicationForm;
import '../../../core/api/api_error.dart';
import '../../attendance/state/punch_controller.dart';
import '../../attendance/state/today_provider.dart';
import '../../auth/state/auth_controller.dart';
import '../../leave/data/leave_repository.dart';
import '../../leave/presentation/leave_application_detail_screen.dart';
import '../../payroll/data/payroll_repository.dart' show PayslipSummary;
import '../state/home_providers.dart';
import 'home_sections.dart' show showShiftSheet;
import '../state/home_stats.dart';
import '../../notifications/presentation/notification_bell.dart';
import '../../notifications/state/unread_count.dart';
import 'dashboard_design.dart';
import 'home_section_state.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/diagnostics/app_diagnostics.dart';
import '../../attendance/domain/face_reject_reasons.dart';

/// The employee's face-enrollment status, read once for Home so the punch control knows whether
/// to offer a plain or a face punch before it offers anything (spec S10: disabled until known).
final homeFaceStatusProvider = FutureProvider.autoDispose.family<FaceEnrollmentStatus, String>((ref, employeeId) async {
  final status = await ref.watch(attendanceRepositoryProvider).getMyFaceEnrollment();
  ref.read(punchControllerProvider.notifier).setFaceRequired(status.faceVerificationRequired);
  return status;
});

/// Employee dashboard. Every figure is read from the existing APIs (attendance days and punches,
/// leave balances and applications, corrections, payslips, work profile); nothing is hard-coded,
/// and a card whose data is missing shows "—" rather than a made-up value. Punching goes through
/// the same [PunchController] as the Attendance tab.
class EmployeeHomeScreen extends ConsumerStatefulWidget {
  const EmployeeHomeScreen({super.key, this.payroll = kPayrollInRelease});

  /// Whether pay shows at all; see [kPayrollInRelease].
  final bool payroll;

  @override
  ConsumerState<EmployeeHomeScreen> createState() => _EmployeeHomeScreenState();
}

class _EmployeeHomeScreenState extends ConsumerState<EmployeeHomeScreen> {

  void _refreshAll(String employeeId, TodayKey key) {
    ref.read(unreadCountProvider.notifier).refresh();
    ref.invalidate(todayDataProvider(key));
    ref.invalidate(homeEmployeeProvider(employeeId));
    ref.invalidate(homeBalancesProvider(employeeId));
    ref.invalidate(homeLeaveProvider(employeeId));
    ref.invalidate(homeSubmittedCorrectionsProvider(employeeId));
    ref.invalidate(homeFaceStatusProvider(employeeId));
    ref.invalidate(homeLatestPayslipProvider(employeeId));
    ref.invalidate(homeWorkProfileProvider(employeeId));
    ref.invalidate(homeMonthDaysProvider((employeeId: employeeId, zone: key.zone)));
    ref.invalidate(pendingApprovalsCountProvider);
  }

  void _punch(String direction, TodayKey key) {
    final ui = ContextPunchUi(context, ref, onPunchedCallback: () => ref.invalidate(todayDataProvider(key)), onFaceNotEnrolledCallback: () => ref.invalidate(homeFaceStatusProvider(key.employeeId)));
    final controller = ref.read(punchControllerProvider.notifier);
    // Face verification is for check-in only; check-out is a plain punch.
    if (ref.read(punchControllerProvider).faceRequired && direction == 'IN') {
      controller.punchFace(direction, ui);
    } else {
      controller.punchPlain(direction, ui);
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authControllerProvider).user;
    final employeeId = user?.employeeId;
    final permissions = user?.permissions ?? const <String>[];
    final zone = user?.companyTimezone ?? 'Asia/Kolkata';

    if (employeeId == null) {
      return Scaffold(
        backgroundColor: Sp.canvas,
        body: SafeArea(child: Column(children: [_Header(onBell: () => context.push('/app/notifications'), onProfile: () => context.push('/app/me')), const Expanded(child: Center(child: Text('No employee record is linked to your account.')))])),
      );
    }

    final key = (employeeId: employeeId, zone: zone);
    final canViewAttendance = permissions.contains(attendanceView);
    final canPunch = permissions.contains(attendancePunch);
    final canSeeLeave = permissions.contains(leaveBalanceView);
    final canSeeName = permissions.contains(employeeView);
    final canSeePayslip = widget.payroll && permissions.contains(payrollPayslipViewOwn);

    final employee = canSeeName ? ref.watch(homeEmployeeProvider(employeeId)).valueOrNull : null;
    final profile = canViewAttendance ? ref.watch(homeWorkProfileProvider(employeeId)).valueOrNull : null;
    final todayAsync = canViewAttendance ? ref.watch(todayDataProvider(key)) : null;
    final today = todayAsync?.valueOrNull;
    final state = todayAsync == null ? null : todayStateOf(todayAsync, key);
    final todayDate = today?.today ?? businessToday(zone);
    final monthDays = canViewAttendance ? ref.watch(homeMonthDaysProvider(key)).valueOrNull : null;
    final balancesAsync = canSeeLeave ? ref.watch(homeBalancesProvider(employeeId)) : null;
    final balances = balancesAsync?.valueOrNull;
    final leaveAsync = canSeeLeave ? ref.watch(homeLeaveProvider(employeeId)) : null;
    final correctionsAsync = canViewAttendance ? ref.watch(homeSubmittedCorrectionsProvider(employeeId)) : null;
    final leaveApps = leaveAsync?.valueOrNull;
    final corrections = correctionsAsync?.valueOrNull;
    // A failed read is not an empty one: each is told apart below and gets its own retry.
    final leaveFailed = homeReadFailed(leaveAsync), correctionsFailed = homeReadFailed(correctionsAsync);
    final payslip = canSeePayslip ? ref.watch(homeLatestPayslipProvider(employeeId)).valueOrNull : null;
    final face = canPunch ? ref.watch(homeFaceStatusProvider(employeeId)) : null;
    final typeNames = {for (final b in balances ?? const <LeaveBalance>[]) b.leaveTypeId: b.leaveTypeName};
    // A manager's own queue: requests waiting for *their* decision (MOB-UX-001).
    final approvalsAsync = canApproveAnything(permissions) ? ref.watch(pendingApprovalsCountProvider) : null;
    final approvalsWaiting = approvalsAsync?.valueOrNull;
    final approvalsFailed = homeReadFailed(approvalsAsync);
    // A refresh that failed over a value already on screen: the old figures stay, marked as stale.
    final staleLeave = homeRefreshFailed(leaveAsync), staleCorrections = homeRefreshFailed(correctionsAsync), staleApprovals = homeRefreshFailed(approvalsAsync);

    final pendingLeave = [for (final a in leaveApps ?? const <LeaveApplication>[]) if (a.status == 'SUBMITTED') a];
    final pendingCorrections = corrections ?? const <HomeCorrection>[];
    final attentionCount = pendingLeave.length + pendingCorrections.length;

    return Scaffold(
      backgroundColor: Sp.canvas,
      body: AnnotatedRegion<SystemUiOverlayStyle>(
        // The header is white, so the status-bar icons are dark.
        value: SystemUiOverlayStyle.dark,
        child: SafeArea(
          top: false,
          bottom: false,
          child: Column(children: [
            _Header(onBell: () => context.push('/app/notifications'), onProfile: () => context.push('/app/me'), name: employee?.fullName),
            HomeConnectionNotice(zone: zone, reconnecting: todayAsync?.isLoading ?? false, onRetry: () => _refreshAll(employeeId, key)),
            Expanded(
              child: RefreshIndicator(
                onRefresh: () async {
                  _refreshAll(employeeId, key);
                  await ref.read(todayDataProvider(key).future).catchError((Object e, StackTrace s) {
                    AppDiagnostics.instance.recordHandled(e, s);
                    return TodayData(punches: null, days: null, today: businessToday(zone));
                  });
                },
                child: ListView(
                  physics: const AlwaysScrollableScrollPhysics(),
                  padding: const EdgeInsets.fromLTRB(16, 20, 16, 24),
                  children: [
                    _Greeting(name: employee?.firstName, date: todayDate),
                    const SizedBox(height: 20),
                    if (staleLeave || staleCorrections || staleApprovals) ...[
                      HomeSectionError(
                        message: "Couldn't refresh. Showing earlier data.",
                        onRetry: () {
                          if (staleLeave) ref.invalidate(homeLeaveProvider(employeeId));
                          if (staleCorrections) ref.invalidate(homeSubmittedCorrectionsProvider(employeeId));
                          if (staleApprovals) ref.invalidate(pendingApprovalsCountProvider);
                        },
                      ),
                      const SizedBox(height: 20),
                    ],
                    if (canViewAttendance && state != null)
                      _PunchCard(
                        state: state,
                        data: today,
                        zone: zone,
                        shift: _shiftLabel(profile),
                        onShiftTap: profile == null || profile.shiftName == null && _shiftLabel(profile) == null
                            ? null
                            : () => showShiftSheet(context, profile, fallbackZone: zone, onOpenCalendar: () => context.push('/app/me/calendar'), onOpenRoster: () => context.push('/app/my-roster')),
                        canPunch: canPunch,
                        faceKnown: face == null || !face.isLoading || face.hasValue,
                        onPunch: (d) => _punch(d, key),
                        onRetry: () => ref.invalidate(todayDataProvider(key)),
                      ),
                    if (canPunch && (face?.valueOrNull?.worthShowing ?? false)) ...[
                      const SizedBox(height: 20),
                      FaceSetupCard(status: face!.valueOrNull!, onChanged: () => ref.invalidate(homeFaceStatusProvider(employeeId))),
                    ],
                    if (approvalsWaiting != null && approvalsWaiting > 0) ...[
                      const SizedBox(height: 20),
                      _ApprovalsCard(count: approvalsWaiting, onTap: () async {
                        await context.push('/app/approvals');
                        if (mounted) ref.invalidate(pendingApprovalsCountProvider);
                      }),
                    ],
                    if (approvalsFailed) ...[
                      const SizedBox(height: 20),
                      HomeSectionError(message: "Couldn't load your approvals.", onRetry: () => ref.invalidate(pendingApprovalsCountProvider)),
                    ],
                    const SizedBox(height: 20),
                    const Text('Quick Actions', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF334155))),
                    const SizedBox(height: 10),
                    _quickActions(context, permissions, payslip, monthDays, todayDate, employeeId),
                    if (attentionCount > 0) ...[const SizedBox(height: 20), _pendingCard(context, pendingLeave, pendingCorrections, typeNames, attentionCount)],
                    // Shown beside whatever did load, so one failure hides neither the other read nor itself.
                    if (leaveFailed) ...[
                      const SizedBox(height: 20),
                      HomeSectionError(message: "Couldn't load your leave requests.", onRetry: () => ref.invalidate(homeLeaveProvider(employeeId))),
                    ],
                    if (correctionsFailed) ...[
                      const SizedBox(height: 20),
                      HomeSectionError(message: "Couldn't load your attendance corrections.", onRetry: () => ref.invalidate(homeSubmittedCorrectionsProvider(employeeId))),
                    ],
                  ],
                ),
              ),
            ),
          ]),
        ),
      ),
    );
  }

  // ---- quick actions --------------------------------------------------------------------------

  /// Each shortcut does what its label says (MOB-UX-007): the leave and correction forms open
  /// directly, the payslip tile opens the latest payslip, and "My Calendar" opens the calendar.
  Widget _quickActions(BuildContext context, List<String> permissions, PayslipSummary? payslip, List<AttendanceDay>? monthDays, String todayDate, String employeeId) {
    final flagged = _lastFlaggedDay(monthDays, todayDate);
    final items = <Widget>[
      if (permissions.contains(leaveApplicationSubmit)) SpQuickAction(icon: Icons.event_available_outlined, label: 'Apply leave', onTap: () => _applyLeave(employeeId)),
      if (widget.payroll && permissions.contains(payrollPayslipViewOwn)) SpQuickAction(icon: Icons.receipt_long_outlined, label: 'Payslips', onTap: () => context.go('/app/me/payslips')),
      if (permissions.contains(attendanceView)) SpQuickAction(icon: Icons.calendar_month_outlined, label: 'Attendance calendar', onTap: () => context.push('/app/me/calendar')),
      if (permissions.contains(attendanceRegularizationRequest)) SpQuickAction(icon: Icons.edit_calendar_outlined, label: 'Regularize', onTap: () => _raiseCorrection(employeeId, flagged)),
    ];
    return _TwoColumnGrid(children: items);
  }

  Widget _pendingCard(BuildContext context, List<LeaveApplication> leave, List<HomeCorrection> corrections, Map<String, String> typeNames, int count) {
    final rows = <Widget>[
      for (final a in leave)
        SpPendingRow(
          title: 'Leave request',
          caption: '${typeNames[a.leaveTypeId] ?? 'Leave'} • ${_range(a.startDate, a.endDate)}',
          status: 'Pending',
          onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => EmployeeThemeScope(child: LeaveApplicationDetailScreen(applicationId: a.id, initial: a)))),
        ),
      for (final c in corrections)
        SpPendingRow(
          title: 'Attendance regularization',
          caption: [c.title, if (c.caption != null) _shortDate(c.caption!)].join(' • '),
          status: 'Pending',
          onTap: () => context.push('/app/regularizations/${c.id}'),
        ),
    ].take(3).toList();
    return SpCard(
      padding: const EdgeInsets.all(16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          const Text('Pending for you', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Sp.ink)),
          InkWell(onTap: () => _openPending(context, hasLeave: leave.isNotEmpty), child: Padding(padding: const EdgeInsets.symmetric(vertical: 12), child: Text('View all', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Sp.primary)))),
        ]),
        for (var i = 0; i < rows.length; i++) ...[if (i > 0) const Divider(height: 1, color: Sp.divider), rows[i]],
      ]),
    );
  }

  /// The latest past day this month that the server flagged as needing a correction (a missing
  /// punch or an incomplete day), to prefill the correction form. Null when there is none.
  static AttendanceDay? _lastFlaggedDay(List<AttendanceDay>? days, String today) {
    AttendanceDay? latest;
    for (final d in days ?? const <AttendanceDay>[]) {
      if (d.attendanceDate.compareTo(today) >= 0) continue;
      final flagged = d.raw['missing_punch'] == true || d.attendanceStatus == 'INCOMPLETE';
      if (flagged && (latest == null || d.attendanceDate.compareTo(latest.attendanceDate) > 0)) latest = d;
    }
    return latest;
  }

  Future<void> _applyLeave(String employeeId) async {
    final messenger = ScaffoldMessenger.of(context);
    if (!await openLeaveApplicationForm(context, ref) || !mounted) return;
    messenger.showSnackBar(const SnackBar(content: Text('Leave application submitted.')));
    ref.invalidate(homeLeaveProvider(employeeId));
    ref.invalidate(homeBalancesProvider(employeeId));
  }

  Future<void> _raiseCorrection(String employeeId, AttendanceDay? day) async {
    final messenger = ScaffoldMessenger.of(context);
    if (!await raiseOwnCorrection(context, ref, day: day) || !mounted) return;
    messenger.showSnackBar(const SnackBar(content: Text('Correction request submitted.')));
    ref.invalidate(homeSubmittedCorrectionsProvider(employeeId));
  }

  /// "Pending" and "View all" open the list the waiting requests are in: leave when there is any
  /// pending leave, otherwise the corrections list.
  void _openPending(BuildContext context, {required bool hasLeave}) {
    if (hasLeave) {
      context.go('/app/leave-applications');
    } else {
      context.push('/app/regularizations');
    }
  }

  /// "9:30 am – 6:30 pm" for the shift pill, or null when the profile has no shift hours.
  static String? _shiftLabel(HomeWorkProfile? profile) {
    final start = formatHhmm12(profile?.shiftStart), end = formatHhmm12(profile?.shiftEnd);
    return start == null || end == null ? null : '$start – $end';
  }

  // ---- formatting helpers ---------------------------------------------------------------------

  static const _mo = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];


  static String _shortDate(String iso) {
    final d = DateTime.tryParse(iso);
    return d == null ? iso : '${d.day} ${_mo[d.month - 1]}';
  }

  /// "12–13 Nov", "12 Nov", or "30 Oct – 2 Nov".
  static String _range(String a, String b) {
    final s = DateTime.tryParse(a), e = DateTime.tryParse(b);
    if (s == null || e == null) return a == b ? a : '$a – $b';
    if (a == b) return '${s.day} ${_mo[s.month - 1]}';
    if (s.month == e.month) return '${s.day}–${e.day} ${_mo[e.month - 1]}';
    return '${s.day} ${_mo[s.month - 1]} – ${e.day} ${_mo[e.month - 1]}';
  }

}

/// Two equal columns whose rows are exactly as tall as their content. Unlike a [GridView] with a
/// fixed `childAspectRatio`, the cell height follows the text (system font size, long captions), so
/// nothing is clipped or overflows; the two cells in a row are stretched to the same height.
class _TwoColumnGrid extends StatelessWidget {
  const _TwoColumnGrid({required this.children});
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final rows = <Widget>[];
    for (var i = 0; i < children.length; i += 2) {
      if (rows.isNotEmpty) rows.add(const SizedBox(height: 12));
      rows.add(IntrinsicHeight(
        child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Expanded(child: children[i]),
          const SizedBox(width: 12),
          Expanded(child: i + 1 < children.length ? children[i + 1] : const SizedBox.shrink()),
        ]),
      ));
    }
    return Column(children: rows);
  }
}

class _Header extends StatelessWidget {
  const _Header({required this.onBell, required this.onProfile, this.name});
  final VoidCallback onBell;
  final VoidCallback onProfile;
  final String? name;

  @override
  Widget build(BuildContext context) => DecoratedBox(
        decoration: const BoxDecoration(color: Colors.white, boxShadow: [BoxShadow(color: Color(0x14000000), blurRadius: 3, offset: Offset(0, 1))]),
        child: SafeArea(
          bottom: false,
          child: SizedBox(
            height: 56,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Row(children: [
                Container(
                  width: 36,
                  height: 36,
                  padding: const EdgeInsets.all(7),
                  decoration: BoxDecoration(color: Colors.white, border: Border.all(color: const Color(0xFFDBEAFE)), borderRadius: BorderRadius.circular(8)),
                  child: const Image(image: AssetImage('assets/brand/krewoxa-mark.png'), semanticLabel: 'Krewoxa'),
                ),
                const SizedBox(width: 10),
                const Expanded(child: Text('Krewoxa', maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, letterSpacing: -0.4, color: Sp.ink))),
                _ProfileButton(name: name, onPressed: onProfile),
                NotificationBell(onPressed: onBell, color: const Color(0xFF475569)),
              ]),
            ),
          ),
        ),
      );
}

/// The way to the signed-in user's own profile (`/app/me`, the existing profile screen) from Home.
/// A 48 dp target around a 36 dp avatar; the initial is the employee's, and "Me" shows until the
/// name has loaded (or when this account may not read it) so nothing is made up.
class _ProfileButton extends StatelessWidget {
  const _ProfileButton({required this.onPressed, this.name});
  final VoidCallback onPressed;
  final String? name;

  @override
  Widget build(BuildContext context) {
    final trimmed = name?.trim() ?? '';
    final initial = trimmed.isEmpty ? null : String.fromCharCode(trimmed.runes.first).toUpperCase();
    return Tooltip(
      message: 'Your profile',
      child: Semantics(
        button: true,
        label: 'Your profile',
        onTap: onPressed,
        excludeSemantics: true,
        child: Material(
          type: MaterialType.transparency,
          child: InkResponse(
            onTap: onPressed,
            radius: 24,
            child: SizedBox(
              width: 48,
              height: 48,
              child: Center(
                child: Container(
                  width: 36,
                  height: 36,
                  alignment: Alignment.center,
                  decoration: const BoxDecoration(color: Color(0xFFDBEAFE), shape: BoxShape.circle),
                  // Not scaled with text size: the avatar is a fixed-size mark inside a fixed 48 dp target.
                  child: Text(initial ?? 'Me', maxLines: 1, textScaler: TextScaler.noScaling, style: TextStyle(fontSize: initial == null ? 12 : 15, fontWeight: FontWeight.w700, color: Dd.navy)),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Greeting extends StatelessWidget {
  const _Greeting({this.name, required this.date});
  final String? name;
  final String date;

  static String _salutation() {
    final h = DateTime.now().hour;
    return h < 12 ? 'Good morning' : (h < 17 ? 'Good afternoon' : 'Good evening');
  }

  static String _dateLine(String iso) {
    const wd = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
    const mo = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    final d = DateTime.parse(iso);
    return '${wd[d.weekday - 1]}, ${mo[d.month - 1]} ${d.day}, ${d.year}';
  }

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(name == null || name!.isEmpty ? _salutation() : '${_salutation()}, $name', style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w700, letterSpacing: -0.4, color: Sp.ink, height: 1.25)),
        const SizedBox(height: 2),
        Text(_dateLine(date), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: Sp.slate500)),
      ]);
}

/// Rebuilds [builder] every second while [running]; otherwise builds once.
class _Ticking extends StatefulWidget {
  const _Ticking({required this.running, required this.builder});
  final bool running;
  final WidgetBuilder builder;

  @override
  State<_Ticking> createState() => _TickingState();
}

class _TickingState extends State<_Ticking> {
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _sync();
  }

  @override
  void didUpdateWidget(covariant _Ticking old) {
    super.didUpdateWidget(old);
    if (old.running != widget.running) _sync();
  }

  void _sync() {
    _timer?.cancel();
    _timer = widget.running ? Timer.periodic(const Duration(seconds: 1), (_) => setState(() {})) : null;
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.builder(context);
}

/// The "worked today" card: status line, live clock, progress, and the punch button.
class _PunchCard extends StatelessWidget {
  const _PunchCard({required this.state, required this.data, required this.zone, required this.shift, required this.onShiftTap, required this.canPunch, required this.faceKnown, required this.onPunch, required this.onRetry});
  final TodayState state;
  final TodayData? data;
  final String zone;
  final String? shift;

  /// Opens the "Your shift" sheet; null when there is no shift to show.
  final VoidCallback? onShiftTap;
  final bool canPunch;
  final bool faceKnown;
  final void Function(String direction) onPunch;

  /// Re-reads today's punches and day row; offered only when both reads failed.
  final VoidCallback onRetry;

  /// Seconds worked today. While punched in it follows the punches (closed IN→OUT pairs plus the
  /// open one up to now) so the clock ticks; otherwise it is the server's `worked_minutes`.
  int _workedSeconds() {
    if (state.kind == TodayStateKind.punchedIn) {
      final today = data?.today ?? businessToday(zone);
      final punches = [for (final p in data?.punches ?? const <Punch>[]) if (dateInZone(p.punchTime, zone) == today) p]..sort((a, b) => a.punchTime.compareTo(b.punchTime));
      DateTime? open;
      var total = 0;
      for (final p in punches) {
        final t = DateTime.parse(p.punchTime);
        if (p.direction == 'IN') {
          open ??= t;
        } else if (open != null) {
          total += t.difference(open).inSeconds;
          open = null;
        }
      }
      if (open != null) total += DateTime.now().toUtc().difference(open.toUtc()).inSeconds.clamp(0, 86400 * 2);
      return total;
    }
    return state.showWorked ? (state.day?.workedMinutes ?? 0) * 60 : 0;
  }

  String? _since() {
    final today = data?.today ?? businessToday(zone);
    final ins = [for (final p in data?.punches ?? const <Punch>[]) if (p.direction == 'IN' && dateInZone(p.punchTime, zone) == today) p.punchTime]..sort();
    return ins.isEmpty ? null : formatClockTime(ins.first, zone, withZone: false);
  }

  @override
  Widget build(BuildContext context) {
    final kind = state.kind;
    final loading = kind == TodayStateKind.loading;

    final status = switch (kind) {
      TodayStateKind.punchedIn => 'Punched in${_since() == null ? '' : ' · Since ${_since()}'}',
      TodayStateKind.punchedOut => 'Punched out${state.lastPunch == null ? '' : ' · ${formatClockTime(state.lastPunch!.punchTime, zone, withZone: false)}'}',
      TodayStateKind.notPunchedIn || TodayStateKind.noData => 'Not punched in',
      TodayStateKind.onLeave => 'On leave today',
      TodayStateKind.notWorkingDay => 'Not a working day',
      TodayStateKind.loading => 'Checking today…',
      TodayStateKind.calculating => 'Updating your day…',
      _ => 'Status unavailable',
    };
    final dot = kind == TodayStateKind.punchedIn ? Sp.green : (kind == TodayStateKind.notPunchedIn || kind == TodayStateKind.noData || kind == TodayStateKind.calculating ? Sp.amber : Sp.slate400);

    final dir = state.likely == LikelyPunch.punchOut ? 'OUT' : 'IN';
    final other = dir == 'IN' ? 'OUT' : 'IN';

    final today = data?.today ?? businessToday(zone);
    final ins = [for (final p in data?.punches ?? const <Punch>[]) if (p.direction == 'IN' && dateInZone(p.punchTime, zone) == today) p.punchTime]..sort();
    final clockedIn = ins.isEmpty ? '—' : formatClockTime(ins.first, zone, withZone: false).toUpperCase();

    return SpCard(
      padding: const EdgeInsets.all(16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Builder(builder: (context) {
          final label = Row(mainAxisSize: MainAxisSize.min, children: [
            Container(width: 8, height: 8, decoration: BoxDecoration(color: dot, shape: BoxShape.circle)),
            const SizedBox(width: 8),
            const Flexible(child: Text("TODAY'S SHIFT", maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, letterSpacing: 0.6, color: Sp.slate500))),
          ]);
          final pill = shift == null
              ? null
              : Semantics(
                  button: onShiftTap != null,
                  hint: 'Shows your shift details',
                  child: InkWell(
                    borderRadius: BorderRadius.circular(999),
                    onTap: onShiftTap,
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                      decoration: BoxDecoration(color: const Color(0xFFF1F5F9), borderRadius: BorderRadius.circular(999)),
                      child: Text(shift!.toUpperCase(), maxLines: 1, softWrap: false, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF334155))),
                    ),
                  ),
                );
          // Large text: the label and the hours cannot share a line, so the hours drop below it
          // rather than being cut off.
          if (MediaQuery.textScalerOf(context).scale(12) > 15 || pill == null) {
            return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [label, if (pill != null) ...[const SizedBox(height: 6), FittedBox(fit: BoxFit.scaleDown, alignment: Alignment.centerLeft, child: pill)]]);
          }
          return Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [Flexible(child: label), const SizedBox(width: 8), pill]);
        }),
        if (kind == TodayStateKind.unavailable)
          Align(alignment: Alignment.centerLeft, child: TextButton.icon(onPressed: onRetry, icon: const Icon(Icons.refresh_rounded, size: 18), label: const Text('Try again'))),
        if (canPunch) ...[
          const SizedBox(height: 16),
          Consumer(builder: (context, ref, _) {
            final punch = ref.watch(punchControllerProvider);
            final busy = punch.plainBusy || punch.faceBusy;
            final enabled = faceKnown && !busy && !loading;
            final label = dir == 'IN' ? 'Mark Attendance' : 'Punch out';
            return Column(children: [
              SizedBox(
                width: double.infinity,
                height: 52,
                child: FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: Sp.primary, foregroundColor: Colors.white, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)), textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
                  onPressed: enabled ? () => onPunch(dir) : null,
                  icon: busy ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white)) : Icon(dir == 'IN' ? Icons.fingerprint : Icons.logout_rounded, size: 22),
                  label: Text(busy ? (punch.faceBusy ? 'Verifying…' : 'Recording punch…') : label),
                ),
              ),
              // The other direction stays one tap away: a forgotten punch-out must not leave Home
              // offering only the wrong one (audit MOB-UX-020).
              if (!loading)
                TextButton(
                  onPressed: enabled ? () => onPunch(other) : null,
                  child: Text('${punch.faceRequired && other == 'IN' ? 'Face punch' : 'Punch'} ${other == 'IN' ? 'in' : 'out'} instead', style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                ),
            ]);
          }),
        ],
        const SizedBox(height: 4),
        const Divider(height: 1, color: Color(0xFFF1F5F9)),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(child: SpStat(icon: Icons.login, label: 'Clocked-in', value: loading ? '--' : clockedIn)),
          const SizedBox(width: 12),
          Expanded(child: _Ticking(running: kind == TodayStateKind.punchedIn, builder: (_) {
            final secs = _workedSeconds();
            String two(int n) => n.toString().padLeft(2, '0');
            return SpStat(icon: Icons.timer_outlined, label: 'Working hours today', value: loading ? '--' : '${two(secs ~/ 3600)}h ${two(secs % 3600 ~/ 60)}m');
          })),
        ]),
        const SizedBox(height: 10),
        Text(status, style: const TextStyle(fontSize: 12, color: Sp.slate500, fontWeight: FontWeight.w500)),
      ]),
    );
  }
}

/// "Face Attendance Setup": shown until the employee's face is enrolled. Everything shown comes
/// from the server's own enrollment state. The button is there only while a window is open; once it
/// has closed, only HR can open another, so the card says to ask them. The capture still goes
/// through server-side liveness, consent and HR approval. Nothing here marks the employee enrolled.
class FaceSetupCard extends ConsumerStatefulWidget {
  const FaceSetupCard({super.key, required this.status, required this.onChanged});
  final FaceEnrollmentStatus status;
  final VoidCallback onChanged;

  @override
  ConsumerState<FaceSetupCard> createState() => FaceSetupCardState();
}

class FaceSetupCardState extends ConsumerState<FaceSetupCard> {
  bool _busy = false;

  Future<void> _start() async {
    final messenger = ScaffoldMessenger.of(context);
    setState(() => _busy = true);
    try {
      final submitted = await pushKeepingTheme<bool>(context, (_) => const FaceEnrollmentScreen());
      if (submitted == true) messenger.showSnackBar(const SnackBar(content: Text('Face submitted. HR will review it before face attendance is switched on.')));
    } catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(describeApiError(error))));
    } finally {
      if (mounted) setState(() => _busy = false);
      widget.onChanged();
    }
  }

  @override
  Widget build(BuildContext context) {
    final st = widget.status;
    final pending = st.isPendingApproval;
    final available = st.canEnroll;
    final rejected = st.profileStatus == 'REJECTED';
    final title = pending ? 'Face enrollment submitted' : 'Face Attendance Setup';
    final note = st.reviewNote?.trim();
    final hasNote = rejected && note != null && note.isNotEmpty;
    final rejectTip = rejected ? faceRejectTip(st.reviewReasonCode) : null;
    final expires = st.windowExpiresAt;
    final body = pending
        ? 'HR is reviewing your enrollment. Face attendance turns on once it is approved.'
        : st.outOfTries
            ? 'You have used all your tries for this enrollment. Ask HR to open it again.'
            : rejected
                ? 'Your last enrollment was not approved. ${available ? 'Please enroll again.' : 'Ask HR to open it again.'}${hasNote ? ' HR said:' : ''}'
                : available
                    ? (st.companyRequiresEnrollment
                        ? 'Your company requires face enrollment. Complete it to use face-based attendance.'
                        : 'Complete face enrollment to use face-based attendance.')
                    : (st.companyRequiresEnrollment
                        ? 'Your company requires face enrollment, but it is not open for you now. Ask HR to open it.'
                        : 'Face enrollment is not open for you now. Ask HR to open it.');
    return DdCard(
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Container(
          width: 40,
          height: 40,
          decoration: BoxDecoration(color: const Color(0xFFE8EEF9), borderRadius: BorderRadius.circular(12)),
          child: Icon(pending ? Icons.hourglass_top_rounded : Icons.face_retouching_natural, size: 21, color: Dd.navy),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(title, style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700, color: Dd.ink)),
            const SizedBox(height: 4),
            Text(body, style: const TextStyle(fontSize: 12, color: Dd.muted, height: 1.35)),
            if (hasNote) ...[
              const SizedBox(height: 6),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.fromLTRB(10, 6, 10, 6),
                decoration: const BoxDecoration(
                  color: Color(0xFFF4F6FA),
                  border: Border(left: BorderSide(color: Dd.navy, width: 3)),
                ),
                child: Text(note, style: const TextStyle(fontSize: 12.5, color: Dd.ink, fontStyle: FontStyle.italic, height: 1.35)),
              ),
            ],
            if (rejectTip != null) ...[
              const SizedBox(height: 6),
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Icon(Icons.lightbulb_outline_rounded, size: 15, color: Dd.navy),
                const SizedBox(width: 6),
                Expanded(child: Text('Tip: $rejectTip', style: const TextStyle(fontSize: 12, color: Dd.ink, height: 1.35))),
              ]),
            ],
            if (available && expires != null && expires.isAfter(DateTime.now())) ...[
              const SizedBox(height: 6),
              Row(children: [
                Icon(Icons.schedule_rounded, size: 14, color: enrollmentClosingSoon(expires) ? const Color(0xFFB45309) : Dd.muted),
                const SizedBox(width: 4),
                Expanded(
                  child: Text(
                    'Open until ${formatEnrollmentDeadline(expires)}',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: enrollmentClosingSoon(expires) ? const Color(0xFFB45309) : Dd.muted,
                    ),
                  ),
                ),
              ]),
            ],
            if (available) ...[
              const SizedBox(height: 10),
              // No fixed height: the label must fit whatever font size the phone uses.
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  style: FilledButton.styleFrom(
                    backgroundColor: Sp.primary,
                    minimumSize: const Size(0, 44),
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                  ),
                  onPressed: _busy ? null : _start,
                  child: _busy ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white)) : Text(rejected ? 'Enroll again' : 'Start Enrollment'),
                ),
              ),
            ],
          ]),
        ),
      ]),
    );
  }
}

/// "Waiting for your decision": shown to anyone who approves requests, above the employee's own
/// figures, so pending approvals are visible on the first screen (MOB-UX-001).
class _ApprovalsCard extends StatelessWidget {
  const _ApprovalsCard({required this.count, required this.onTap});
  final int count;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final label = count == 1 ? '1 request is waiting for your decision' : '$count requests are waiting for your decision';
    return Semantics(
      button: true,
      label: '$label. Open approvals.',
      excludeSemantics: true,
      child: Material(
        color: Dd.amberBg,
        borderRadius: BorderRadius.circular(16),
        child: InkWell(
          borderRadius: BorderRadius.circular(16),
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 56),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              child: Row(children: [
                const Icon(Icons.inbox_outlined, color: Dd.amberFg),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Text('Approvals', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: Dd.ink)),
                    const SizedBox(height: 2),
                    Text(label, style: const TextStyle(fontSize: 13, color: Dd.ink)),
                  ]),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(color: Dd.amberFg, borderRadius: BorderRadius.circular(12)),
                  child: Text('$count', style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: Colors.white)),
                ),
                const SizedBox(width: 4),
                const Icon(Icons.chevron_right_rounded, color: Dd.ink),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}

