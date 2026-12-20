import 'package:timezone/data/latest_all.dart' as tzdata;
import 'package:timezone/timezone.dart' as tz;

/// Business-time helpers — the mobile counterpart of `apps/web/src/lib/attendance/format.ts`
/// (TZ-06/TZ-07): every attendance time is shown in the *company's* zone, never the device's, and
/// "today" is the business date. These are display/date-derivation helpers only.

var _ready = false;

/// Loads the tz database. Called from `main()`; the helpers also call it lazily so tests and
/// background code never trip over an uninitialised database.
void initTimeZones() {
  if (_ready) return;
  tzdata.initializeTimeZones();
  _ready = true;
}

tz.Location _location(String zone) {
  initTimeZones();
  try {
    return tz.getLocation(zone);
  } catch (_) {
    return tz.UTC;
  }
}

var _deviceUses24Hour = false;

/// Whether the device is set to a 24-hour clock. Synced from the platform setting at the app root
/// (see `DeviceClockSync`); every clock time this file renders follows it unless the caller passes
/// `use24Hour` explicitly. It changes only how an hour is *written*, never which instant or zone.
bool get deviceUses24HourClock => _deviceUses24Hour;
set deviceUses24HourClock(bool value) => _deviceUses24Hour = value;

/// The one place an hour and minute become text: "9:30 am" (12-hour) or "09:30" (24-hour).
/// Null [use24Hour] follows the device. [hour] must be 0-23 and [minute] 0-59.
String formatHourMinute(int hour, int minute, {bool? use24Hour}) {
  final mm = minute.toString().padLeft(2, '0');
  if (use24Hour ?? _deviceUses24Hour) return '${hour.toString().padLeft(2, '0')}:$mm';
  final h12 = hour % 12 == 0 ? 12 : hour % 12;
  return '$h12:$mm ${hour < 12 ? 'am' : 'pm'}';
}

/// "09:30" or "09:30:00" -> "9:30 am" (or "09:30" on a 24-hour device); null when [hhmm] is missing
/// or not a time. For a shift's start and end, which the API sends as plain wall-clock "HH:mm" in
/// the shift's own zone, so no zone conversion happens here.
String? formatHhmm12(String? hhmm, {bool? use24Hour}) {
  final m = hhmm == null ? null : RegExp(r'^(\d{1,2}):(\d{2})').firstMatch(hhmm);
  if (m == null) return null;
  final h = int.parse(m[1]!), min = int.parse(m[2]!);
  if (h > 23 || min > 59) return null;
  return formatHourMinute(h, min, use24Hour: use24Hour);
}

/// "5h 30m" style duration; null -> "—".
String formatMinutes(int? minutes) {
  if (minutes == null) return '—';
  final sign = minutes < 0 ? '-' : '';
  final abs = minutes.abs();
  return '$sign${abs ~/ 60}h ${abs % 60}m';
}

/// The short label shown next to a rendered time. A deliberately small lookup — India is the only
/// zone V1 resolves to; anything else shows its IANA identifier rather than a guessed label.
String zoneLabel(String zone) => (zone == 'Asia/Kolkata' || zone == 'Asia/Calcutta') ? 'IST' : zone;

const _months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

String _clock(tz.TZDateTime t, {bool? use24Hour}) => formatHourMinute(t.hour, t.minute, use24Hour: use24Hour);

tz.TZDateTime? _inZone(String? iso, String zone) {
  if (iso == null || iso.isEmpty) return null;
  final parsed = DateTime.tryParse(iso);
  if (parsed == null) return null;
  return tz.TZDateTime.from(parsed, _location(zone));
}

/// "just now", "5 mins ago", "3 hours ago", "2 days ago", and the date once it is over a month old.
String relativeTime(String iso, {DateTime? now}) {
  final then = DateTime.tryParse(iso);
  if (then == null) return '—';
  final mins = (now ?? DateTime.now()).difference(then).inSeconds / 60;
  final m = mins.round() < 0 ? 0 : mins.round();
  if (m < 1) return 'just now';
  if (m < 60) return '$m min${m == 1 ? '' : 's'} ago';
  final hours = (m / 60).round();
  if (hours < 24) return '$hours hour${hours == 1 ? '' : 's'} ago';
  final days = (hours / 24).round();
  if (days < 31) return '$days day${days == 1 ? '' : 's'} ago';
  final d = then.toUtc();
  return '${d.day} ${_months[d.month - 1]} ${d.year}';
}

