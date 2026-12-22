import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../../core/api/api_error.dart';
import '../../../../core/auth/permissions.dart';
import '../../../../core/diagnostics/app_diagnostics.dart';
import '../../../../core/forms/choice_sources.dart';
import '../../../../core/forms/form_spec.dart';
import '../../../../core/icons/app_icon.dart';
import '../../../../core/icons/app_icon_widget.dart';
import '../../../../core/providers.dart';
import '../../../../core/time.dart';
import '../../../auth/state/auth_controller.dart';
import '../../../employees/domain/employee_directory.dart';
import '../../../profile/data/employee_repository.dart';
import '../../../profile/presentation/profile_screen.dart' show employeeRepositoryProvider;
import '../../data/roster_repository.dart';
import '../../data/schedule_repository.dart';
import '../../domain/roster_views.dart';
import '../../domain/weekly_schedule.dart' show SwapRequest;
import '../roster_view_switcher.dart';
import 'add_to_roster_flow.dart';
import 'edit_entry_sheet.dart';
import 'person_month_view.dart';
import 'publish_confirmation_sheet.dart';
import 'roster_filter_sheet.dart';
import 'roster_swap_requests_screen.dart';
import 'roster_tokens.dart';

/// Manager Shift Roster home screen: Schedule | Coverage tabs, attention strip, day strip,
/// collapsible shift groups, filter sheet, 4-step Add to Roster, Publish, and Swap Requests.
class RosterHomeScreen extends ConsumerStatefulWidget {
  const RosterHomeScreen({super.key, this.showCoverage = false});

  /// Open on the Coverage tab instead of Schedule.
  final bool showCoverage;

  /// What the screen reads: rosters and their shifts (ATTENDANCE.VIEW) and the people it groups
  /// (`GET /employees` checks EMPLOYEE.VIEW_ALL). Changing anything also needs ROSTER_MANAGE.
  static const requiredPermissions = [attendanceView, employeeViewAll];

  @override
  ConsumerState<RosterHomeScreen> createState() => _RosterHomeScreenState();
}

class _RosterHomeScreenState extends ConsumerState<RosterHomeScreen> with SingleTickerProviderStateMixin {
  late final TabController _tabs = TabController(length: 2, vsync: this, initialIndex: widget.showCoverage ? 1 : 0);
  late String _today;
  late String _weekStart;
  late String _selectedDate;

  bool _loading = true;
  ApiError? _error;

  List<RosterEntry> _entries = const [];
  List<RosterShift> _shifts = const [];
  List<Employee> _employees = const [];
  Map<String, DirectoryRow> _details = const {};
  List<Choice> _branches = const [];
  List<Choice> _departments = const [];
  List<SwapRequest> _pendingSwaps = const [];

  RosterFilterState _filter = const RosterFilterState();
  final Set<String> _collapsedGroups = {};

  @override
  void initState() {
    super.initState();
    final zone = ref.read(authControllerProvider).user?.companyTimezone ?? 'Asia/Kolkata';
    _today = businessToday(zone);
    _weekStart = mondayOfIso(_today);
    _selectedDate = _today;
    _loadLookups();
    _load();
  }

  @override
  void dispose() {
    _tabs.dispose();
    super.dispose();
  }

  List<String> get _permissions => ref.read(authControllerProvider).user?.permissions ?? const <String>[];
  bool get _canManage => _permissions.contains(attendanceRosterManage);

  List<String> get _weekDates => [for (var i = 0; i < 7; i++) addDaysIso(_weekStart, i)];

  Map<String, RosterShift> get _shiftsById => {for (final s in _shifts) s.id: s};

