import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/api_error.dart';
import '../../../core/auth/permissions.dart';
import '../../../core/forms/spec_form_screen.dart';
import '../../../core/providers.dart';
import '../../../core/requests/request_screens.dart';
import '../../../core/theme/employee_theme_scope.dart';
import '../../../core/format.dart';
import '../../../core/time.dart';
import '../../auth/state/auth_controller.dart';
import '../../leave/presentation/leave_application_detail_screen.dart';
import '../../profile/data/employee_repository.dart' show Employee;
import '../../profile/presentation/profile_screen.dart' show employeeRepositoryProvider;
import '../data/attendance_repository.dart';
import '../domain/day_explanation.dart';
import '../domain/day_timeline.dart';
import '../domain/pay_effect.dart';
import '../domain/roster_views.dart' show addDaysIso;
import '../domain/request_resources.dart';
import '../../../core/widgets/employee/attendance_history.dart';
import '../../../core/widgets/employee/employee_status_chip.dart';
import '../../../core/widgets/employee/layout.dart';
import '../../../core/widgets/employee/status_map.dart';
import 'attendance_summary.dart';
import 'mismatch_fixes.dart' show askKeepLeaveReason;
import 'raise_correction.dart';
import 'employee_attendance_profile_screen.dart';
import '../../../core/widgets/ui.dart';
import '../../../core/diagnostics/app_diagnostics.dart';
import '../domain/punch_change.dart';
import 'punch_change_form.dart';
import 'team_attendance_screen.dart' show openPunchOnBehalf;
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_widget.dart';

/// Mirrors `apps/web/src/app/app/attendance/[id]/page.tsx` — one computed attendance day:
/// who and which shift, previous/next day, the punch timeline (web `day-timeline.tsx`), schedule,
/// actuals and breaks, overtime and pay facts, the leave overlay, and the audit trail, with recompute
/// and keep-leave for HR, and the corrections raised for the day with a way to raise one (web
/// `components/attendance/day/day-regularization.tsx`). Every timestamp is shown in the zone the day was
/// computed in (TZ-07), never the device's.
class AttendanceDayDetailScreen extends ConsumerStatefulWidget {
  const AttendanceDayDetailScreen({super.key, required this.dayId, this.initial});

  final String dayId;

  /// Shown immediately while the full record loads.
  final AttendanceDay? initial;

  @override
  ConsumerState<AttendanceDayDetailScreen> createState() => _AttendanceDayDetailScreenState();
}

class _AttendanceDayDetailScreenState extends ConsumerState<AttendanceDayDetailScreen> {
  late String _dayId = widget.dayId;
  bool _loading = true;
  bool _busy = false;
  ApiError? _error;
  AttendanceDay? _day;
  List<LeaveDayProjection> _projections = const [];

  /// Correction requests for this employee and date; null = not loaded or not visible to the viewer.
  List<Map<String, dynamic>>? _corrections;

  // Context around the day, each best effort as on web: a piece that fails is simply not shown.
  List<Punch>? _punches;
  List<BreakEvent> _breakEvents = const [];
  Employee? _employee;
  String? _shiftName;
  String? _prevDayId;
  String? _nextDayId;

  AttendanceRepository get _repo => ref.read(attendanceRepositoryProvider);

  /// Re-checks a running shift, so a screen left open stops saying "in progress" once it is over.
  Timer? _tick;

  @override
  void dispose() {
    _tick?.cancel();
    super.dispose();
  }

