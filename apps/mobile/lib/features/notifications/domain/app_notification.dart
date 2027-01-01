/// One row of `GET /notifications`. The server owns recipient, tenant and read state; the
/// notification only says where to go - screens it links to re-read the canonical state.
class AppNotification {
  const AppNotification({
    required this.id,
    required this.type,
    required this.title,
    required this.body,
    required this.isRead,
    required this.createdAt,
    this.actionUrl,
    this.actionLabel,
  });

  final String id;
  final String type;
  final String title;
  final String body;
  final bool isRead;
  final String createdAt;
  final String? actionUrl;
  final String? actionLabel;

  factory AppNotification.fromJson(dynamic json) {
    final m = json as Map<String, dynamic>;
    return AppNotification(
      id: m['id'] as String,
      type: m['type'] as String,
      title: m['title'] as String,
      body: m['body'] as String,
      isRead: m['is_read'] as bool,
      createdAt: m['created_at'] as String,
      actionUrl: m['action_url'] as String?,
      actionLabel: m['action_label'] as String?,
    );
  }

  AppNotification asRead() => AppNotification(
        id: id,
        type: type,
        title: title,
        body: body,
        isRead: true,
        createdAt: createdAt,
        actionUrl: actionUrl,
        actionLabel: actionLabel,
      );
}

/// The server only stores app-relative paths; refuse anything else before navigating. Mobile
/// additionally restricts to the app's own `/app/...` routes.
///
/// [type] is the notification's type, for the few whose web path means a different screen here.
/// [canSeeTeam] says whether the user may open Team Attendance. A reporting manager may not, so a team
/// alert then has no screen to open (null) and its own text is all there is to show.
String? safeNotificationPath(String? url, {String? type, bool canSeeTeam = false}) {
  if (url == null || !url.startsWith('/app/') || url.startsWith('//') || url.contains('://')) return null;
  if (url == '/app/attendance' && _teamAttendanceTypes.contains(type)) return canSeeTeam ? teamAttendancePath : null;
  return mobileRouteFor(url);
}

/// Web paths whose screen lives at a different path in this app.
const _mobileAliases = {'/app/rosters/schedule': '/app/shift-swaps'};

const teamAttendancePath = '/app/team-attendance';

/// Alerts to a manager about their team. Web's `/app/attendance` shows the team to a manager; here it
/// is the person's own attendance, so these open Team Attendance. Other notifications with that path
/// (a face enrollment decision) are about the person's own attendance and keep it.
const _teamAttendanceTypes = {'AUTOMATION_MISSING_PUNCH', 'AUTOMATION_ABSENCE_PATTERN'};

final _employeePath = RegExp(r'^(/app/employees/[A-Za-z0-9-]+)(\?.*)?$');
final _faceReviewPath = RegExp(r'^/app/employees/[^/?]+\?tab=attendance$');

/// A notification's `action_url` is the web path; this maps it onto a route this app has. Item
/// paths (`/app/leave-applications/<id>`, `/app/regularizations/<id>`, `/app/overtime/<id>`,
/// `/app/onboarding/<id>`, `/app/me/payslips/<run id>`) have the same route here, so they open the
/// item itself (MOB-UX-003).
///
/// HR's "face photos are waiting" alert sends `/app/employees/<id>?tab=attendance`, where the web
/// shows the photos. Here they are reviewed from the face enrollment list, so it opens that.
///
/// `/app/employees/<id>` (the probation-ending reminder) opens that employee. Anything deeper has no
/// screen here, so it opens the list instead of a route that does not exist.
String mobileRouteFor(String path) {
  final alias = _mobileAliases[path];
  if (alias != null) return alias;
  if (_faceReviewPath.hasMatch(path)) return '/app/attendance/face-enrollment';
  final employee = _employeePath.firstMatch(path);
  if (employee != null) return employee.group(1)!;
  if (path.startsWith('/app/employees/')) return '/app/employees';
  return path;
}

/// "just now", "5m ago", "3h ago", "2d ago", then a short date.
String notificationAge(String iso, {DateTime? now}) {
  final t = DateTime.tryParse(iso);
  if (t == null) return '';
  final d = (now ?? DateTime.now()).toUtc().difference(t.toUtc());
  if (d.isNegative || d.inMinutes < 1) return 'just now';
  if (d.inHours < 1) return '${d.inMinutes}m ago';
  if (d.inDays < 1) return '${d.inHours}h ago';
  if (d.inDays < 7) return '${d.inDays}d ago';
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  final l = t.toLocal();
  return '${l.day} ${months[l.month - 1]} ${l.year}';
}