  Future<void> _loadLookups() async {
    try {
      final set = await loadChoicesTolerant(ref.read(apiClientProvider), optional: const ['branches', 'departments']);
      if (!mounted) return;
      setState(() {
        _branches = set.choices['branches'] ?? const [];
        _departments = set.choices['departments'] ?? const [];
      });
    } catch (e, s) {
      AppDiagnostics.instance.recordHandled(e, s);
    }
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final weekEnd = addDaysIso(_weekStart, 6);
    final rosterRepo = ref.read(rosterRepositoryProvider);
    final scheduleRepo = ref.read(scheduleRepositoryProvider);
    final empRepo = ref.read(employeeRepositoryProvider);

    try {
      final results = await Future.wait([
        rosterRepo.listEntries(_weekStart, weekEnd),
        rosterRepo.listRosterShifts(_permissions, weekStart: _weekStart),
        rosterRepo.listBoardEmployees(),
      ]);
      final entryRes = results[0] as ({List<RosterEntry> entries, int total});
      final shifts = results[1] as List<RosterShift>;
      final empRes = results[2] as ({List<Employee> rows, bool more});

      // Best-effort secondary lookups: directory details and pending swaps.
      Map<String, DirectoryRow> details = const {};
      if (empRes.rows.isNotEmpty) {
        try {
          details = await empRepo.directoryRows([for (final e in empRes.rows) e.id]);
        } catch (e, s) {
          AppDiagnostics.instance.recordHandled(e, s);
        }
      }
      List<SwapRequest> swaps = const [];
      try {
        swaps = await scheduleRepo.listSwaps(status: 'PENDING');
      } catch (e, s) {
        AppDiagnostics.instance.recordHandled(e, s);
      }

      if (!mounted) return;
      setState(() {
        _entries = entryRes.entries;
        _shifts = shifts;
        _employees = empRes.rows;
        _details = details;
        _pendingSwaps = [for (final s in swaps) if (s.isPending) s];
      });
    } catch (e) {
      if (mounted) {
        setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Could not load roster.'));
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _shiftWeek(int deltaDays) {
    final nextMonday = addDaysIso(_weekStart, deltaDays);
    setState(() {
      _weekStart = nextMonday;
      _selectedDate = nextMonday == mondayOfIso(_today) ? _today : nextMonday;
    });
    _load();
  }

  bool _matchesEmployeeFilter(Employee e, RosterFilterState f, Map<String, RosterEntry> dayEntries) {
    final q = f.query.trim().toLowerCase();
    if (q.isNotEmpty && !e.fullName.toLowerCase().contains(q) && !e.employeeCode.toLowerCase().contains(q)) {
      return false;
    }
    final detail = _details[e.id];
    if (f.branchId.isNotEmpty) {
      final branchName = _branches.where((b) => b.value == f.branchId).map((b) => b.label).firstOrNull;
      if (branchName != null && detail?.branch != branchName && e.raw['branch_id'] != f.branchId) return false;
    }
    if (f.departmentId.isNotEmpty) {
      final deptName = _departments.where((d) => d.value == f.departmentId).map((d) => d.label).firstOrNull;
      if (deptName != null && detail?.department != deptName && e.raw['department_id'] != f.departmentId) return false;
    }
    final entry = dayEntries[e.id];
    if (f.shiftIds.isNotEmpty) {
      if (entry == null || entry.isWeekOff || !f.shiftIds.contains(entry.shiftId)) return false;
    }
    switch (f.visibility) {
      case RosterVisibility.everyone:
        return true;
      case RosterVisibility.onlyRostered:
        return entry != null;
      case RosterVisibility.onlyDrafts:
        return entry != null && entry.isDraft;
    }
  }

  Map<String, RosterEntry> _entriesForDate(String date) => {
        for (final e in _entries)
          if (e.date == date) e.employeeId: e,
      };

  List<({RosterShift shift, String date, int assigned, int min})> _understaffedCells() {
    final gaps = <({RosterShift shift, String date, int assigned, int min})>[];
    for (final d in _weekDates) {
      for (final s in _shifts) {
        final min = s.minStaff;
        if (min == null || min <= 0) continue;
        final assigned = _entries.where((e) => e.date == d && !e.isWeekOff && e.shiftId == s.id).length;
        if (assigned < min) {
          gaps.add((shift: s, date: d, assigned: assigned, min: min));
        }
      }
    }
    return gaps;
  }

  Future<void> _openFilter() async {
    final dayMap = _entriesForDate(_selectedDate);
    final next = await showModalBottomSheet<RosterFilterState>(
      context: context,
      isScrollControlled: true,
      backgroundColor: RColors.surface,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (_) => RosterFilterSheet(
        initial: _filter,
        branches: _branches,
        departments: _departments,
        shifts: _shifts,
        countMatches: (f) => _employees.where((e) => _matchesEmployeeFilter(e, f, dayMap)).length,
      ),
    );
    if (next != null) setState(() => _filter = next);
  }

  Future<void> _openSwaps() async {
    // Deciding a swap needs ROSTER_MANAGE. Anyone else gets the shared list, where they can still
    // answer a swap they are part of, instead of Approve buttons the API would refuse.
    if (!_canManage) {
      await context.push('/app/shift-swaps');
      return;
    }
    final mutated = await Navigator.of(context).push<bool>(
      MaterialPageRoute(builder: (_) => const RosterSwapRequestsScreen()),
    );
    if (mutated == true && mounted) {
      await _load();
    } else if (mounted) {
      // Refresh swap count even if only viewed.
      try {
        final swaps = await ref.read(scheduleRepositoryProvider).listSwaps(status: 'PENDING');
        if (mounted) setState(() => _pendingSwaps = [for (final s in swaps) if (s.isPending) s]);
      } catch (e, s) {
        // The count keeps its last value; the swap screen itself reports its own errors.
        AppDiagnostics.instance.recordHandled(e, s);
      }
    }
  }

  Future<void> _openPublishAll() async {
    final drafts = [for (final e in _entries) if (e.isDraft) e];
    if (drafts.isEmpty) return;
    final gaps = _understaffedCells();
    final gapLabels = [for (final g in gaps) '${formatRosterDay(g.date)} ${g.shift.name}'];
    final ok = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: RColors.surface,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (_) => PublishConfirmationSheet(
        drafts: drafts,
        shiftsById: _shiftsById,
        weekRangeLabel: formatRosterWeekRange(_weekStart),
        understaffedSummary: gapLabels,
        onConfirm: () => ref.read(rosterRepositoryProvider).publishEntries(drafts),
      ),
    );
    if (ok == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Published ${drafts.length} ${drafts.length == 1 ? 'draft' : 'drafts'} to Live.')),
      );
      await _load();
    }
  }

  Future<void> _openAddToRoster({String? initialDate, String? initialShiftId}) async {
    final repo = ref.read(rosterRepositoryProvider);
    final saved = await Navigator.of(context).push<bool>(
      MaterialPageRoute(
        fullscreenDialog: true,
        builder: (_) => AddToRosterFlow(
          employees: _employees,
          details: _details,
          departments: _departments,
          shifts: _shifts,
          existingEntries: _entries,
          initialWeekStart: _weekStart,
          initialDate: initialDate ?? _selectedDate,
          initialShiftId: initialShiftId,
          onCommit: ({
            required employeeIds,
            required dates,
            required kind,
            shiftId,
            required skipExisting,
            required publishImmediately,
          }) async {
            final byKey = {for (final e in _entries) (e.employeeId, e.date): e};
            for (final empId in employeeIds) {
              for (final d in dates) {
                final existing = byKey[(empId, d)];
                if (skipExisting && existing != null) continue;
                await repo.saveEntry(
                  employeeId: empId,
                  date: d,
                  existing: existing,
                  shiftId: shiftId,
                  isWeekOff: kind == RosterEntryKind.weekOff,
                  isHolidayWorking: kind == RosterEntryKind.holidayDuty,
                  publish: publishImmediately,
                );
              }
            }
          },
        ),
      ),
    );
    if (saved == true && mounted) {
      await _load();
    }
  }

  Future<void> _openEditEntry(Employee employee, RosterEntry? existing) async {
    if (!_canManage) {
      await _openPersonMonth(employee);
      return;
    }
    final repo = ref.read(rosterRepositoryProvider);
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: RColors.surface,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (_) => EditEntrySheet(
        employee: employee,
        date: _selectedDate,
        existing: existing,
        shifts: _shifts,
        onSave: ({required kind, shiftId}) async {
          await repo.saveEntry(
            employeeId: employee.id,
            date: _selectedDate,
            existing: existing,
            shiftId: shiftId,
            isWeekOff: kind == RosterEntryKind.weekOff,
            isHolidayWorking: kind == RosterEntryKind.holidayDuty,
            publish: false,
          );
        },
        onDelete: () async {
          if (existing != null) await repo.deleteEntry(existing);
        },
        onViewMonth: () => _openPersonMonth(employee),
      ),
    );
    if (saved == true && mounted) {
      await _load();
    }
  }

