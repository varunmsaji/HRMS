import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/time.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/widgets/ui.dart';
import '../../auth/state/auth_controller.dart';
import '../data/schedule_repository.dart';
import '../domain/employee_calendar.dart';

/// The signed-in employee's own read-only calendar — mirrors `apps/web/src/app/app/me/calendar`.
/// The server works out who the employee is from the session. A phone cell is too small for the
/// web's text, so each day shows a glyph and tapping it opens the words.
class MyCalendarScreen extends ConsumerStatefulWidget {
  const MyCalendarScreen({super.key, this.now});

  /// Overrides the clock (tests, so "today" and the opening month are fixed). Null = now.
  final DateTime? now;

  @override
  ConsumerState<MyCalendarScreen> createState() => _MyCalendarScreenState();
}

class _MyCalendarScreenState extends ConsumerState<MyCalendarScreen> {
  late final String _today;
  late String _month;
  EmployeeCalendar? _calendar;
  bool _loading = true;
  ApiError? _error;
  int _request = 0;
  String _view = 'month';
  late String _selected;

  bool get _hasEmployee =>
      ref.read(authControllerProvider).user?.employeeId != null;

  @override
  void initState() {
    super.initState();
    final zone =
        ref.read(authControllerProvider).user?.companyTimezone ??
        'Asia/Kolkata';
    _today = businessToday(zone, now: widget.now);
    _month = _today.substring(0, 7);
    _selected = _today;
    if (_hasEmployee) _load();
  }

  /// A slower answer for a month the user has left never overwrites the current one.
  Future<void> _load() async {
    final mine = ++_request;
    setState(() {
      _loading = true;
      _error = null;
      _calendar = null;
    });
    final range = monthGridRange(_month);
    try {
      final calendar = await ref
          .read(scheduleRepositoryProvider)
          .getMyCalendar(from: range.from, to: range.to);
      if (mounted && mine == _request) setState(() => _calendar = calendar);
    } catch (e) {
      if (mounted && mine == _request) {
        setState(
          () =>
              _error =
                  e is ApiError
                      ? e
                      : ApiError(
                        status: 0,
                        code: 'UNKNOWN_ERROR',
                        message: 'Something went wrong.',
                      ),
        );
      }
    } finally {
      if (mounted && mine == _request) setState(() => _loading = false);
    }
  }

  void _goTo(String month) {
    setState(() {
      _month = month;
      _selected = month == _today.substring(0, 7) ? _today : '$month-01';
    });
    _load();
  }

