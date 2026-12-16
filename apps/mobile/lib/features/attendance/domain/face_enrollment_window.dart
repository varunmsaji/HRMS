/// How the HR-opened enrollment window's deadline is shown to the employee.
library;

const _weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const _months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/// Less than this left before the window closes: shown as a warning.
const enrollmentClosingSoonThreshold = Duration(hours: 6);

String _clock(DateTime t) {
  final hour = t.hour % 12 == 0 ? 12 : t.hour % 12;
  final minute = t.minute.toString().padLeft(2, '0');
  return '$hour:$minute ${t.hour < 12 ? 'am' : 'pm'}';
}

/// "today at 5:30 pm", "tomorrow at 9:00 am" or "Thu 18 Dec at 5:30 pm", in the phone's own time.
String formatEnrollmentDeadline(DateTime expiresAt, {DateTime? now}) {
  final local = expiresAt.toLocal();
  final today = (now ?? DateTime.now()).toLocal();
  final day = DateTime(local.year, local.month, local.day);
  final todayDay = DateTime(today.year, today.month, today.day);
  final days = DateTime.utc(day.year, day.month, day.day).difference(DateTime.utc(todayDay.year, todayDay.month, todayDay.day)).inDays;
  final when = switch (days) {
    0 => 'today',
    1 => 'tomorrow',
    _ => '${_weekdays[local.weekday - 1]} ${local.day} ${_months[local.month - 1]}',
  };
  return '$when at ${_clock(local)}';
}

bool enrollmentClosingSoon(DateTime expiresAt, {DateTime? now}) =>
    expiresAt.difference(now ?? DateTime.now()) < enrollmentClosingSoonThreshold;