  Future<void> _openPersonMonth(Employee employee) async {
    final initial = DateTime.tryParse('${_selectedDate}T00:00:00Z') ?? DateTime.now().toUtc();
    final changed = await Navigator.of(context).push<bool>(
      MaterialPageRoute(
        builder: (_) => PersonMonthView(
          employee: employee,
          shifts: _shifts,
          initialMonth: initial,
          canManage: _canManage,
        ),
      ),
    );
    if (changed == true && mounted) await _load();
  }

  Future<void> _showCoverageInfo() async {
    await showModalBottomSheet<void>(
      context: context,
      backgroundColor: RColors.surface,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (ctx) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              const Expanded(child: Text('How coverage works', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: RColors.textPrimary))),
              IconButton(
                onPressed: () => Navigator.of(ctx).pop(),
                constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                icon: const AppIconView(AppIcon.close, color: RColors.textSecondary),
              ),
            ]),
            const SizedBox(height: 8),
            const Text(
              'Coverage measures the percentage of shift-day slots in this week that meet their minimum required headcount. Both Draft and Live assignments count toward staffing.',
              style: TextStyle(fontSize: 14, color: RColors.textSecondary, height: 1.5),
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              height: 48,
              child: FilledButton(
                onPressed: () => Navigator.of(ctx).pop(),
                style: FilledButton.styleFrom(backgroundColor: RColors.primary, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12))),
                child: const Text('Got it'),
              ),
            ),
          ]),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final swapCount = _pendingSwaps.length;
    final filterCount = _filter.activeCount;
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
        title: const Text('Roster', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
        actions: [
          PopupMenuButton<RosterView>(
            tooltip: 'Other roster views',
            icon: const AppIconView(AppIcon.shiftRosters, color: RColors.textPrimary),
            // Replaces this screen, as the switcher on those views does, so Back leaves the roster.
            onSelected: (v) => context.pushReplacement(v.route),
            itemBuilder: (_) => [
              for (final v in rosterViewsFor(_permissions))
                if (v != RosterView.coverage) PopupMenuItem(value: v, child: Text(v.label)),
            ],
          ),
          IconButton(
            tooltip: 'Shift swap requests',
            constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
            onPressed: _openSwaps,
            icon: Badge(
              isLabelVisible: swapCount > 0,
              backgroundColor: RColors.primary,
              label: Text('$swapCount', style: tabularStyle),
              child: const AppIconView(AppIcon.shiftSwaps, color: RColors.textPrimary),
            ),
          ),
          IconButton(
            tooltip: 'Filter roster',
            constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
            onPressed: _openFilter,
            icon: Badge(
              isLabelVisible: filterCount > 0,
              backgroundColor: RColors.primary,
              label: Text('$filterCount', style: tabularStyle),
              child: const AppIconView(AppIcon.filter, color: RColors.textPrimary),
            ),
          ),
        ],
        bottom: TabBar(
          controller: _tabs,
          labelColor: RColors.primary,
          unselectedLabelColor: RColors.textSecondary,
          indicatorColor: RColors.primary,
          indicatorWeight: 2.5,
          labelStyle: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
          tabs: const [Tab(text: 'Schedule'), Tab(text: 'Coverage')],
        ),
      ),
      floatingActionButton: _canManage && !_loading && _error == null
          ? FloatingActionButton.extended(
              onPressed: () => _openAddToRoster(),
              backgroundColor: RColors.primary,
              foregroundColor: Colors.white,
              elevation: 2,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
              icon: const AppIconView(AppIcon.add, color: Colors.white),
              label: const Text('Add to roster', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
            )
          : null,
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? _StateCard(
                  title: "Couldn't load roster",
                  message: describeApiError(_error!),
                  actionLabel: 'Retry',
                  onAction: _load,
                )
              : TabBarView(
                  controller: _tabs,
                  children: [
                    _buildScheduleTab(),
                    _buildCoverageTab(),
                  ],
                ),
    );
  }

  Widget _buildScheduleTab() {
    final drafts = [for (final e in _entries) if (e.isDraft) e];
    final gaps = _understaffedCells();
    final dayEntries = _entriesForDate(_selectedDate);
    final filteredEmployees = [for (final e in _employees) if (_matchesEmployeeFilter(e, _filter, dayEntries)) e];
    final swapEmployeeIds = {
      for (final s in _pendingSwaps)
        if (s.swapDate == _selectedDate) ...[s.requester.employeeId, s.counterpart.employeeId],
    };

    // Group employees by shift -> week off -> not rostered.
    final byShift = <String, List<Employee>>{};
    final weekOff = <Employee>[];
    final notRostered = <Employee>[];
    for (final emp in filteredEmployees) {
      final entry = dayEntries[emp.id];
      if (entry == null) {
        notRostered.add(emp);
      } else if (entry.isWeekOff) {
        weekOff.add(emp);
      } else if (entry.shiftId != null) {
        (byShift[entry.shiftId!] ??= []).add(emp);
      } else {
        notRostered.add(emp);
      }
    }

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 96),
        children: [
          if (drafts.isNotEmpty || gaps.isNotEmpty || _pendingSwaps.isNotEmpty) ...[
            RosterCard(
              padding: const EdgeInsets.all(12),
              child: Wrap(
                spacing: 8,
                runSpacing: 8,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  if (drafts.isNotEmpty) ...[
                    Text(
                      '${drafts.length} ${drafts.length == 1 ? 'draft' : 'drafts'}',
                      style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary, fontFeatures: [FontFeature.tabularFigures()]),
                    ),
                    if (_canManage)
                      SizedBox(
                        height: 36,
                        child: FilledButton(
                          onPressed: _openPublishAll,
                          style: FilledButton.styleFrom(
                            backgroundColor: RColors.primary,
                            padding: const EdgeInsets.symmetric(horizontal: 12),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                          ),
                          child: const Text('Publish all', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                        ),
                      ),
                  ],
                  if (gaps.isNotEmpty)
                    InkWell(
                      borderRadius: BorderRadius.circular(8),
                      onTap: () => _tabs.animateTo(1),
                      child: RosterStatusBadge(kind: RosterChipKind.understaffed, label: '${gaps.length} understaffed'),
                    ),
                  if (_pendingSwaps.isNotEmpty)
                    InkWell(
                      borderRadius: BorderRadius.circular(8),
                      onTap: _openSwaps,
                      child: RosterStatusBadge(kind: RosterChipKind.swapPending, label: '${_pendingSwaps.length} ${_pendingSwaps.length == 1 ? 'swap' : 'swaps'}'),
                    ),
                ],
              ),
            ),
            const SizedBox(height: 12),
          ],
          _WeekNavigator(
            weekStart: _weekStart,
            onPrev: () => _shiftWeek(-7),
            onNext: () => _shiftWeek(7),
          ),
          const SizedBox(height: 8),
          _DayStrip(
            dates: _weekDates,
            selected: _selectedDate,
            today: _today,
            entries: _entries,
            onSelect: (d) => setState(() => _selectedDate = d),
          ),
          const SizedBox(height: 14),
          if (_entries.isEmpty && !_filter.isActive)
            _StateCard(
              title: 'No shifts planned this week',
              message: 'Add people to shifts, week offs, or holiday duty to build the schedule.',
              actionLabel: _canManage ? 'Add to roster' : null,
              onAction: _canManage ? () => _openAddToRoster() : null,
            )
          else if (filteredEmployees.isEmpty)
            _StateCard(
              title: 'No matching people',
              message: 'Try clearing or adjusting your active filters.',
              actionLabel: 'Clear all filters',
              onAction: () => setState(() => _filter = const RosterFilterState()),
            )
          else ...[
            for (final shift in _shifts)
              _ShiftGroupSection(
                groupKey: shift.id,
                collapsed: _collapsedGroups.contains(shift.id),
                onToggle: () => setState(() {
                  _collapsedGroups.contains(shift.id) ? _collapsedGroups.remove(shift.id) : _collapsedGroups.add(shift.id);
                }),
                header: RosterShiftBadge(shift: shift),
                assignedCount: (byShift[shift.id] ?? const []).length,
                minStaff: shift.minStaff,
                employees: byShift[shift.id] ?? const [],
                dayEntries: dayEntries,
                details: _details,
                swapEmployeeIds: swapEmployeeIds,
                onTapEmployee: (emp) => _openEditEntry(emp, dayEntries[emp.id]),
                onTapPersonMonth: _openPersonMonth,
              ),
            if (weekOff.isNotEmpty)
              _ShiftGroupSection(
                groupKey: '__week_off__',
                collapsed: _collapsedGroups.contains('__week_off__'),
                onToggle: () => setState(() {
                  _collapsedGroups.contains('__week_off__') ? _collapsedGroups.remove('__week_off__') : _collapsedGroups.add('__week_off__');
                }),
                header: const RosterShiftBadge(isWeekOff: true),
                assignedCount: weekOff.length,
                employees: weekOff,
                dayEntries: dayEntries,
                details: _details,
                swapEmployeeIds: swapEmployeeIds,
                onTapEmployee: (emp) => _openEditEntry(emp, dayEntries[emp.id]),
                onTapPersonMonth: _openPersonMonth,
              ),
            if (notRostered.isNotEmpty && _filter.visibility == RosterVisibility.everyone)
              _ShiftGroupSection(
                groupKey: '__not_rostered__',
                collapsed: _collapsedGroups.contains('__not_rostered__'),
                onToggle: () => setState(() {
                  _collapsedGroups.contains('__not_rostered__') ? _collapsedGroups.remove('__not_rostered__') : _collapsedGroups.add('__not_rostered__');
                }),
                header: const RosterShiftBadge(),
                assignedCount: notRostered.length,
                employees: notRostered,
                dayEntries: dayEntries,
                details: _details,
                swapEmployeeIds: swapEmployeeIds,
                onTapEmployee: (emp) => _openEditEntry(emp, null),
                onTapPersonMonth: _openPersonMonth,
              ),
          ],
        ],
      ),
    );
  }

  Widget _buildCoverageTab() {
    final days = _weekDates;
    var targetCells = 0;
    var metCells = 0;
    for (final s in _shifts) {
      final min = s.minStaff;
      if (min == null || min <= 0) continue;
      for (final d in days) {
        targetCells++;
        final count = _entries.where((e) => e.date == d && !e.isWeekOff && e.shiftId == s.id).length;
        if (count >= min) metCells++;
      }
    }
    final pct = targetCells == 0 ? 100 : ((metCells / targetCells) * 100).round();
    final gaps = _understaffedCells();

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 96),
        children: [
          _WeekNavigator(
            weekStart: _weekStart,
            onPrev: () => _shiftWeek(-7),
            onNext: () => _shiftWeek(7),
          ),
          const SizedBox(height: 12),
          RosterCard(
            padding: const EdgeInsets.all(16),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Expanded(
                  child: Row(crossAxisAlignment: CrossAxisAlignment.baseline, textBaseline: TextBaseline.alphabetic, children: [
                    Text('$pct%', style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w700, color: RColors.textPrimary, fontFeatures: [FontFeature.tabularFigures()])),
                    const SizedBox(width: 8),
                    const Expanded(child: Text('Shifts fully staffed this week', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: RColors.textSecondary))),
                  ]),
                ),
                IconButton(
                  tooltip: 'How coverage works',
                  constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                  icon: const AppIconView(AppIcon.info, color: RColors.textSecondary),
                  onPressed: _showCoverageInfo,
                ),
              ]),
              const SizedBox(height: 10),
              ClipRRect(
                borderRadius: BorderRadius.circular(999),
                child: LinearProgressIndicator(
                  value: (pct / 100).clamp(0.0, 1.0),
                  minHeight: 8,
                  backgroundColor: RColors.surfaceContainer,
                  valueColor: const AlwaysStoppedAnimation(RColors.primary),
                ),
              ),
              const SizedBox(height: 8),
              Text(
                gaps.isEmpty
                    ? 'All shift days meet their minimum staffing.'
                    : '${gaps.length} shift ${gaps.length == 1 ? 'day is' : 'days are'} below minimum staffing.',
                style: const TextStyle(fontSize: 13, color: RColors.textSecondary, fontFeatures: [FontFeature.tabularFigures()]),
              ),
            ]),
          ),
          const SizedBox(height: 14),
          RosterCard(
            padding: const EdgeInsets.all(14),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Row(children: [
                Text('Week map', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
                SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Tap a cell to view day',
                    textAlign: TextAlign.end,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(fontSize: 12, color: RColors.textSecondary),
                  ),
                ),
              ]),
              const SizedBox(height: 12),
              Row(children: [
                const SizedBox(width: 86, child: Text('Shift', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: RColors.textSecondary))),
                for (final d in days)
                  Expanded(
                    child: Builder(builder: (context) {
                      final parsed = DateTime.parse('${d}T00:00:00Z');
                      final isSel = d == _selectedDate;
                      return Container(
                        padding: const EdgeInsets.symmetric(vertical: 4),
                        decoration: isSel
                            ? BoxDecoration(
                                color: RColors.surfaceDim,
                                borderRadius: BorderRadius.circular(8),
                                border: Border.all(color: RColors.primary, width: 1.5),
                              )
                            : null,
                        child: Column(children: [
                          Text(
                            gridDayHeading(d).weekday.substring(0, 1),
                            textAlign: TextAlign.center,
                            style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: isSel ? RColors.primary : RColors.textSecondary),
                          ),
                          Text(
                            '${parsed.day}',
                            textAlign: TextAlign.center,
                            style: TextStyle(fontSize: 12, fontWeight: isSel ? FontWeight.w700 : FontWeight.w500, color: isSel ? RColors.primary : RColors.textSecondary, fontFeatures: const [FontFeature.tabularFigures()]),
                          ),
                        ]),
                      );
                    }),
                  ),
              ]),
              const Divider(height: 16, color: RColors.borderSubtle),
              for (final s in _shifts) ...[
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 5),
                  child: Row(children: [
                    SizedBox(
                      width: 86,
                      child: Align(
                        alignment: Alignment.centerLeft,
                        child: RosterShiftBadge(shift: s, compact: true),
                      ),
                    ),
                    for (final d in days)
                      Expanded(
                        child: Builder(builder: (context) {
                          final count = _entries.where((e) => e.date == d && !e.isWeekOff && e.shiftId == s.id).length;
                          final min = s.minStaff;
                          final under = min != null && min > 0 && count < min;
                          final ok = !under && count > 0;
                          final isSel = d == _selectedDate;
                          return Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 2),
                            child: InkWell(
                              borderRadius: BorderRadius.circular(8),
                              onTap: () {
                                setState(() => _selectedDate = d);
                                _tabs.animateTo(0);
                              },
                              child: Container(
                                height: 36,
                                alignment: Alignment.center,
                                decoration: BoxDecoration(
                                  color: under ? RColors.understaffedBg : (ok ? RColors.liveBg : RColors.surfaceContainer),
                                  borderRadius: BorderRadius.circular(8),
                                  border: isSel ? Border.all(color: RColors.primary, width: 1.5) : null,
                                ),
                                child: Text(
                                  '$count',
                                  textAlign: TextAlign.center,
                                  style: TextStyle(
                                    fontSize: 13,
                                    fontWeight: under ? FontWeight.w700 : FontWeight.w600,
                                    color: under ? RColors.understaffedFg : (ok ? RColors.liveFg : RColors.textSecondary),
                                    fontFeatures: const [FontFeature.tabularFigures()],
                                  ),
                                ),
                              ),
                            ),
                          );
                        }),
                      ),
                  ]),
                ),
              ],
              const Divider(height: 18, color: RColors.borderSubtle),
              const Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                _CoverageLegendDot(color: RColors.liveBg, label: 'Enough'),
                _CoverageLegendDot(color: RColors.understaffedBg, label: 'Short'),
                _CoverageLegendDot(color: RColors.surfaceContainer, label: 'Nobody'),
              ]),
            ]),
          ),
          const SizedBox(height: 16),
          const Text('NEEDS ATTENTION', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, letterSpacing: 0.5, color: RColors.textSecondary)),
          const SizedBox(height: 8),
          if (gaps.isEmpty)
            const RosterCard(child: Text('All shifts meet their minimum staffing for this week.', style: TextStyle(fontSize: 14, color: RColors.textSecondary)))
          else
            for (final g in gaps)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: RosterCard(
                  child: Row(children: [
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        RosterShiftBadge(shift: g.shift),
                        const SizedBox(height: 6),
                        Wrap(spacing: 8, crossAxisAlignment: WrapCrossAlignment.center, children: [
                          Text(formatRosterDay(g.date), style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                          RosterStatusBadge(kind: RosterChipKind.understaffed, label: 'Needs ${g.min - g.assigned}'),
                        ]),
                      ]),
                    ),
                    const SizedBox(width: 8),
                    SizedBox(
                      height: 48,
                      child: TextButton(
                        onPressed: () {
                          setState(() => _selectedDate = g.date);
                          _tabs.animateTo(0);
                        },
                        child: const Text('View', style: TextStyle(fontWeight: FontWeight.w600)),
                      ),
                    ),
                    if (_canManage)
                      SizedBox(
                        height: 48,
                        child: FilledButton(
                          onPressed: () => _openAddToRoster(initialDate: g.date, initialShiftId: g.shift.id),
                          style: FilledButton.styleFrom(
                            backgroundColor: RColors.primary,
                            padding: const EdgeInsets.symmetric(horizontal: 14),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                          ),
                          child: const Text('Fill shift', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                        ),
                      ),
                  ]),
                ),
              ),
        ],
      ),
    );
  }
}

