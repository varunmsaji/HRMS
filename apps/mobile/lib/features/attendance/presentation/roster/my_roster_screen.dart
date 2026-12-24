import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/diagnostics/app_diagnostics.dart';
import '../../../../core/icons/app_icon.dart';
import '../../../../core/icons/app_icon_widget.dart';
import '../../../../core/providers.dart';
import '../../../../core/time.dart';
import '../../../auth/state/auth_controller.dart';
import '../../../home/state/home_providers.dart' show HomeWorkProfile;
import '../../data/roster_repository.dart';
import '../../data/schedule_repository.dart';
import '../../domain/employee_calendar.dart';
import '../../domain/roster_views.dart';
import '../shift_swaps_screen.dart' show RequestSwapSheet;
import 'roster_tokens.dart';

/// Employee read-only roster screen: shows only Live (PUBLISHED) entries, never Draft entries.
///
/// A day with no entry is not a day off: the employee's usual shift and calendar apply. So for today
/// the screen asks the server what those are, and says only what it was told.
class MyRosterScreen extends ConsumerStatefulWidget {
  const MyRosterScreen({super.key});

  @override
  ConsumerState<MyRosterScreen> createState() => _MyRosterScreenState();
}

class _MyRosterScreenState extends ConsumerState<MyRosterScreen> {
  late String _today;
  List<RosterEntry> _liveEntries = const [];
  Map<String, RosterShift> _shiftsById = const {};

  /// What applies today when the roster has nothing for it. Null when it could not be read.
  HomeWorkProfile? _workProfile;
  EmployeeCalendarDay? _calendarDay;
  bool _loading = true;
  ApiError? _error;

