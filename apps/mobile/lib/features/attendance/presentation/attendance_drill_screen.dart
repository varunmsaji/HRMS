import 'package:flutter/material.dart';

import '../../../core/widgets/ui.dart';
import '../data/attendance_repository.dart';
import '../domain/attendance_drilldown.dart';
import '../domain/weekly_schedule.dart' show longDay;
import 'attendance_day_detail_screen.dart';

/// The days behind one chart bar: a late-minute band or a weekday's absences. [rows] are the days
/// Insights had loaded, already narrowed to the date range and the active filters; this screen
/// only lists and pages them. Back returns to Insights with its filters and range as they were.
///
/// The bar's figure is the server's count over every record; this list is the loaded days, so
/// [partialNote] (Insights' own partial-data sentence) is shown when that load was cut short.
class AttendanceDrillScreen extends StatefulWidget {
  const AttendanceDrillScreen({
    super.key,
    required this.title,
    required this.rangeLabel,
    required this.rows,
    required this.name,
    required this.detail,
    this.filtersNote,
    this.partialNote,
    this.pageSize = 25,
  });

  final String title;
  final String rangeLabel;
  final List<AttendanceDay> rows;
  final String Function(String employeeId) name;

  /// The line under a person's name: what puts the day in this list.
  final String Function(AttendanceDay day) detail;
  final String? filtersNote;
  final Widget? partialNote;
  final int pageSize;

  @override
  State<AttendanceDrillScreen> createState() => _AttendanceDrillScreenState();
}

class _AttendanceDrillScreenState extends State<AttendanceDrillScreen> {
  late final List<AttendanceDay> _sorted = sortDrillRows(widget.rows, widget.name);
  int _shown = 0;

  int get _visible => _shown == 0 ? widget.pageSize : _shown;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final total = _sorted.length;
    final visible = _visible.clamp(0, total);
    final muted = TextStyle(fontSize: 12, color: scheme.onSurfaceVariant);
    return Scaffold(
      appBar: AppBar(title: Text(widget.title)),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Text(widget.rangeLabel, key: const ValueKey('drill_range'), style: muted),
        if (widget.filtersNote != null) Padding(padding: const EdgeInsets.only(top: 2), child: Text('Filtered: ${widget.filtersNote}', key: const ValueKey('drill_filters'), style: muted)),
        if (widget.partialNote != null) Padding(padding: const EdgeInsets.only(top: 8), child: widget.partialNote),
        const SizedBox(height: 8),
        Text(total == 0 ? 'No days to list' : '$total ${total == 1 ? 'day' : 'days'} loaded', key: const ValueKey('drill_count'), style: const TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 6),
        if (total == 0)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 24),
            child: Text('None of the loaded days match this in the selected range and filters.', key: const ValueKey('drill_empty'), style: muted),
          )
        else
          AppCard(
            child: Column(children: [
              for (final d in _sorted.take(visible))
                ListTile(
                  key: ValueKey('drill_row_${d.id}'),
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  title: Text(widget.name(d.employeeId)),
                  subtitle: Text('${longDay(d.attendanceDate)} · ${widget.detail(d)}'),
                  trailing: const Icon(Icons.chevron_right_rounded),
                  onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => AttendanceDayDetailScreen(dayId: d.id, initial: d))),
                ),
            ]),
          ),
        if (visible < total)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: OutlinedButton(key: const ValueKey('drill_more'), onPressed: () => setState(() => _shown = visible + widget.pageSize), child: Text('Show more (${total - visible} left)')),
          ),
      ]),
    );
  }
}
