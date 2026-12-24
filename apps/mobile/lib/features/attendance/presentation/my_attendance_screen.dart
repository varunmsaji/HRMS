import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/time.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/widgets/ui.dart';
import '../../auth/state/auth_controller.dart';
import '../data/attendance_repository.dart';
import 'attendance_summary.dart';

String _iso(DateTime d) => '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

/// The Stitch "My attendance" screen: a Sunday-first month grid coloured by each day's status, a
/// Present / Absent / Leave / Late summary with a legend, and the selected day's check-in,
/// check-out and hours. Everything comes from the signed-in employee's attendance day rows.
/// Punching lives on Home.
class MyAttendanceScreen extends ConsumerStatefulWidget {
  const MyAttendanceScreen({super.key});

  @override
  ConsumerState<MyAttendanceScreen> createState() => _MyAttendanceScreenState();
}

class _Look {
  const _Look(this.label, this.dot, this.tint, this.text, this.chipBg, this.chipFg);
  final String label;
  final Color dot;
  final Color tint;
  final Color text;
  final Color chipBg;
  final Color chipFg;
}

const _present = _Look('Present', Color(0xFF15803D), Color(0xB3F0FDF4), Color(0xFF166534), Color(0xFFF0FDF4), Color(0xFF15803D));
const _absent = _Look('Absent', Color(0xFFDC2626), Color(0xB3FEF2F2), Color(0xFFB91C1C), Color(0xFFFEF2F2), Color(0xFFDC2626));
const _leave = _Look('Leave', Color(0xFF9333EA), Color(0xB3FAF5FF), Color(0xFF6B21A8), Color(0xFFFAF5FF), Color(0xFF7E22CE));
const _holiday = _Look('Holiday', Color(0xFF64748B), Color(0xFFF1F5F9), Color(0xFF334155), Color(0xFFF1F5F9), Color(0xFF334155));
const _off = _Look('Weekly off', Color(0xFFCBD5E1), Colors.transparent, Color(0xFF94A3B8), Color(0xFFF1F5F9), Color(0xFF64748B));
const _half = _Look('Half-day', Color(0xFFD97706), Color(0xB3FFFBEB), Color(0xFF92400E), Color(0xFFFFFBEB), Color(0xFFB45309));

_Look _lookOf(AttendanceDay? d) {
  if (d == null) return _off;
  switch (attendanceBucketOf(d)) {
    case 'PRESENT':
    case 'REMOTE':
    case 'ON_DUTY':
      return _present;
    case 'HALF_DAY':
    case 'INCOMPLETE':
      return _half;
    case 'ABSENT':
    case 'CONFIG_ERROR':
      return _absent;
    case 'LEAVE':
      return _leave;
    case 'HOLIDAY':
      return _holiday;
    default:
      return _off;
  }
}

class _MyAttendanceScreenState extends ConsumerState<MyAttendanceScreen> {
  late DateTime _month;
  late String _today;
  late String _zone;
  String? _employeeId;
  int _selected = 0;
  bool _loading = true;
  String? _error;
  Map<int, AttendanceDay> _byDay = const {};

  @override
  void initState() {
    super.initState();
    final user = ref.read(authControllerProvider).user;
    _zone = user?.companyTimezone ?? 'Asia/Kolkata';
    _employeeId = user?.employeeId;
    _today = businessToday(_zone);
    final t = DateTime.parse(_today);
    _month = DateTime(t.year, t.month);
    _selected = t.day;
    _load();
  }