  @override
  void initState() {
    super.initState();
    final zone = ref.read(authControllerProvider).user?.companyTimezone ?? 'Asia/Kolkata';
    _today = businessToday(zone);
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final user = ref.read(authControllerProvider).user;
    final me = user?.employeeId;
    final repo = ref.read(rosterRepositoryProvider);
    final to = addDaysIso(_today, 13);
    try {
      final results = await Future.wait([repo.listEntries(_today, to), repo.listRosterShifts(user?.permissions ?? const [], weekStart: mondayOfIso(_today))]);
      if (!mounted) return;
      final res = results[0] as ({List<RosterEntry> entries, int total});
      final shifts = results[1] as List<RosterShift>;
      final live = [
        for (final e in res.entries)
          if (!e.isDraft && (me == null || e.employeeId == me)) e,
      ]..sort((a, b) => a.date.compareTo(b.date));
      HomeWorkProfile? profile;
      EmployeeCalendarDay? day;
      if (me != null && !live.any((e) => e.date == _today)) {
        (profile, day) = await (
          _quiet(() => ref.read(apiClientProvider).get('/employee-work-profile/me', parse: (d) => HomeWorkProfile.fromJson(d as Map<String, dynamic>))),
          _quiet(() async => (await ref.read(scheduleRepositoryProvider).getMyCalendar(from: _today, to: _today)).days.where((d) => d.date == _today).firstOrNull),
        ).wait;
        if (!mounted) return;
      }
      setState(() {
        _shiftsById = {for (final s in shifts) s.id: s};
        _liveEntries = live;
        _workProfile = profile;
        _calendarDay = day;
      });
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Could not load your roster.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  /// The roster itself has loaded, so a failure here only makes today's line less specific.
  Future<T?> _quiet<T>(Future<T?> Function() read) async {
    try {
      return await read();
    } catch (e, s) {
      AppDiagnostics.instance.recordHandled(e, s);
      return null;
    }
  }

  /// Today when the roster has no entry for it.
  Widget _unrosteredToday() {
    const note = TextStyle(fontSize: 14, color: RColors.textSecondary);
    const strong = TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary);
    final day = _calendarDay;
    final onLeave = day != null && day.leave.any((l) => l.isApproved && l.fraction >= 1);
    final dayOff = day != null &&
        switch (day.kind) {
          CalendarDayKind.holiday || CalendarDayKind.shutdown => true,
          CalendarDayKind.weeklyOff => day.weeklyOffFraction == null || day.weeklyOffFraction! >= 1,
          _ => false,
        };
    if (dayOff) return Text([day.label, if (day.detail != null) day.detail!].join(' · '), style: strong);
    if (onLeave) return const Text('Approved leave', style: strong);

    final profile = _workProfile;
    if (profile == null) return const Text("No roster entry for today. We couldn't load your usual shift.", style: note);
    if (profile.shiftName == null) return const Text('No roster entry for today, and no usual shift is assigned to you.', style: note);
    // Without a resolved calendar day we don't know whether today is a day off, so say so.
    final known = day != null && day.kind != CalendarDayKind.notSetUp;
    final partDay = day != null && (day.kind == CalendarDayKind.weeklyOff || day.leave.any((l) => l.isApproved));
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      RosterShiftBadge(shift: RosterShift(id: 'usual', name: profile.shiftName!, startTime: profile.shiftStart, endTime: profile.shiftEnd)),
      const SizedBox(height: 8),
      Text(
        !known
            ? 'This is your usual shift. It applies today unless today is a day off for you.'
            : partDay
                ? 'Your usual shift, with half the day off.'
                : 'Your usual shift. There is no roster change for today.',
        style: note,
      ),
    ]);
  }

  Future<void> _requestSwap() async {
    final sent = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const RequestSwapSheet(),
    );
    if (sent == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Swap requested. Your colleague needs to agree, then a manager approves.')),
      );
      _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final todayEntry = _liveEntries.where((e) => e.date == _today).firstOrNull;
    final upcoming = [for (final e in _liveEntries) if (e.date != _today) e];

    return Scaffold(
      backgroundColor: RColors.canvas,
      appBar: AppBar(
        backgroundColor: RColors.surface,
        surfaceTintColor: Colors.transparent,
        leading: IconButton(
          tooltip: 'Back',
          constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
          icon: const AppIconView(AppIcon.arrowBack, color: RColors.textPrimary),
          // Opened from a link, there is nothing to go back to.
          onPressed: () => context.canPop() ? context.pop() : context.go('/app/more'),
        ),
        title: const Text('My Roster', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
        bottom: const PreferredSize(preferredSize: Size.fromHeight(1), child: Divider(height: 1, color: RColors.border)),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(24),
                    child: RosterCard(
                      child: Column(mainAxisSize: MainAxisSize.min, children: [
                        Text(describeApiError(_error!), textAlign: TextAlign.center, style: const TextStyle(fontSize: 14, color: RColors.textSecondary)),
                        const SizedBox(height: 12),
                        SizedBox(height: 48, child: FilledButton(onPressed: _load, child: const Text('Retry'))),
                      ]),
                    ),
                  ),
                )
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      RosterCard(
                        padding: const EdgeInsets.all(16),
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Row(children: [
                            Expanded(
                              child: Text(
                                'TODAY · ${formatRosterDay(_today).toUpperCase()}',
                                style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 0.4, color: RColors.primary),
                              ),
                            ),
                            if (todayEntry != null) const RosterStatusBadge(kind: RosterChipKind.live),
                          ]),
                          const SizedBox(height: 12),
                          if (todayEntry == null)
                            _unrosteredToday()
                          else
                            RosterShiftBadge(
                              shift: todayEntry.shiftId == null ? null : _shiftsById[todayEntry.shiftId],
                              isWeekOff: todayEntry.isWeekOff,
                              isHolidayWorking: todayEntry.isHolidayWorking,
                            ),
                          const SizedBox(height: 14),
                          const Divider(height: 1, color: RColors.borderSubtle),
                          const SizedBox(height: 12),
                          Row(children: [
                            const Expanded(
                              child: Text("Can't make a shift?", style: TextStyle(fontSize: 13, color: RColors.textSecondary)),
                            ),
                            SizedBox(
                              height: 48,
                              child: OutlinedButton.icon(
                                onPressed: _requestSwap,
                                icon: const AppIconView(AppIcon.shiftSwaps, size: AppIconSize.smPlus, color: RColors.primary),
                                label: const Text('Request swap', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.primary)),
                                style: OutlinedButton.styleFrom(
                                  backgroundColor: RColors.primarySoft,
                                  side: const BorderSide(color: RColors.primary),
                                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                                ),
                              ),
                            ),
                          ]),
                        ]),
                      ),
                      const SizedBox(height: 20),
                      const Text('UPCOMING SCHEDULE', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, letterSpacing: 0.5, color: RColors.textSecondary)),
                      const SizedBox(height: 8),
                      if (upcoming.isEmpty)
                        const RosterCard(
                          child: Text('No roster entries published for the next 2 weeks.', style: TextStyle(fontSize: 14, color: RColors.textSecondary)),
                        )
                      else
                        for (final e in upcoming)
                          Padding(
                            padding: const EdgeInsets.only(bottom: 8),
                            child: RosterCard(
                              child: Row(children: [
                                Expanded(
                                  child: Text(formatRosterDay(e.date), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                                ),
                                RosterShiftBadge(
                                  shift: e.shiftId == null ? null : _shiftsById[e.shiftId],
                                  isWeekOff: e.isWeekOff,
                                  isHolidayWorking: e.isHolidayWorking,
                                ),
                              ]),
                            ),
                          ),
                      const SizedBox(height: 8),
                      const Text('Days not listed follow your usual shift and days off.', style: TextStyle(fontSize: 13, color: RColors.textSecondary)),
                    ],
                  ),
                ),
    );
  }
}