class _WeekNavigator extends StatelessWidget {
  const _WeekNavigator({required this.weekStart, required this.onPrev, required this.onNext});
  final String weekStart;
  final VoidCallback onPrev;
  final VoidCallback onNext;

  @override
  Widget build(BuildContext context) => Row(children: [
        IconButton(
          tooltip: 'Previous week',
          constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
          icon: const AppIconView(AppIcon.chevronLeft, color: RColors.textSecondary),
          onPressed: onPrev,
        ),
        Expanded(
          child: Text(
            formatRosterWeekRange(weekStart),
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary, fontFeatures: [FontFeature.tabularFigures()]),
          ),
        ),
        IconButton(
          tooltip: 'Next week',
          constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
          icon: const AppIconView(AppIcon.chevronRight, color: RColors.textSecondary),
          onPressed: onNext,
        ),
      ]);
}

class _DayStrip extends StatelessWidget {
  const _DayStrip({required this.dates, required this.selected, required this.today, required this.entries, required this.onSelect});
  final List<String> dates;
  final String selected;
  final String today;
  final List<RosterEntry> entries;
  final ValueChanged<String> onSelect;

  @override
  Widget build(BuildContext context) => Row(children: [
        for (final d in dates)
          Expanded(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 2),
              child: Builder(builder: (context) {
                final isSelected = d == selected;
                final hasDraft = entries.any((e) => e.date == d && e.isDraft);
                final parsed = DateTime.parse('${d}T00:00:00Z');
                final wd = gridDayHeading(d).weekday;
                return InkWell(
                  borderRadius: BorderRadius.circular(12),
                  onTap: () => onSelect(d),
                  child: Container(
                    constraints: const BoxConstraints(minHeight: 56),
                    padding: const EdgeInsets.symmetric(vertical: 8),
                    decoration: BoxDecoration(
                      color: isSelected ? RColors.primary : RColors.surface,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: isSelected ? RColors.primary : (d == today ? RColors.primary.withValues(alpha: 0.4) : RColors.border)),
                    ),
                    child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                      Text(wd, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: isSelected ? Colors.white70 : RColors.textSecondary)),
                      const SizedBox(height: 2),
                      Text('${parsed.day}', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: isSelected ? Colors.white : RColors.textPrimary, fontFeatures: const [FontFeature.tabularFigures()])),
                      const SizedBox(height: 3),
                      Container(
                        width: 5,
                        height: 5,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: hasDraft ? (isSelected ? Colors.white : RColors.draftBorder) : Colors.transparent,
                        ),
                      ),
                    ]),
                  ),
                );
              }),
            ),
          ),
      ]);
}