/// "5:30 am IST"; null/empty -> "—". Pass `withZone: false` on a screen that already says which
/// zone it is in (its header does), so "IST" is not repeated on every time.
String formatClockTime(String? iso, String zone, {bool withZone = true, bool? use24Hour}) {
  final t = _inZone(iso, zone);
  return t == null ? '—' : (withZone ? '${_clock(t, use24Hour: use24Hour)} ${zoneLabel(zone)}' : _clock(t, use24Hour: use24Hour));
}

/// A time on the day [day] (YYYY-MM-DD) with no zone suffix: "9:35 am" when [iso] falls on that day
/// in [zone], and "10 Oct, 12:15 am" when it falls on another (a night shift's punch-out), so the
/// date is only shown when it tells the reader something.
String formatClockOnDay(String? iso, String zone, String day, {bool? use24Hour}) {
  final t = _inZone(iso, zone);
  if (t == null) return '—';
  if (_date(t) == day) return _clock(t, use24Hour: use24Hour);
  return '${t.day} ${_months[t.month - 1]}, ${_clock(t, use24Hour: use24Hour)}';
}

/// "05:30": always 24-hour, company zone, no zone suffix; null/empty -> "—". For a screen that must
/// be 24-hour whatever the device says; everything else should use [formatClockTime], which follows
/// the device.
String formatClock24(String? iso, String zone) {
  final t = _inZone(iso, zone);
  return t == null ? '—' : '${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';
}

/// "1 Oct 2026, 5:30 am IST"; null/empty -> "—". Day first, like every other date in the app.
String formatDateTime(String? iso, String zone, {bool? use24Hour}) {
  final t = _inZone(iso, zone);
  return t == null ? '—' : '${t.day} ${_months[t.month - 1]} ${t.year}, ${_clock(t, use24Hour: use24Hour)} ${zoneLabel(zone)}';
}

String _date(tz.TZDateTime t) => '${t.year.toString().padLeft(4, '0')}-${t.month.toString().padLeft(2, '0')}-${t.day.toString().padLeft(2, '0')}';

/// The date (YYYY-MM-DD) of the instant [iso] in [zone]; null if [iso] is empty or unparsable.
String? dateInZone(String? iso, String zone) {
  final t = _inZone(iso, zone);
  return t == null ? null : _date(t);
}

/// The current business date (YYYY-MM-DD) in [zone] — never the device's date.
String businessToday(String zone, {DateTime? now}) => _date(tz.TZDateTime.from(now ?? DateTime.now(), _location(zone)));

/// [businessToday] shifted by [days] (negative = past), as YYYY-MM-DD.
String businessDayOffset(String zone, int days, {DateTime? now}) {
  final t = tz.TZDateTime.from(now ?? DateTime.now(), _location(zone));
  return _date(tz.TZDateTime(t.location, t.year, t.month, t.day + days));
}

/// Interprets a `YYYY-MM-DDTHH:mm[:ss]` wall-clock string as time *in [zone]* and returns the UTC
/// instant — correct across DST, and independent of the device's own zone.
String wallTimeToUtcIso(String local, String zone) {
  final m = RegExp(r'^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$').firstMatch(local);
  if (m == null) throw FormatException('not a local date-time', local);
  final t = tz.TZDateTime(_location(zone), int.parse(m[1]!), int.parse(m[2]!), int.parse(m[3]!), int.parse(m[4]!), int.parse(m[5]!), int.parse(m[6] ?? '0'));
  return t.toUtc().toIso8601String();
}

/// [instant] as a date-time whose fields (hour, minute, day) are the wall clock in [zone] — for
/// showing a server instant in the company's zone rather than the device's (SH-17).
DateTime inZone(DateTime instant, String zone) => tz.TZDateTime.from(instant, _location(zone));

/// Current wall-clock time in [zone] as `YYYY-MM-DDTHH:mm` (to seed a date-time field).
String nowInZoneForInput(String zone, {DateTime? now}) {
  final t = tz.TZDateTime.from(now ?? DateTime.now(), _location(zone));
  return '${_date(t)}T${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';
}

/// The zones a company, branch or shift may use (SH-06, `DEC-TZ-02`): the server's
/// `allowed_company_timezones` default. A branch or shift zone outranks the company's, so offering
/// every IANA zone let a shift run 5½ hours off. The server enforces the list; a stored value
/// outside it still displays in the dropdown.
const List<String> allowedTimeZones = ['Asia/Kolkata'];