  Future<void> _load() async {
    final id = _employeeId;
    if (id == null) {
      setState(() => _loading = false);
      return;
    }
    setState(() {
      _loading = true;
      _error = null;
    });
    final last = DateTime(_month.year, _month.month + 1, 0);
    try {
      final days = await ref.read(attendanceRepositoryProvider).listAttendanceDays(employeeId: id, dateFrom: _iso(_month), dateTo: _iso(last));
      if (mounted) setState(() => _byDay = {for (final d in days) DateTime.parse(d.attendanceDate).day: d});
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? describeApiError(e) : 'Something went wrong.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _shift(int delta) {
    final next = DateTime(_month.year, _month.month + delta);
    final t = DateTime.parse(_today);
    if (next.isAfter(DateTime(t.year, t.month))) return;
    setState(() {
      _month = next;
      final isCurrent = next.year == t.year && next.month == t.month;
      _selected = isCurrent ? t.day : 1;
      _byDay = const {};
    });
    _load();
  }

  static const _months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  static const _days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  static const _mon = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  String _hm(int? minutes) {
    final m = minutes ?? 0;
    return '${(m ~/ 60).toString().padLeft(2, '0')}h ${(m % 60).toString().padLeft(2, '0')}m';
  }

  String _clock(String? iso) => iso == null ? '--:--' : formatClockTime(iso, _zone, withZone: false).toUpperCase();

  @override
  Widget build(BuildContext context) {
    final t = DateTime.parse(_today);
    final atCurrent = _month.year == t.year && _month.month == t.month;
    final daysInMonth = DateTime(_month.year, _month.month + 1, 0).day;
    final leading = DateTime(_month.year, _month.month, 1).weekday % 7; // Sunday-first

    var present = 0, absent = 0, leave = 0, late = 0;
    for (final d in _byDay.values) {
      final look = _lookOf(d);
      if (identical(look, _present)) present++;
      if (identical(look, _absent) && attendanceBucketOf(d) == 'ABSENT') absent++;
      if (identical(look, _leave)) leave++;
      if (isLateDay(d)) late++;
    }

    final selDay = _byDay[_selected];
    final selLook = _lookOf(selDay);
    final selDate = DateTime(_month.year, _month.month, _selected.clamp(1, daysInMonth));

    Widget body;
    if (_employeeId == null) {
      body = const StateMessage(icon: Icons.person_off_outlined, title: 'No employee record is linked to your account.');
    } else if (_error != null && _byDay.isEmpty) {
      body = StateMessage(icon: Icons.cloud_off_rounded, tone: Tone.danger, title: "Couldn't load attendance", message: _error, actionLabel: 'Try again', onAction: _load);
    } else {
      body = RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
          children: [
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(12), border: Border.all(color: Sp.border)),
              child: Column(children: [
                Row(children: [
                  for (var i = 0; i < 7; i++)
                    Expanded(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 4),
                        child: Text(const ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'][i], textAlign: TextAlign.center, style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: i == 0 || i == 6 ? Sp.slate400 : Sp.slate500)),
                      ),
                    ),
                ]),
                const SizedBox(height: 4),
                for (var row = 0; row < ((leading + daysInMonth) / 7).ceil(); row++)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: Row(children: [
                      for (var col = 0; col < 7; col++)
                        Expanded(
                          child: Padding(
                            padding: EdgeInsets.only(left: col == 0 ? 0 : 2, right: col == 6 ? 0 : 2),
                            child: _cell(row * 7 + col - leading + 1, daysInMonth),
                          ),
                        ),
                    ]),
                  ),
              ]),
            ),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(12), border: Border.all(color: Sp.border)),
              child: Column(children: [
                Padding(
                  padding: const EdgeInsets.only(bottom: 14),
                  child: Row(children: [
                    _figure('$present', 'Present', const Color(0xFF15803D)),
                    _figure('$absent', 'Absent', const Color(0xFFDC2626)),
                    _figure('$leave', 'Leave', const Color(0xFF7E22CE)),
                    _figure('$late', 'Late', const Color(0xFFB45309)),
                  ]),
                ),
                const Divider(height: 1, color: Sp.divider),
                const SizedBox(height: 12),
                Wrap(
                  alignment: WrapAlignment.spaceBetween,
                  runSpacing: 8,
                  spacing: 12,
                  children: [
                    for (final (label, color) in const [
                      ('Present', Color(0xFF15803D)),
                      ('Absent', Color(0xFFDC2626)),
                      ('Leave', Color(0xFF9333EA)),
                      ('Holiday', Color(0xFF64748B)),
                      ('Weekly off', Color(0xFFCBD5E1)),
                      ('Half-day', Color(0xFFD97706)),
                    ])
                      Row(mainAxisSize: MainAxisSize.min, children: [
                        Container(width: 8, height: 8, decoration: BoxDecoration(color: color, shape: BoxShape.circle)),
                        const SizedBox(width: 6),
                        Text(label, style: const TextStyle(fontSize: 11, color: Color(0xFF475569))),
                      ]),
                  ],
                ),
              ]),
            ),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(12), border: Border.all(color: Sp.border)),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      const Text('SELECTED DAY', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, letterSpacing: 0.8, color: Sp.slate400)),
                      const SizedBox(height: 2),
                      Text('${_days[selDate.weekday % 7]}, ${_mon[selDate.month - 1]} ${selDate.day}, ${selDate.year}', style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Sp.ink)),
                    ]),
                  ),
                  const SizedBox(width: 8),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(color: selLook.chipBg, borderRadius: BorderRadius.circular(999)),
                    child: Row(mainAxisSize: MainAxisSize.min, children: [
                      Container(width: 6, height: 6, decoration: BoxDecoration(color: selLook.dot, shape: BoxShape.circle)),
                      const SizedBox(width: 6),
                      Text(selDay == null ? 'No record' : selLook.label, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: selLook.chipFg)),
                    ]),
                  ),
                ]),
                const SizedBox(height: 12),
                const Divider(height: 1, color: Sp.divider),
                const SizedBox(height: 12),
                Row(children: [
                  Expanded(child: _slot('Check-in', _clock(selDay?.actualFirstIn))),
                  const SizedBox(width: 8),
                  Expanded(child: _slot('Check-out', _clock(selDay?.actualLastOut))),
                  const SizedBox(width: 8),
                  Expanded(child: _slot('Hours worked', _hm(selDay?.workedMinutes))),
                ]),
              ]),
            ),
          ],
        ),
      );
    }

    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: const Text('My attendance', style: TextStyle(fontSize: 18)),
        actions: [
          IconButton(tooltip: 'Previous month', onPressed: () => _shift(-1), icon: const Icon(Icons.chevron_left_rounded)),
          SizedBox(width: 108, child: Text('${_months[_month.month - 1]} ${_month.year}', textAlign: TextAlign.center, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF1E293B)))),
          IconButton(tooltip: 'Next month', onPressed: atCurrent ? null : () => _shift(1), icon: const Icon(Icons.chevron_right_rounded)),
          const SizedBox(width: 4),
        ],
      ),
      body: _loading && _byDay.isEmpty && _error == null ? const ListSkeleton() : body,
    );
  }

  Widget _figure(String value, String label, Color color) => Expanded(
        child: Column(children: [
          Text(value, style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: color)),
          Text(label, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Sp.slate500)),
        ]),
      );

  Widget _slot(String label, String value) => Container(
        padding: const EdgeInsets.all(10),
        decoration: BoxDecoration(color: const Color(0xFFF8FAFC), borderRadius: BorderRadius.circular(8)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(label, style: const TextStyle(fontSize: 11, color: Sp.slate500)),
          const SizedBox(height: 2),
          Text(value, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Sp.ink)),
        ]),
      );

  Widget _cell(int day, int daysInMonth) {
    if (day < 1 || day > daysInMonth) return const SizedBox(height: 44);
    final selected = day == _selected;
    final look = _lookOf(_byDay[day]);
    return Semantics(
      button: true,
      selected: selected,
      label: '$day, ${_byDay[day] == null ? 'no record' : look.label}',
      excludeSemantics: true,
      child: InkWell(
        borderRadius: BorderRadius.circular(8),
        onTap: () => setState(() => _selected = day),
        child: Container(
          height: 44,
          decoration: BoxDecoration(color: selected ? Sp.primary : look.tint, borderRadius: BorderRadius.circular(8)),
          child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
            Text('$day', style: TextStyle(fontSize: 12, height: 1, fontWeight: selected ? FontWeight.w600 : FontWeight.w500, color: selected ? Colors.white : look.text)),
            const SizedBox(height: 4),
            Container(width: 6, height: 6, decoration: BoxDecoration(color: selected ? Colors.white : look.dot, shape: BoxShape.circle)),
          ]),
        ),
      ),
    );
  }
}