class _ShiftGroupSection extends StatelessWidget {
  const _ShiftGroupSection({
    required this.groupKey,
    required this.collapsed,
    required this.onToggle,
    required this.header,
    required this.assignedCount,
    this.minStaff,
    required this.employees,
    required this.dayEntries,
    required this.details,
    required this.swapEmployeeIds,
    required this.onTapEmployee,
    required this.onTapPersonMonth,
  });

  final String groupKey;
  final bool collapsed;
  final VoidCallback onToggle;
  final Widget header;
  final int assignedCount;
  final int? minStaff;
  final List<Employee> employees;
  final Map<String, RosterEntry> dayEntries;
  final Map<String, DirectoryRow> details;
  final Set<String> swapEmployeeIds;
  final ValueChanged<Employee> onTapEmployee;
  final ValueChanged<Employee> onTapPersonMonth;

  @override
  Widget build(BuildContext context) {
    final understaffed = minStaff != null && minStaff! > 0 && assignedCount < minStaff!;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: RosterCard(
        padding: EdgeInsets.zero,
        child: Column(children: [
          InkWell(
            onTap: onToggle,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 52),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                child: Row(children: [
                  Expanded(child: Wrap(spacing: 8, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
                    header,
                    if (understaffed) RosterStatusBadge(kind: RosterChipKind.understaffed, label: 'Needs ${minStaff! - assignedCount}'),
                  ])),
                  const SizedBox(width: 8),
                  Text(
                    minStaff != null && minStaff! > 0 ? '$assignedCount/$minStaff' : '$assignedCount',
                    style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: RColors.textSecondary, fontFeatures: [FontFeature.tabularFigures()]),
                  ),
                  const SizedBox(width: 6),
                  AppIconView(collapsed ? AppIcon.expandMore : AppIcon.expandLess, color: RColors.textSecondary),
                ]),
              ),
            ),
          ),
          if (!collapsed) ...[
            if (employees.isEmpty)
              const Padding(
                padding: EdgeInsets.fromLTRB(14, 0, 14, 14),
                child: Text('No one assigned.', style: TextStyle(fontSize: 13, color: RColors.textSecondary)),
              )
            else
              for (var i = 0; i < employees.length; i++) ...[
                const Divider(height: 1, color: RColors.borderSubtle),
                _PersonRow(
                  employee: employees[i],
                  detail: details[employees[i].id],
                  entry: dayEntries[employees[i].id],
                  hasSwap: swapEmployeeIds.contains(employees[i].id),
                  onTap: () => onTapEmployee(employees[i]),
                  onTapAvatar: () => onTapPersonMonth(employees[i]),
                ),
              ],
          ],
        ]),
      ),
    );
  }
}