  static const _months = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December',
  ];
  static const _dayNames = [
    'Sunday',
    'Monday',
    'Tuesday',
    'Wednesday',
    'Thursday',
    'Friday',
    'Saturday',
  ];
  static const _mon = [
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

  static String _long(DateTime d) =>
      '${_dayNames[d.weekday % 7]}, ${_mon[d.month - 1]} ${d.day}, ${d.year}';
  static String _short(DateTime d) =>
      '${_dayNames[d.weekday % 7].substring(0, 3)}, ${_mon[d.month - 1]} ${d.day}';

  @override
  Widget build(BuildContext context) {
    final parts = _month.split('-').map(int.parse).toList();
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: const Text('My calendar', style: TextStyle(fontSize: 18)),
        actions: [
          MediaQuery.withClampedTextScaling(
            maxScaleFactor: 1.15,
            child: Container(
              margin: const EdgeInsets.only(right: 12),
              decoration: BoxDecoration(
                color: const Color(0xFFF1F5F9),
                borderRadius: BorderRadius.circular(8),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  IconButton(
                    visualDensity: VisualDensity.compact,
                    tooltip: 'Previous month',
                    onPressed: () => _goTo(shiftMonthKey(_month, -1)),
                    icon: const Icon(Icons.chevron_left, size: 18),
                  ),
                  Text(
                    '${_months[parts[1] - 1]} ${parts[0]}',
                    style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: Color(0xFF1E293B),
                    ),
                  ),
                  IconButton(
                    visualDensity: VisualDensity.compact,
                    tooltip: 'Next month',
                    onPressed: () => _goTo(shiftMonthKey(_month, 1)),
                    icon: const Icon(Icons.chevron_right, size: 18),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
      body:
          !_hasEmployee
              ? const StateMessage(
                icon: Icons.calendar_month_outlined,
                title: 'No employee record',
                message:
                    'Your account is not linked to an employee record, so there is no personal calendar to show.',
              )
              : RefreshIndicator(
                onRefresh: _load,
                child: ListView(
                  physics: const AlwaysScrollableScrollPhysics(),
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
                  children: [
                    Container(
                      padding: const EdgeInsets.all(4),
                      decoration: BoxDecoration(
                        color: const Color(0xB3E2E8F0),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Row(
                        children: [
                          for (final (key, label) in const [
                            ('month', 'Month'),
                            ('week', 'Week'),
                            ('list', 'List'),
                          ])
                            Expanded(
                              child: Semantics(
                                button: true,
                                selected: _view == key,
                                child: InkWell(
                                  borderRadius: BorderRadius.circular(6),
                                  onTap: () => setState(() => _view = key),
                                  child: Container(
                                    height: 40,
                                    alignment: Alignment.center,
                                    decoration: BoxDecoration(
                                      color:
                                          _view == key
                                              ? Sp.primary
                                              : Colors.transparent,
                                      borderRadius: BorderRadius.circular(6),
                                    ),
                                    child: Text(
                                      label,
                                      style: TextStyle(
                                        fontSize: 12,
                                        fontWeight:
                                            _view == key
                                                ? FontWeight.w600
                                                : FontWeight.w500,
                                        color:
                                            _view == key
                                                ? Colors.white
                                                : const Color(0xFF475569),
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
                    ..._content(context),
                  ],
                ),
              ),
    );
  }

  List<Widget> _content(BuildContext context) {
    if (_loading) {
      return const [
        Padding(
          padding: EdgeInsets.all(32),
          child: Center(child: CircularProgressIndicator(strokeWidth: 2.5)),
        ),
      ];
    }
    if (_error != null) {
      return [
        StateMessage(
          icon: Icons.error_outline_rounded,
          tone: Tone.danger,
          title: "Couldn't load your calendar",
          message:
              _error!.status == 403
                  ? "You don't have permission to see this calendar."
                  : describeApiError(_error!),
          actionLabel: 'Retry',
          onAction: _load,
        ),
      ];
    }
    final calendar = _calendar;
    if (calendar == null) return const [];
    if (calendar.configuration == 'INCOMPLETE') {
      return const [
        StateMessage(
          icon: Icons.calendar_month_outlined,
          title: 'Your work calendar is not set up yet',
          message:
              'No work calendar applies to you for this month. Please contact HR; until then, working days and holidays cannot be shown.',
        ),
      ];
    }
    final byDate = {for (final d in calendar.days) d.date: d};
    final summary = summariseCalendarMonth(calendar, _month);
    String plural(int n, String word) => '$n $word ${n == 1 ? 'day' : 'days'}';
    final selected = byDate[_selected];
    return [
      if (calendar.configuration == 'PARTIAL')
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: Text(
            'A work calendar applies to you only for part of this month. Dates marked as not set up have no calendar yet.',
            style: TextStyle(fontSize: 12, color: Colors.amber.shade900),
          ),
        ),
      if (_view == 'month')
        _monthCard(context, byDate)
      else if (_view == 'week')
        _weekCard(byDate)
      else
        _listCard(calendar),
      const SizedBox(height: 12),
      Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4),
        child: Text(
          '${plural(summary.working, 'working')} · ${summary.nonWorking} non-working · ${plural(summary.approvedLeave, 'approved leave')} · ${plural(summary.pendingLeave, 'pending leave')}',
          style: const TextStyle(fontSize: 12, color: Sp.slate500),
        ),
      ),
      if (!calendar.leaveIncluded)
        const Padding(
          padding: EdgeInsets.fromLTRB(4, 4, 4, 0),
          child: Text(
            'Leave is not shown for your account.',
            style: TextStyle(fontSize: 12, color: Sp.slate500),
          ),
        ),
      if (_month != _today.substring(0, 7))
        Align(
          alignment: Alignment.centerLeft,
          child: TextButton(
            onPressed: () => _goTo(_today.substring(0, 7)),
            child: const Text('This month'),
          ),
        ),
      const SizedBox(height: 12),
      _selectedCard(selected),
    ];
  }

  ({
    Color tile,
    Color text,
    Color dot,
    String badge,
    Color badgeBg,
    Color badgeFg,
  })
  _look(EmployeeCalendarDay? d) {
    if (d == null || d.kind == CalendarDayKind.notSetUp) {
      return (
        tile: Colors.white,
        text: Sp.slate400,
        dot: Colors.transparent,
        badge: 'Not set up',
        badgeBg: const Color(0xFFF1F5F9),
        badgeFg: const Color(0xFF64748B),
      );
    }
    if (d.kind == CalendarDayKind.holiday || d.kind == CalendarDayKind.shutdown) {
      return (
        tile: const Color(0xFFE2E8F0),
        text: const Color(0xFF1E293B),
        dot: const Color(0xFF475569),
        badge:
            d.kind == CalendarDayKind.shutdown ? 'Shutdown' : 'Public Holiday',
        badgeBg: const Color(0xFFE2E8F0),
        badgeFg: const Color(0xFF1E293B),
      );
    }
    if (d.leave.isNotEmpty) {
      return (
        tile: const Color(0xFFF3E8FF),
        text: const Color(0xFF6B21A8),
        dot: const Color(0xFF9333EA),
        badge: 'On Leave',
        badgeBg: const Color(0xFFF3E8FF),
        badgeFg: const Color(0xFF6B21A8),
      );
    }
    if (d.kind == CalendarDayKind.weeklyOff) {
      return (
        tile: const Color(0xFFF1F5F9),
        text: Sp.slate400,
        dot: const Color(0xFFCBD5E1),
        badge: 'Weekly Off',
        badgeBg: const Color(0xFFF1F5F9),
        badgeFg: const Color(0xFF475569),
      );
    }
    return (
      tile: const Color(0x99EFF6FF),
      text: const Color(0xFF1E293B),
      dot: const Color(0xFF3B82F6),
      badge:
          d.kind == CalendarDayKind.specialWorking
              ? 'Special Working Day'
              : 'Regular Shift',
      badgeBg: const Color(0xFFEFF6FF),
      badgeFg: Sp.primary,
    );
  }

  Widget _monthCard(
    BuildContext context,
    Map<String, EmployeeCalendarDay> byDate,
  ) {
    final parts = _month.split('-').map(int.parse).toList();
    final first = DateTime(parts[0], parts[1]);
    final daysInMonth = DateTime(parts[0], parts[1] + 1, 0).day;
    final leading = first.weekday % 7;
    final rows = ((leading + daysInMonth) / 7).ceil();
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: Sp.border),
      ),
      child: Column(
        children: [
          Row(
            children: [
              for (var i = 0; i < 7; i++)
                Expanded(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(vertical: 4),
                    child: Text(
                      const [
                        'Sun',
                        'Mon',
                        'Tue',
                        'Wed',
                        'Thu',
                        'Fri',
                        'Sat',
                      ][i],
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w600,
                        color: i == 0 || i == 6 ? Sp.slate400 : Sp.slate500,
                      ),
                    ),
                  ),
                ),
            ],
          ),
          for (var r = 0; r < rows; r++)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Row(
                children: [
                  for (var c = 0; c < 7; c++)
                    Expanded(
                      child: Padding(
                        padding: EdgeInsets.only(
                          left: c == 0 ? 0 : 2,
                          right: c == 6 ? 0 : 2,
                        ),
                        child: _cell(
                          context,
                          r * 7 + c - leading + 1,
                          daysInMonth,
                          byDate,
                        ),
                      ),
                    ),
                ],
              ),
            ),
          const SizedBox(height: 12),
          const Divider(height: 1, color: Sp.divider),
          const SizedBox(height: 10),
          Wrap(
            alignment: WrapAlignment.spaceBetween,
            runSpacing: 6,
            spacing: 10,
            children: [
              for (final (label, color) in const [
                ('Shift', Color(0xFF3B82F6)),
                ('Weekly off', Color(0xFFCBD5E1)),
                ('Holiday', Color(0xFF475569)),
                ('Leave', Color(0xFF9333EA)),
              ])
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 10,
                      height: 10,
                      decoration: BoxDecoration(
                        color: color,
                        shape: BoxShape.circle,
                      ),
                    ),
                    const SizedBox(width: 6),
                    Text(
                      label,
                      style: const TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w500,
                        color: Color(0xFF475569),
                      ),
                    ),
                  ],
                ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _cell(
    BuildContext context,
    int day,
    int daysInMonth,
    Map<String, EmployeeCalendarDay> byDate,
  ) {
    final h = 44 * MediaQuery.textScalerOf(context).scale(1).clamp(1.0, 2.0);
    if (day < 1 || day > daysInMonth) return SizedBox(height: h);
    final date = '$_month-${day.toString().padLeft(2, '0')}';
    final d = byDate[date];
    final isSel = date == _selected;
    final look = _look(d);
    final spoken = [
      formatLongIsoDate(date),
      d?.label ?? 'Not set up',
      if (d?.detail != null) d!.detail!,
      for (final l in d?.leave ?? const <EmployeeCalendarLeave>[]) l.label,
      if (date == _today) 'today',
    ].join(', ');
    return Semantics(
      label: spoken,
      button: true,
      selected: isSel,
      excludeSemantics: true,
      child: InkWell(
        borderRadius: BorderRadius.circular(8),
        onTap: () => setState(() => _selected = date),
        child: Container(
          height: h,
          decoration: BoxDecoration(
            color: isSel ? Sp.primary : look.tile,
            borderRadius: BorderRadius.circular(8),
            border:
                !isSel && date == _today
                    ? Border.all(color: Sp.primary, width: 1.5)
                    : null,
          ),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text(
                '$day',
                style: TextStyle(
                  fontSize: 12,
                  height: 1,
                  fontWeight: isSel ? FontWeight.w700 : FontWeight.w500,
                  color: isSel ? Colors.white : look.text,
                ),
              ),
              const SizedBox(height: 4),
              Container(
                width: 6,
                height: 6,
                decoration: BoxDecoration(
                  color: isSel ? Colors.white : look.dot,
                  shape: BoxShape.circle,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _weekCard(Map<String, EmployeeCalendarDay> byDate) {
    final sel = DateTime.parse(_selected);
    final start = DateTime(sel.year, sel.month, sel.day - (sel.weekday % 7));
    final days = [
      for (var i = 0; i < 7; i++)
        DateTime(start.year, start.month, start.day + i),
    ];
    String iso(DateTime d) =>
        '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: Sp.border),
      ),
      child: Column(
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                '${_mon[days.first.month - 1]} ${days.first.day} – ${_mon[days.last.month - 1]} ${days.last.day}, ${days.last.year}',
                style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: Color(0xFF334155),
                ),
              ),
              if (days.any((d) => iso(d) == _today))
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 2,
                  ),
                  decoration: BoxDecoration(
                    color: const Color(0xFFEFF6FF),
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: const Text(
                    'Current Week',
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w500,
                      color: Sp.primary,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 8),
          const Divider(height: 1, color: Sp.divider),
          const SizedBox(height: 8),
          for (final d in days)
            Builder(
              builder: (context) {
                final day = byDate[iso(d)];
                final isSel = iso(d) == _selected;
                final off =
                    day == null ||
                    day.kind == CalendarDayKind.weeklyOff ||
                    day.kind == CalendarDayKind.holiday ||
                    day.kind == CalendarDayKind.shutdown ||
                    day.kind == CalendarDayKind.notSetUp;
                final fg =
                    isSel
                        ? Colors.white
                        : (off ? const Color(0xFF64748B) : Sp.primary);
                return Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: InkWell(
                    borderRadius: BorderRadius.circular(6),
                    onTap: () => setState(() => _selected = iso(d)),
                    child: Container(
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color:
                            isSel
                                ? Sp.primary
                                : (off
                                    ? const Color(0xFFF8FAFC)
                                    : const Color(0x80EFF6FF)),
                        borderRadius: BorderRadius.circular(6),
                      ),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(
                            _short(d),
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight:
                                  isSel ? FontWeight.w600 : FontWeight.w500,
                              color:
                                  isSel
                                      ? Colors.white
                                      : (off
                                          ? const Color(0xFF475569)
                                          : const Color(0xFF1E293B)),
                            ),
                          ),
                          Flexible(
                            child: Text(
                              day?.leave.isNotEmpty == true
                                  ? 'Leave'
                                  : (day?.label ?? 'Not set up'),
                              textAlign: TextAlign.right,
                              style: TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w500,
                                color: fg,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                );
              },
            ),
        ],
      ),
    );
  }

  Widget _listCard(EmployeeCalendar calendar) {
    final events = [
      for (final d in calendar.days)
        if (d.date.startsWith(_month) &&
            (d.leave.isNotEmpty ||
                d.kind == CalendarDayKind.holiday ||
                d.kind == CalendarDayKind.shutdown ||
                d.kind == CalendarDayKind.specialWorking))
          d,
    ];
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: Sp.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                '${_months[int.parse(_month.substring(5)) - 1]} ${_month.substring(0, 4)} Events',
                style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: Color(0xFF334155),
                ),
              ),
              Text(
                '${events.length} ${events.length == 1 ? 'event' : 'events'}',
                style: const TextStyle(fontSize: 11, color: Sp.slate500),
              ),
            ],
          ),
          const SizedBox(height: 8),
          const Divider(height: 1, color: Sp.divider),
          const SizedBox(height: 8),
          if (events.isEmpty)
            const Padding(
              padding: EdgeInsets.all(8),
              child: Text(
                'No leave or holidays this month.',
                style: TextStyle(fontSize: 12, color: Sp.slate500),
              ),
            ),
          for (final d in events)
            Builder(
              builder: (context) {
                final look = _look(d);
                final isLeave = d.leave.isNotEmpty;
                return Container(
                  margin: const EdgeInsets.only(bottom: 8),
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color:
                        look.tile == Colors.white
                            ? const Color(0xFFF8FAFC)
                            : look.tile,
                    borderRadius: BorderRadius.circular(6),
                    border: Border.all(color: Sp.border),
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              _short(DateTime.parse(d.date)),
                              style: const TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: Sp.ink,
                              ),
                            ),
                            Text(
                              isLeave
                                  ? d.leave.map((l) => l.label).join(', ')
                                  : (d.holidayName ?? d.label),
                              style: const TextStyle(
                                fontSize: 11,
                                color: Color(0xFF475569),
                              ),
                            ),
                          ],
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 2,
                        ),
                        decoration: BoxDecoration(
                          color: look.dot,
                          borderRadius: BorderRadius.circular(999),
                        ),
                        child: Text(
                          isLeave
                              ? 'Leave'
                              : (d.kind == CalendarDayKind.holiday
                                  ? 'Holiday'
                                  : d.label),
                          style: const TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.w600,
                            color: Colors.white,
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              },
            ),
        ],
      ),
    );
  }

  Widget _selectedCard(EmployeeCalendarDay? d) {
    final look = _look(d);
    final date = DateTime.parse(_selected);
    Widget row(IconData icon, String label, String value) => Padding(
      padding: const EdgeInsets.only(top: 10),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 32,
            height: 32,
            decoration: BoxDecoration(
              color: const Color(0xFFF1F5F9),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Icon(icon, size: 18, color: const Color(0xFF475569)),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  label,
                  style: const TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w500,
                    color: Sp.slate500,
                  ),
                ),
                Text(
                  value,
                  style: const TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: Sp.ink,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: Sp.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'SELECTED DAY',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w600,
                        letterSpacing: 0.8,
                        color: Sp.slate400,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      _long(date),
                      style: const TextStyle(
                        fontSize: 14,
                        fontWeight: FontWeight.w700,
                        color: Sp.ink,
                      ),
                    ),
                  ],
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 4,
                ),
                decoration: BoxDecoration(
                  color: look.badgeBg,
                  borderRadius: BorderRadius.circular(999),
                ),
                child: Text(
                  look.badge,
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w600,
                    color: look.badgeFg,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          const Divider(height: 1, color: Sp.divider),
          row(Icons.schedule, 'Day type', d?.label ?? 'Not set up'),
          for (final l in d?.leave ?? const <EmployeeCalendarLeave>[])
            row(Icons.beach_access_outlined, 'Leave', l.label),
          row(
            Icons.celebration_outlined,
            'Holiday / Status',
            d?.detail ??
                (d?.kind == CalendarDayKind.holiday
                    ? (d?.holidayName ?? 'Holiday')
                    : 'Holiday: None'),
          ),
        ],
      ),
    );
  }
}