  @override
  void initState() {
    super.initState();
    _tick = Timer.periodic(const Duration(seconds: 30), (_) {
      if (mounted && _day != null) setState(() {});
    });
    _day = widget.initial;
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final day = await _repo.getAttendanceDay(_dayId);
      var projections = const <LeaveDayProjection>[];
      try {
        projections = await _repo.listLeaveProjections(employeeId: day.employeeId, dateFrom: day.attendanceDate, dateTo: day.attendanceDate);
      } catch (e, s) {
        // Best effort — a caller without projection visibility just sees no overlay.
        AppDiagnostics.instance.recordHandled(e, s);
      }
      if (mounted) {
        setState(() {
          _day = day;
          _projections = projections;
        });
      }
      await Future.wait([_loadCorrections(day), _loadContext(day)]);
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  /// Best effort, as on web: a viewer who can't list requests just sees none.
  Future<void> _loadCorrections(AttendanceDay day) async {
    try {
      final env = await ref.read(apiClientProvider).getList<Map<String, dynamic>>(
        '/regularizations',
        query: PageQuery(perPage: 100),
        filters: {'employee_id': day.employeeId, 'date_from': day.attendanceDate, 'date_to': day.attendanceDate},
        parseItem: (d) => d as Map<String, dynamic>,
      );
      if (mounted) setState(() => _corrections = [for (final r in env.data) if (r['attendance_date'] == day.attendanceDate) r]);
    } catch (_) {
      if (mounted) setState(() => _corrections = null);
    }
  }

  Future<void> _loadContext(AttendanceDay day) async {
    Future<T?> quiet<T>(Future<T> Function() f) async {
      try {
        return await f();
      } catch (_) {
        return null;
      }
    }

    final shiftId = day.raw['shift_id'] as String?;
    final date = day.attendanceDate;
    final (punches, breaks, employee, shifts, neighbours) = await (
      quiet(() => _repo.listPunches(employeeId: day.employeeId, dateFrom: date, dateTo: addDaysIso(date, 1))),
      quiet(() => _repo.listBreakEvents(employeeId: day.employeeId, date: date)),
      quiet(() => ref.read(employeeRepositoryProvider).getEmployee(day.employeeId)),
      shiftId == null ? Future<List<Shift>?>.value(null) : quiet(_repo.listShifts),
      quiet(() => _repo.listAttendanceDays(employeeId: day.employeeId, dateFrom: addDaysIso(date, -1), dateTo: addDaysIso(date, 1))),
    ).wait;
    if (!mounted || day.id != _dayId) return;
    String? idOn(String d) => neighbours?.where((n) => n.attendanceDate == d).firstOrNull?.id;
    setState(() {
      _punches = punches ?? const [];
      _breakEvents = breaks ?? const [];
      _employee = employee;
      _shiftName = shifts?.where((s) => s.id == shiftId).firstOrNull?.name;
      _prevDayId = idOn(addDaysIso(date, -1));
      _nextDayId = idOn(addDaysIso(date, 1));
    });
  }

  /// Previous/next day for the same employee, opened in place as web's arrows do.
  void _goTo(String id) {
    setState(() {
      _dayId = id;
      _day = null;
      _projections = const [];
      _corrections = null;
      _punches = null;
      _breakEvents = const [];
      _prevDayId = null;
      _nextDayId = null;
    });
    _load();
  }

  List<Widget> _identityRow(AttendanceDay day) {
    final e = _employee;
    final permissions = ref.read(authControllerProvider).user?.permissions ?? const <String>[];
    final theme = Theme.of(context);
    final name = e == null ? null : (e.fullName.isEmpty ? e.employeeCode : e.fullName);
    final rest = [if (e != null && e.fullName.isNotEmpty) e.employeeCode, if (_shiftName != null) _shiftName!].join(' · ');
    return [
      Padding(
        padding: const EdgeInsets.fromLTRB(16, 8, 8, 0),
        child: Row(children: [
          Expanded(
            child: name == null
                ? const SizedBox.shrink()
                : InkWell(
                    // Web links the name to the employee's attendance profile, an HR page.
                    onTap: permissions.contains(attendanceViewAll) ? () => pushKeepingTheme<void>(context, (_) => EmployeeAttendanceProfileScreen(employeeId: day.employeeId, employeeLabel: name)) : null,
                    child: Text.rich(
                      TextSpan(children: [
                        TextSpan(text: name, style: theme.textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w600)),
                        if (rest.isNotEmpty) TextSpan(text: ' · $rest', style: theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
                      ]),
                    ),
                  ),
          ),
          IconButton(tooltip: 'Previous day', icon: const Icon(Icons.chevron_left_rounded), onPressed: _prevDayId == null ? null : () => _goTo(_prevDayId!)),
          IconButton(tooltip: 'Next day', icon: const Icon(Icons.chevron_right_rounded), onPressed: _nextDayId == null ? null : () => _goTo(_nextDayId!)),
        ]),
      ),
    ];
  }

  /// Web's "Punch timeline": punches and break events in order, with where each came from.
  List<Widget> _timelineSection(AttendanceDay day) {
    final punches = _punches;
    final theme = Theme.of(context);
    final items = punches == null ? null : buildTimeline(day, punches, _breakEvents, inProgress: isDayInProgress(day, DateTime.now()));
    (IconData, Color) look(TimelineKind k) => switch (k) {
          TimelineKind.punchIn => (Icons.login_rounded, statusColors(context, StatusKind.success).glyph),
          TimelineKind.punchOut => (Icons.logout_rounded, statusColors(context, StatusKind.info).glyph),
          TimelineKind.breakStart || TimelineKind.breakEnd => (Icons.coffee_outlined, statusColors(context, StatusKind.warning).glyph),
          TimelineKind.missingOut => (Icons.warning_amber_rounded, statusColors(context, StatusKind.danger).glyph),
        };
    return [
      const EmployeeSectionHeader('Punch timeline'),
      if (items == null || items.isEmpty)
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
          child: Text(items == null ? 'Loading punches…' : 'No punches or breaks recorded for this day.', style: theme.textTheme.bodySmall),
        )
      else
        EmployeeListGroup(children: [
          for (final item in items)
            ListTile(
              key: ValueKey(item.key),
              leading: Icon(look(item.kind).$1, color: look(item.kind).$2),
              title: Text(item.label, style: item.kind == TimelineKind.missingOut ? TextStyle(color: look(item.kind).$2, fontWeight: FontWeight.w600) : null),
              subtitle: item.source == null && item.site == null ? null : Text([item.site, item.source].nonNulls.join(' · ')),
              trailing: _timelineTrailing(day, item),
            ),
        ]),
      if (_canAddPunch(day))
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
          child: OutlinedButton.icon(key: const Key('day-add-punch'), onPressed: () => _addPunch(day), icon: const AppIconView(AppIcon.add), label: const Text('Add punch')),
        ),
    ];
  }

  /// Manual punches are for someone else's open day: the server refuses your own.
  bool _canAddPunch(AttendanceDay day) {
    final user = ref.read(authControllerProvider).user;
    return user != null && user.permissions.contains(attendancePunchOnBehalf) && user.employeeId != day.employeeId && !day.isLocked;
  }

  /// A recorded punch can be changed while no other correction is open. It needs the day's own
  /// punch list, which is what a change is matched against.
  bool _canChangePunches(AttendanceDay day) {
    final user = ref.read(authControllerProvider).user;
    return user != null &&
        user.permissions.contains(attendanceRegularizationRequestOnBehalf) &&
        user.employeeId != day.employeeId &&
        !day.isLocked &&
        ownedPunchIds(day) != null &&
        _corrections != null &&
        !_corrections!.any((r) => r['status'] == 'SUBMITTED');
  }

  Widget _timelineTrailing(AttendanceDay day, TimelineItem item) {
    final time = Text(item.time == null ? '—' : formatClockOnDay(item.time, day.timezone, day.attendanceDate));
    if (!_canChangePunches(day)) return time;
    final dayPunches = punchesForDay(_punches ?? const [], day);
    final punch = livePunches(dayPunches).where((p) => item.key == 'p-${p.id}').firstOrNull;
    if (punch == null) return time;
    return Row(mainAxisSize: MainAxisSize.min, children: [
      time,
      IconButton(key: Key('change-punch-${punch.id}'), tooltip: 'Change time', icon: const AppIconView(AppIcon.edit), onPressed: () => _changePunch(day, punch, dayPunches)),
    ]);
  }

  Future<void> _addPunch(AttendanceDay day) async {
    final zone = ref.read(authControllerProvider).user?.companyTimezone ?? 'Asia/Kolkata';
    final direction = day.actualFirstIn != null && day.actualLastOut == null ? 'OUT' : 'IN';
    if (await openPunchOnBehalf(context, ref, employeeId: day.employeeId, direction: direction, punchTime: suggestedPunchTime(day, direction, zone)) && mounted) {
      _toast('Punch recorded.');
      await _load();
    }
  }

  Future<void> _changePunch(AttendanceDay day, Punch punch, List<Punch> dayPunches) async {
    final outcome = await openPunchChange(context, ref, day: day, punch: punch, dayPunches: dayPunches);
    if (outcome == null || !mounted) return;
    _toast(outcome.message);
    await _load();
  }

  /// `SELF` on the viewer's own day, `ON_BEHALF` for someone else's, null when they can't raise one.
  /// Mirrors web's `requestMode`.
  String? _requestMode(AttendanceDay day) {
    final user = ref.read(authControllerProvider).user;
    final perms = user?.permissions ?? const <String>[];
    final own = user?.employeeId != null && user!.employeeId == day.employeeId;
    if (own) return perms.contains(attendanceRegularizationRequest) ? 'SELF' : null;
    // The API treats a request naming the caller's own employee as a self request.
    if (perms.contains(attendanceRegularizationRequestOnBehalf)) return 'ON_BEHALF';
    return null;
  }

  Future<void> _requestCorrection(AttendanceDay day, String mode) async {
    final client = ref.read(apiClientProvider);
    final user = ref.read(authControllerProvider).user;
    final zone = user?.companyTimezone ?? 'Asia/Kolkata';
    // The employee is fixed by the day, so the form never asks for one (web locks the field). The
    // likely type comes from the day's flags and the recorded punches are shown (MOB-UX-018).
    final saved = await openSpecForm(
      context,
      title: 'Attendance correction',
      spec: regularizationSpec(false),
      defaults: correctionDefaultsFor(day),
      intro: recordedPunchesNote(day, zone),
      submitLabel: 'Submit request',
      loadChoiceSet: () => loadCorrectionChoices(ref),
      onSubmit: (payload, _) async => client.post<Object?>(
        '/regularizations',
        body: buildRegularizationBody({...payload, if (mode == 'ON_BEHALF') 'employee_id': day.employeeId}, zone),
        parse: (_) => null,
      ),
    );
    if (saved && mounted) {
      _toast('Correction request submitted');
      await _loadCorrections(day);
    }
  }

  List<Widget> _correctionsSection(AttendanceDay day) {
    final list = _corrections ?? const <Map<String, dynamic>>[];
    final mode = _requestMode(day);
    if (list.isEmpty && mode == null) return const [];
    final open = list.any((r) => r['status'] == 'SUBMITTED');
    final r = day.raw;
    final needsCorrection = r['is_late'] == true ||
        r['is_early_out'] == true ||
        (!isDayInProgress(day, DateTime.now()) && (r['missing_punch'] == true || r['attendance_status'] == 'INCOMPLETE'));
    final theme = Theme.of(context);
    return [
      const EmployeeSectionHeader('Corrections'),
      if (list.isEmpty)
        Padding(padding: const EdgeInsets.fromLTRB(16, 0, 16, 8), child: Text('No correction has been requested for this day.', style: theme.textTheme.bodySmall))
      else
        EmployeeListGroup(children: [
          for (final c in list)
            ListTile(
              title: Text(regularizationTypeLabels[c['request_type']] ?? '${c['request_type']}'),
              subtitle: c['submitted_at'] == null ? null : Text('submitted ${relativeTime(c['submitted_at'] as String)}'),
              trailing: RequestStatusChip(status: '${c['status']}', labels: requestStatusLabels),
              onTap: () async {
                await pushKeepingTheme<void>(context, (_) => RequestDetailScreen(config: regularizationConfig, requestId: c['id'] as String, initial: c));
                await _loadCorrections(day);
              },
            ),
        ]),
      if (mode != null && !open)
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
          child: needsCorrection
              ? FilledButton(onPressed: () => _requestCorrection(day, mode), child: const Text('Request a correction'))
              : OutlinedButton(onPressed: () => _requestCorrection(day, mode), child: const Text('Request a correction')),
        ),
    ];
  }

  void _toast(String m) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(m)));

  Future<void> _recompute() async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Recompute this day?'),
        content: const Text('Recalculates the day from its punches, shift and policies.'),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.of(ctx).pop(true), child: const Text('Recompute')),
        ],
      ),
    );
    if (yes != true) return;
    setState(() => _busy = true);
    try {
      final day = await _repo.recomputeAttendanceDay(_dayId);
      if (mounted) setState(() => _day = day);
      _toast('Attendance day recomputed.');
    } catch (e) {
      _toast(e is ApiError ? describeApiError(e) : 'Something went wrong.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _keepLeave() async {
    final reason = await askKeepLeaveReason(context);
    if (reason == null) return;
    setState(() => _busy = true);
    try {
      final day = await _repo.keepLeaveOverPunches(_dayId, reason: reason);
      if (mounted) setState(() => _day = day);
      _toast('Leave kept.');
    } catch (e) {
      _toast(e is ApiError ? describeApiError(e) : 'Something went wrong.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  /// "Why this result" — the API's own explanation, shown as written. Nothing is derived here, so
  /// the web page and this screen always say the same thing. Drawn only when the API sent one.
  List<Widget> _explanationSection(Object? raw) {
    final e = DayExplanation.tryParse(raw);
    if (e == null) return const [];
    final text = Theme.of(context).textTheme;
    return [
      const EmployeeSectionHeader('Why this result'),
      Padding(
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 0),
        child: Text(e.reason, style: text.bodyMedium),
      ),
      if (e.actionLine != null)
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Icon(Icons.warning_amber_rounded, size: 18),
            const SizedBox(width: 8),
            Expanded(child: Text(e.actionLine!, style: text.bodyMedium)),
          ]),
        ),
      ..._facts('', [...e.facts, ('Pay', e.payLabel), if (e.overtimeLine != null) ('Overtime', e.overtimeLine!)]).skip(1),
    ];
  }

  /// Rows with no value are left out, and a section with none is not drawn at all.
  List<Widget> _facts(String title, List<(String, String)> rows, {String? footnote}) {
    final shown = [for (final r in rows) if (r.$2.isNotEmpty && r.$2 != '—') r];
    if (shown.isEmpty) return const [];
    return [
      EmployeeSectionHeader(title),
      EmployeeListGroup(children: [for (final r in shown) EmployeeFactRow(label: r.$1, value: r.$2)]),
      if (footnote != null) Padding(padding: const EdgeInsets.fromLTRB(16, 6, 16, 0), child: Text(footnote, style: Theme.of(context).textTheme.bodySmall)),
    ];
  }

  /// Approved leave on the date; each row opens its application, as web's "view application" link.
  List<Widget> _leaveOverlay() => [
        const EmployeeSectionHeader('Approved leave on this date'),
        EmployeeListGroup(children: [
          for (final p in _projections)
            ListTile(
              title: Text('${p.leaveTypeCode ?? 'Leave'} ${p.fraction}${p.half != null ? ' · ${p.half}' : ''}'),
              subtitle: Text('${p.isPaid ? 'Paid' : 'Unpaid'} · ${p.status}'),
              trailing: const Icon(Icons.chevron_right_rounded),
              onTap: () => pushKeepingTheme<void>(context, (_) => LeaveApplicationDetailScreen(applicationId: p.leaveApplicationId)),
            ),
        ]),
        Padding(padding: const EdgeInsets.fromLTRB(16, 6, 16, 0), child: Text('Shown for reference; Leave owns the balance and approval.', style: Theme.of(context).textTheme.bodySmall)),
      ];

  static String _nonZero(String minutes) => (minutes == '0h 0m') ? '—' : minutes;
  static String _fraction(String v) => (num.tryParse(v) == 0) ? '—' : v;
  static String _pretty(String v) => v == '—' ? v : humanize(v);

  @override
  Widget build(BuildContext context) {
    final permissions = ref.watch(authControllerProvider).user?.permissions ?? const <String>[];
    final canRecompute = permissions.contains(attendanceRecompute);
    final canSeeTechnical = canRecompute || permissions.contains(attendanceViewAll);
    final day = _day;

    Widget body;
    if (day == null && _loading) {
      body = const ListSkeleton();
    } else if (day == null) {
      body = StateMessage(icon: Icons.error_outline_rounded, tone: Tone.danger, title: "Couldn't load this day", message: _error?.status == 404 ? "This attendance day was not found, or you don't have access to it." : describeError(_error, 'Something went wrong.'), actionLabel: 'Try again', onAction: _load);
    } else {
      final r = day.raw;
      final tz = day.timezone;
      bool flag(String k) => r[k] == true;
      String s(String k) => (r[k] ?? '—').toString();
      String mins(String k) => formatMinutes(r[k] as int?);
      final inProgress = isDayInProgress(day, DateTime.now());
      final flags = <(String, StatusKind)>[
        if (flag('is_late')) ('Late', StatusKind.warning),
        if (flag('is_early_out')) ('Early departure', StatusKind.warning),
        if (flag('is_overtime')) ('Overtime', StatusKind.info),
        if (flag('is_regularized')) ('Regularized', StatusKind.neutral),
        if (flag('is_pending_approval')) ('Pending approval', StatusKind.warning),
        if (flag('worked_on_holiday')) ('Worked on holiday', StatusKind.info),
        if (flag('worked_on_weekly_off')) ('Worked on weekly off', StatusKind.info),
        if (flag('missing_punch') && !inProgress) ('Missing punch', StatusKind.danger),
        if (flag('work_on_leave_flagged') && r['work_on_leave_resolution'] == null) ('Worked on leave — needs HR decision', StatusKind.warning),
        if (flag('work_on_leave_flagged') && r['work_on_leave_resolution'] == 'KEEP_LEAVE') ('Leave kept by HR', StatusKind.neutral),
        if (flag('is_core_hours_breach')) ('Core hours breach', StatusKind.warning),
        if (flag('on_duty')) ('On duty', StatusKind.info),
        if (day.isLocked) ('Locked', StatusKind.neutral),
      ];
      final breaks = ((r['breaks'] as List?) ?? const []).cast<Map<String, dynamic>>();
      final canKeepLeave = canRecompute && flag('work_on_leave_flagged') && r['work_on_leave_resolution'] == null && !day.isLocked;
      final today = businessToday(tz);
      final label = historyStatusLabel(day, today: today);
      final provisional = day.attendanceDate == today && isNotCheckedIn(day) && !day.isLocked;
      final bucketStatus = statusForAttendanceBucket(attendanceBucketOf(day));
      // Today's ABSENT/INCOMPLETE row is the 09:30 sweep's placeholder, not a verdict.
      final headerStatus = provisional ? (kind: StatusKind.warning, label: label, glyph: glyphFor(StatusKind.warning)) : bucketStatus;
      // A worked-time figure only for a closed work period; an open or empty day says what is missing.
      final closed = day.actualFirstIn != null && day.actualLastOut != null && (day.workedMinutes ?? 0) > 0;
      final punchLine = [
        if (day.actualFirstIn != null) 'First in ${formatClockOnDay(day.actualFirstIn, tz, day.attendanceDate)}',
        if (day.actualLastOut != null) 'Last out ${formatClockOnDay(day.actualLastOut, tz, day.attendanceDate)}',
      ].join(' · ');
      final headerCaption = closed
          ? 'Worked · $punchLine'
          : (day.actualFirstIn != null ? (inProgress ? '$punchLine · shift in progress' : '$punchLine · no punch-out recorded') : (provisional ? null : 'No punches recorded'));
      body = RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.symmetric(vertical: 16),
          children: [
            EmployeeStatusHeader(
              status: headerStatus,
              title: formatDayDateFull(day.attendanceDate),
              subtitle: '$tz (${zoneLabel(tz)})',
              figure: closed ? formatMinutes(day.workedMinutes) : null,
              figureCaption: headerCaption,
            ),
            ..._identityRow(day),
            if (flags.isNotEmpty)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
                child: Wrap(spacing: 8, runSpacing: 6, children: [
                  for (final (text, kind) in flags) EmployeeStatusChip(status: (kind: kind, label: text, glyph: glyphFor(kind))),
                ]),
              ),
            if (canRecompute)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
                child: Wrap(spacing: 8, runSpacing: 8, children: [
                  OutlinedButton(onPressed: (_busy || day.isLocked) ? null : _recompute, child: const Text('Recompute')),
                  if (canKeepLeave) OutlinedButton(onPressed: _busy ? null : _keepLeave, child: const Text('Keep leave')),
                ]),
              ),
            ..._explanationSection(r['explanation']),
            ..._timelineSection(day),
            ..._facts('Schedule', [
              ('Calendar day type', _pretty(s('calendar_day_type'))),
              ('Holiday', s('holiday_name')),
              ('Shift', _shiftName ?? '—'),
              ('Scheduled', r['scheduled_start'] == null ? '—' : '${formatClockTime(r['scheduled_start'] as String?, tz, withZone: false)} – ${formatClockTime(r['scheduled_end'] as String?, tz, withZone: false)}'),
              ('Scheduled time', _nonZero(mins('scheduled_minutes'))),
            ]),
            ..._facts('Actual', [
              ('First in', formatClockOnDay(day.actualFirstIn, tz, day.attendanceDate)),
              ('Last out', day.actualLastOut == null && flag('missing_punch') && !inProgress ? 'Missing' : formatClockOnDay(day.actualLastOut, tz, day.attendanceDate)),
              ('Worked', closed ? mins('worked_minutes') : '—'),
              ('Late', _nonZero(mins('late_minutes'))),
              ('Early departure', _nonZero(mins('early_departure_minutes'))),
              ('Late classification', _pretty(s('late_classification'))),
              ('Early-departure classification', _pretty(s('early_departure_classification'))),
              ('Unpaid break', _nonZero(mins('unpaid_break_minutes'))),
              ('Paid break', _nonZero(mins('paid_break_minutes'))),
              ('Excess break', _nonZero(mins('excess_break_minutes'))),
              for (final b in breaks)
                (
                  'Break',
                  '${formatClockTime(b['break_start'] as String?, tz, withZone: false)} – ${formatClockTime(b['break_end'] as String?, tz, withZone: false)} · ${formatMinutes(b['minutes'] as int?)}${b['is_paid'] == true ? ' · paid' : ''}${b['is_excess'] == true ? ' · excess' : ''}',
                ),
            ]),
            ..._facts('Overtime and pay', [
              ('Overtime detected', _nonZero(mins('ot_minutes_detected'))),
              ('Overtime approved', _nonZero(mins('ot_minutes_approved'))),
              ('OT classification', _pretty(s('ot_classification'))),
              ('Comp-off earned', _nonZero(mins('comp_off_minutes_earned'))),
              // The pay effect in words for everyone; the raw fractions stay in the HR details below.
              ('Pay', payEffectLabel(r) ?? '—'),
              if (flag('work_on_leave_flagged')) ('Work-on-leave decision', _pretty(s('work_on_leave_resolution'))),
            ]),
            ..._correctionsSection(day),
            if (_projections.isNotEmpty) ..._leaveOverlay(),
            // Version ids, raw fractions and timestamps are for HR and support, not the employee.
            if (canSeeTechnical)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 24, 16, 0),
              child: EmployeeCalculationDetails(
                rows: [
                  ('Paid day fraction', _fraction(s('paid_day_fraction'))),
                  ('Leave fraction', _fraction(s('leave_fraction'))),
                  ('Weekly-off fraction', _fraction(s('weekly_off_fraction'))),
                  ('Unpaid off fraction', _fraction(s('unpaid_off_fraction'))),
                  ('LOP fraction', _fraction(s('lop_fraction'))),
                  ('Calculation version', s('calculation_version')),
                  ('Calculated at', formatDateTime(r['calculated_at'] as String?, tz)),
                  ('Shift version', s('shift_version_id')),
                  ('Attendance policy version', s('attendance_policy_version_id')),
                  ('Overtime policy version', s('overtime_policy_version_id')),
                  ('Regularization policy version', s('regularization_policy_version_id')),
                  ('Locked at', day.isLocked ? formatDateTime(r['locked_at'] as String?, tz) : '—'),
                ],
              ),
            ),
          ],
        ),
      );
    }
    return Scaffold(appBar: AppBar(title: const Text('Attendance day')), body: body);
  }
}