class _PersonRow extends StatelessWidget {
  const _PersonRow({
    required this.employee,
    required this.detail,
    required this.entry,
    required this.hasSwap,
    required this.onTap,
    required this.onTapAvatar,
  });

  final Employee employee;
  final DirectoryRow? detail;
  final RosterEntry? entry;
  final bool hasSwap;
  final VoidCallback onTap;
  final VoidCallback onTapAvatar;

  @override
  Widget build(BuildContext context) {
    final name = employee.fullName.isEmpty ? employee.employeeCode : employee.fullName;
    final sub = [employee.employeeCode, detail?.department].whereType<String>().where((s) => s.isNotEmpty).join(' · ');
    return InkWell(
      onTap: onTap,
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 56),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          child: Row(children: [
            InkWell(
              borderRadius: BorderRadius.circular(999),
              onTap: onTapAvatar,
              child: Container(
                width: 36,
                height: 36,
                alignment: Alignment.center,
                decoration: const BoxDecoration(color: RColors.primarySoft, shape: BoxShape.circle),
                child: Text(
                  name.isEmpty ? '?' : name.trim().split(RegExp(r'\s+')).map((w) => w[0]).take(2).join().toUpperCase(),
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: RColors.primary),
                ),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(name, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: RColors.textPrimary)),
                if (sub.isNotEmpty) Text(sub, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12, color: RColors.textSecondary)),
              ]),
            ),
            const SizedBox(width: 8),
            Wrap(spacing: 6, children: [
              if (hasSwap) const RosterStatusBadge(kind: RosterChipKind.swapPending),
              if (entry?.isHolidayWorking == true) const RosterStatusBadge(kind: RosterChipKind.holidayDuty),
              if (entry != null) RosterStatusBadge(kind: entry!.isDraft ? RosterChipKind.draft : RosterChipKind.live),
            ]),
          ]),
        ),
      ),
    );
  }
}

