import '../data/attendance_repository.dart' show AttendanceDay;
import '../presentation/attendance_summary.dart' show attendanceBucketOf, isLateDay;
import 'attendance_pulse.dart' show weekdayIndexIso;

/// Chart drill-downs of the attendance insights (web `dashboard.ts`: `LATE_BANDS`, `inLateBand`,
/// `weekdayIndex`, `applyDrillFilters`).
///
/// The charts' figures are counted by the server over every record; these lists are built from the
/// days the phone loaded (at most 10,000), so when that load was cut short a list can hold fewer
/// rows than the figure that opened it. Callers must say so (the screens show the same partial-data
/// note as Insights) and must not present the two as one count.

/// A late-minute band, as the server counts them (`summary.py::LATE_BANDS`). [max] is null for the
/// open-ended band.
typedef LateBand = ({String key, String label, int min, int? max});

const lateBands = <LateBand>[
  (key: '1_15', label: '1–15 min', min: 1, max: 15),
  (key: '16_30', label: '16–30 min', min: 16, max: 30),
  (key: '31_60', label: '31–60 min', min: 31, max: 60),
  (key: '60_plus', label: 'Over an hour', min: 61, max: null),
];

LateBand? lateBandByKey(String key) => lateBands.where((b) => b.key == key).firstOrNull;

/// Minutes a late day counts for: a late day with no minutes recorded counts as one, as the server does.
int lateMinutesCounted(AttendanceDay d) => (d.lateMinutes ?? 0) < 1 ? 1 : d.lateMinutes!;

/// Whether [d] is in the band: late, with both a check-in and a check-out (an open day is not yet
/// judged), and its minutes inside the band's limits. An unknown [bandKey] matches nothing.
bool inLateBand(AttendanceDay d, String bandKey) {
  final band = lateBandByKey(bandKey);
  if (band == null || !isLateDay(d) || d.actualFirstIn == null || d.actualLastOut == null) return false;
  final minutes = lateMinutesCounted(d);
  return minutes >= band.min && (band.max == null || minutes <= band.max!);
}

/// The late days in one band: what a tap on that band opens.
List<AttendanceDay> lateBandRows(List<AttendanceDay> days, String bandKey) => [for (final d in days) if (inLateBand(d, bandKey)) d];

/// 0 = Monday … 6 = Sunday, from the day's calendar date. No time zone is involved in a date.
int weekdayOf(AttendanceDay d) => weekdayIndexIso(d.attendanceDate);

/// The days someone was absent on one weekday ([weekday] 0 = Monday): what a tap on that bar opens.
List<AttendanceDay> absentWeekdayRows(List<AttendanceDay> days, int weekday) => [
      for (final d in days)
        if (attendanceBucketOf(d) == 'ABSENT' && weekdayOf(d) == weekday) d,
    ];

const weekdayNames = ['Mondays', 'Tuesdays', 'Wednesdays', 'Thursdays', 'Fridays', 'Saturdays', 'Sundays'];

/// Newest day first, then by [name], so a long list reads the same each time it is opened.
List<AttendanceDay> sortDrillRows(List<AttendanceDay> rows, String Function(String employeeId) name) => [...rows]
  ..sort((a, b) {
    final byDate = b.attendanceDate.compareTo(a.attendanceDate);
    return byDate != 0 ? byDate : name(a.employeeId).toLowerCase().compareTo(name(b.employeeId).toLowerCase());
  });