class _CoverageLegendDot extends StatelessWidget {
  const _CoverageLegendDot({required this.color, required this.label});
  final Color color;
  final String label;

  @override
  Widget build(BuildContext context) => Row(mainAxisSize: MainAxisSize.min, children: [
        Container(width: 10, height: 10, decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(3))),
        const SizedBox(width: 6),
        Text(label, style: const TextStyle(fontSize: 12, color: RColors.textSecondary)),
      ]);
}

class _StateCard extends StatelessWidget {
  const _StateCard({required this.title, required this.message, this.actionLabel, this.onAction});
  final String title;
  final String message;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) => Center(
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 32, horizontal: 8),
          child: RosterCard(
            padding: const EdgeInsets.all(20),
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              Text(title, textAlign: TextAlign.center, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: RColors.textPrimary)),
              const SizedBox(height: 6),
              Text(message, textAlign: TextAlign.center, style: const TextStyle(fontSize: 14, color: RColors.textSecondary)),
              if (actionLabel != null && onAction != null) ...[
                const SizedBox(height: 16),
                SizedBox(
                  height: 48,
                  child: FilledButton(
                    onPressed: onAction,
                    style: FilledButton.styleFrom(backgroundColor: RColors.primary, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12))),
                    child: Text(actionLabel!, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                  ),
                ),
              ],
            ]),
          ),
        ),
      );
}
