import '../domain/month_payroll.dart';
import 'package:dio/dio.dart';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/api_error.dart';
import '../../../core/providers.dart';
import '../domain/attendance_filters.dart';
import '../domain/attendance_totals.dart';
import '../domain/pattern_alerts.dart';
import '../domain/day_timeline.dart';
import '../domain/face_roster.dart';
import '../domain/mark_day.dart';
import '../domain/punch_location.dart';

class Shift {
  Shift({required this.id, required this.name, this.code, required this.isActive, required this.version});
  final String id;
  final String name;
  final String? code;
  final bool isActive;
  final int version;

  factory Shift.fromJson(Map<String, dynamic> json) => Shift(
        id: json['id'] as String,
        name: json['name'] as String,
        code: json['code'] as String?,
        isActive: json['is_active'] as bool,
        version: json['version'] as int,
      );
}

class HolidayCalendar {
  HolidayCalendar({required this.id, required this.name, this.code, required this.kind, required this.isActive, required this.version});
  final String id;
  final String name;
  final String? code;
  final String kind;
  final bool isActive;
  final int version;

  factory HolidayCalendar.fromJson(Map<String, dynamic> json) => HolidayCalendar(
        id: json['id'] as String,
        name: json['name'] as String,
        code: json['code'] as String?,
        kind: json['kind'] as String,
        isActive: json['is_active'] as bool,
        version: json['version'] as int,
      );
}

class Holiday {
  Holiday({required this.id, required this.date, required this.name, required this.holidayType, required this.isPaid, required this.isWorking});
  final String id;
  final String date;
  final String name;
  final String holidayType;
  final bool isPaid;
  final bool isWorking;

  factory Holiday.fromJson(Map<String, dynamic> json) => Holiday(
        id: json['id'] as String,
        date: json['date'] as String,
        name: json['name'] as String,
        holidayType: json['holiday_type'] as String,
        isPaid: json['is_paid'] as bool,
        isWorking: json['is_working'] as bool,
      );
}

class WeeklyOffPattern {
  WeeklyOffPattern({required this.id, required this.name, this.code, required this.patternKind, required this.isActive, required this.version});
  final String id;
  final String name;
  final String? code;
  final String patternKind;
  final bool isActive;
  final int version;

  factory WeeklyOffPattern.fromJson(Map<String, dynamic> json) => WeeklyOffPattern(
        id: json['id'] as String,
        name: json['name'] as String,
        code: json['code'] as String?,
        patternKind: json['pattern_kind'] as String,
        isActive: json['is_active'] as bool,
        version: json['version'] as int,
      );
}

class WorkCalendar {
  WorkCalendar({required this.id, required this.name, this.description, required this.isActive, required this.version});
  final String id;
  final String name;
  final String? description;
  final bool isActive;
  final int version;

  factory WorkCalendar.fromJson(Map<String, dynamic> json) => WorkCalendar(
        id: json['id'] as String,
        name: json['name'] as String,
        description: json['description'] as String?,
        isActive: json['is_active'] as bool,
        version: json['version'] as int,
      );
}

/// One employee's attendance for one day — mirrors `AttendanceDayRead`. Only
/// the fields the mobile day-detail/self-overview screens show.
class AttendanceDay {
  AttendanceDay({
    required this.id,
    required this.employeeId,
    required this.attendanceDate,
    required this.attendanceStatus,
    this.timezone = 'Asia/Kolkata',
    this.actualFirstIn,
    this.actualLastOut,
    this.workedMinutes,
    this.lateMinutes,
    required this.isLocked,
    this.raw = const {},
  });
  final String id;
  final String employeeId;
  final String attendanceDate;
  final String attendanceStatus;

  /// The zone this day was computed in — every timestamp on it is shown in this zone.
  final String timezone;
  final String? actualFirstIn;
  final String? actualLastOut;
  final int? workedMinutes;
  final int? lateMinutes;
  final bool isLocked;

  /// The full `AttendanceDayRead` JSON, for the detail screen.
  final Map<String, dynamic> raw;

  factory AttendanceDay.fromJson(Map<String, dynamic> json) => AttendanceDay(
        id: json['id'] as String,
        employeeId: json['employee_id'] as String,
        attendanceDate: json['attendance_date'] as String,
        attendanceStatus: json['attendance_status'] as String,
        timezone: (json['timezone'] as String?) ?? 'Asia/Kolkata',
        actualFirstIn: json['actual_first_in'] as String?,
        actualLastOut: json['actual_last_out'] as String?,
        workedMinutes: json['worked_minutes'] as int?,
        lateMinutes: json['late_minutes'] as int?,
        isLocked: json['is_locked'] as bool,
        raw: json,
      );
}

/// The attendance days that were loaded for a range, and how many the server holds.
class DaysCoverage {
  const DaysCoverage({required this.days, required this.total, required this.truncated});

  final List<AttendanceDay> days;

  /// Every day the server holds for the range, loaded or not.
  final int total;

  /// True when the page ceiling stopped the load before the last page.
  final bool truncated;

  int get loaded => days.length;
}

/// `PunchRead`.
class Punch {
  Punch({required this.id, required this.employeeId, required this.punchTime, required this.direction, required this.source, this.reference, this.supersedesPunchId, this.workplaceName});
  final String id;
  final String employeeId;
  final String punchTime;
  final String direction;
  final String source;
  final String? reference;

  /// The earlier punch a correction replaced with this one.
  final String? supersedesPunchId;

  /// The workplace the punch was made at; null when its location was not checked or not inside one.
  final String? workplaceName;

  factory Punch.fromJson(Map<String, dynamic> json) => Punch(
        id: json['id'] as String,
        employeeId: json['employee_id'] as String,
        punchTime: json['punch_time'] as String,
        direction: json['direction'] as String,
        source: json['source'] as String,
        reference: json['reference'] as String?,
        supersedesPunchId: json['supersedes_punch_id'] as String?,
        workplaceName: json['workplace_name'] as String?,
      );
}

/// `LeaveDayProjectionRead` — approved leave published onto a calendar day (provenance only).
class LeaveDayProjection {
  LeaveDayProjection({required this.leaveApplicationId, this.leaveTypeCode, required this.fraction, this.half, required this.isPaid, required this.status});
  final String leaveApplicationId;
  final String? leaveTypeCode;
  final String fraction;
  final String? half;
  final bool isPaid;
  final String status;

  factory LeaveDayProjection.fromJson(Map<String, dynamic> json) => LeaveDayProjection(
        leaveApplicationId: json['leave_application_id'] as String,
        leaveTypeCode: json['leave_type_code'] as String?,
        fraction: json['fraction'].toString(),
        half: json['half'] as String?,
        isPaid: json['is_paid'] as bool,
        status: json['status'] as String,
      );
}

/// Covers Shifts, Holiday Calendars/Holidays, Weekly-Off Patterns, Work
/// Calendars, Regularizations, Overtime, Shift Rosters, Attendance Periods,
/// Attendance Days, Punches, Policy Assignments and Calendar Resolution —
/// mirrors `apps/api/src/hrms/modules/{attendance,organisation}/router.py`.
/// `POST /attendance/face-punches/me` — the punch plus the scores that justified it.
class FacePunchResult {
  FacePunchResult({
    required this.punchId,
    required this.direction,
    required this.punchTime,
    required this.similarity,
    this.livenessScore,
    this.workplaceName,
  });

  final String punchId;
  final String direction;
  final String punchTime;
  final double similarity;
  /// The server's own liveness score for the weakest frame (null on punches recorded before
  /// server-side liveness existed). Informational only — the server already decided.
  final double? livenessScore;

  /// See [Punch.workplaceName].
  final String? workplaceName;

  factory FacePunchResult.fromJson(Map<String, dynamic> json) {
    final punch = json['punch'] as Map<String, dynamic>;
    return FacePunchResult(
      punchId: punch['id'] as String,
      direction: punch['direction'] as String,
      punchTime: punch['punch_time'] as String,
      similarity: double.parse(json['similarity'].toString()),
      livenessScore: json['liveness_score'] == null ? null : double.parse(json['liveness_score'].toString()),
      workplaceName: punch['workplace_name'] as String?,
    );
  }
}

/// `POST /attendance/face-punches/me/liveness-sessions` — a single-use, short-lived challenge the
/// next face punch in [direction] must present, with exactly [framesRequired] frames captured
/// after it was issued.
class FaceLivenessSession {
  FaceLivenessSession({required this.sessionId, required this.direction, required this.expiresAt, required this.framesRequired});

  final String sessionId;
  final String direction;
  final DateTime expiresAt;
  final int framesRequired;

  factory FaceLivenessSession.fromJson(Map<String, dynamic> json) => FaceLivenessSession(
        sessionId: json['session_id'] as String,
        direction: json['direction'] as String,
        expiresAt: DateTime.parse(json['expires_at'] as String),
        framesRequired: json['frames_required'] as int,
      );
}

/// True when a face punch's outcome is unknown — no response, or a proxy failure without the
/// API's own error envelope — so the server may have recorded it. The retry must then reuse
/// the same idempotency key. Any answer from the API itself settles the attempt.
bool facePunchOutcomeUnknown(Object error) =>
    error is ApiError && (error.status == 0 || error.code == 'SERVICE_UNAVAILABLE' || error.code == 'UNKNOWN_ERROR');

/// The signed-in employee's face enrollment state (`GET /attendance/face-enrollment/me`).
class FaceEnrollmentStatus {
  FaceEnrollmentStatus({
    this.profileStatus,
    this.reviewNote,
    this.reviewReasonCode,
    this.windowExpiresAt,
    bool? faceVerificationRequired,
    this.enrollmentState,
    this.companyRequiresEnrollment = false,
    this.attemptsRemaining,
    this.maxAttempts,
    this.photoRecipients,
  })
      : _faceVerificationRequired = faceVerificationRequired;

  /// `PENDING_APPROVAL` | `ENROLLED` | `REJECTED` | `REVOKED`, or null if never enrolled.
  final String? profileStatus;
  final String? reviewNote;

  /// With `REJECTED`: HR's reason code (`BLURRY`, `POOR_LIGHT`, ...), or null when none was given.
  final String? reviewReasonCode;

  /// Set only while an enrollment window is open and unexpired. It opens by itself when the
  /// employee sets up their login (if the company requires enrollment), or when HR opens it.
  final DateTime? windowExpiresAt;

  final bool? _faceVerificationRequired;

  /// The server's single derived state: `NOT_ENROLLED`, `ENROLLMENT_AVAILABLE`, `PENDING_APPROVAL`,
  /// `ENROLLED`, `REJECTED` or `REVOKED`. Null only against an older server.
  final String? enrollmentState;

  /// Company policy: face enrollment is a required onboarding step.
  final bool companyRequiresEnrollment;

  /// While a window is open: how many more rejected submits it allows before HR has to open it
  /// again, out of [maxAttempts]. Null with no open window, or against an older server.
  final int? attemptsRemaining;
  final int? maxAttempts;

  /// Outside companies that face photos can be sent to; empty when only our own servers check them.
  /// Null against an older server.
  final List<String>? photoRecipients;

  bool get isEnrolled => profileStatus == 'ENROLLED';

  /// True when plain Punch in/out is refused for this employee (server: 403
  /// FACE_VERIFICATION_REQUIRED) and only the face punch flow may be offered. Mirrors the server's
  /// `face_verification_required`; derived from the profile status when the field is absent.
  bool get faceVerificationRequired => _faceVerificationRequired ?? isEnrolled;
  bool get isPendingApproval => profileStatus == 'PENDING_APPROVAL';

  /// The window is still open but every try is used up: only HR can open a new one.
  bool get outOfTries => windowExpiresAt != null && attemptsRemaining == 0 && !isEnrolled && !isPendingApproval;
  bool get canEnroll => windowExpiresAt != null && !outOfTries && !isEnrolled && !isPendingApproval;

  /// There is something to do or know: enrollment is open, waiting for HR, was turned down, or the
  /// company requires it. False where face attendance is simply not used, so Home stays quiet.
  bool get worthShowing =>
      !isEnrolled && (canEnroll || outOfTries || isPendingApproval || profileStatus != null || companyRequiresEnrollment);

  factory FaceEnrollmentStatus.fromJson(Map<String, dynamic> json) {
    final profile = json['profile'] as Map<String, dynamic>?;
    final window = json['open_window'] as Map<String, dynamic>?;
    return FaceEnrollmentStatus(
      profileStatus: profile?['status'] as String?,
      reviewNote: profile?['review_note'] as String?,
      reviewReasonCode: profile?['review_reason_code'] as String?,
      windowExpiresAt: window == null ? null : DateTime.parse(window['expires_at'] as String),
      faceVerificationRequired: json['face_verification_required'] as bool?,
      enrollmentState: json['enrollment_state'] as String?,
      companyRequiresEnrollment: json['company_requires_enrollment'] as bool? ?? false,
      attemptsRemaining: (json['attempts_remaining'] as num?)?.toInt(),
      maxAttempts: (json['max_attempts'] as num?)?.toInt(),
      photoRecipients: (json['photo_recipients'] as List<dynamic>?)?.cast<String>(),
    );
  }
}

/// Capture order for self-enrollment; must match the server's form field names.
const faceEnrollmentAngles = ['front', 'left', 'right'];

/// How long the app waits for the enrollment upload (see [AttendanceRepository.submitFaceEnrollment]).
const faceEnrollmentSubmitTimeout = Duration(seconds: 180);

final attendanceRepositoryProvider = Provider<AttendanceRepository>((ref) => AttendanceRepository(ref.watch(apiClientProvider)));

class AttendanceRepository {
  AttendanceRepository(this._client);
  final ApiClient _client;

  // Shifts
  Future<List<Shift>> listShifts() =>
      _client.getList('/shifts', parseItem: (d) => Shift.fromJson(d as Map<String, dynamic>)).then((e) => e.data);
  Future<Shift> createShift({required String name, String? code}) => _client.post(
        '/shifts',
        body: {'name': name, if (code != null && code.isNotEmpty) 'code': code},
        parse: (d) => Shift.fromJson(d as Map<String, dynamic>),
      );

  // Holiday calendars
  Future<List<HolidayCalendar>> listHolidayCalendars() => _client
      .getList('/holiday-calendars', parseItem: (d) => HolidayCalendar.fromJson(d as Map<String, dynamic>))
      .then((e) => e.data);
  Future<HolidayCalendar> createHolidayCalendar({required String name, String? code, required String kind}) => _client.post(
        '/holiday-calendars',
        body: {'name': name, 'kind': kind, if (code != null && code.isNotEmpty) 'code': code},
        parse: (d) => HolidayCalendar.fromJson(d as Map<String, dynamic>),
      );
  Future<List<Holiday>> listHolidays(String calendarId) => _client
      .getList('/holiday-calendars/$calendarId/holidays', parseItem: (d) => Holiday.fromJson(d as Map<String, dynamic>))
      .then((e) => e.data);
  Future<Holiday> createHoliday(String calendarId, Map<String, dynamic> body) => _client.post(
        '/holiday-calendars/$calendarId/holidays',
        body: body,
        parse: (d) => Holiday.fromJson(d as Map<String, dynamic>),
      );

  // Weekly-off patterns
  Future<List<WeeklyOffPattern>> listWeeklyOffPatterns() => _client
      .getList('/weekly-off-patterns', parseItem: (d) => WeeklyOffPattern.fromJson(d as Map<String, dynamic>))
      .then((e) => e.data);
  Future<WeeklyOffPattern> createWeeklyOffPattern(Map<String, dynamic> body) => _client.post(
        '/weekly-off-patterns',
        body: body,
        parse: (d) => WeeklyOffPattern.fromJson(d as Map<String, dynamic>),
      );

  // Work calendars
  Future<List<WorkCalendar>> listWorkCalendars() => _client
      .getList('/work-calendars', parseItem: (d) => WorkCalendar.fromJson(d as Map<String, dynamic>))
      .then((e) => e.data);
  Future<WorkCalendar> createWorkCalendar(Map<String, dynamic> body) => _client.post(
        '/work-calendars',
        body: body,
        parse: (d) => WorkCalendar.fromJson(d as Map<String, dynamic>),
      );

  // Regularizations
  // Overtime records
  // Shift rosters
  // Attendance periods
  // Attendance days + punches
  /// A whole company's month, up to 10,000 rows (20 pages of the endpoint's 500). [total] says if
  /// the month held more than came back.
  Future<({List<AttendanceDay> items, int total})> listMonthDays({required String dateFrom, required String dateTo}) async {
    final items = <AttendanceDay>[];
    var total = 0;
    for (var page = 1; page <= 20; page++) {
      final env = await _client.getList('/attendance/days', query: PageQuery(page: page, perPage: 500), filters: {'date_from': dateFrom, 'date_to': dateTo}, parseItem: (d) => AttendanceDay.fromJson(d as Map<String, dynamic>));
      items.addAll(env.data);
      total = env.pagination?.total ?? items.length;
      if (!(env.pagination?.hasNext ?? false)) break;
    }
    return (items: items, total: total);
  }

  /// One month of the payroll arithmetic for [employeeIds] (`YYYY-MM`), a batch of employees per
  /// request because the ids ride in the URL. Employees with no days that month have no entry.
  Future<List<MonthPayroll>> monthPayroll({required String month, required List<String> employeeIds}) async {
    const batch = 80;
    final out = <MonthPayroll>[];
    for (var i = 0; i < employeeIds.length; i += batch) {
      final ids = employeeIds.sublist(i, i + batch > employeeIds.length ? employeeIds.length : i + batch);
      final rows = await _client.get(
        '/attendance/month-summary?${Uri(queryParameters: {'month': month, 'employee_id': ids}).query}',
        parse: (d) => ((d as Map<String, dynamic>)['summaries'] as List).map((e) => MonthPayroll.fromJson(e as Map<String, dynamic>)).toList(),
      );
      out.addAll(rows);
    }
    return out;
  }

  /// The dashboard totals for [dateFrom]…[dateTo] (at most 92 days; [dateTo] is the focus day),
  /// counted by the backend over every attendance day the caller may see.
  Future<AttendanceTotals> attendanceSummary({required String dateFrom, required String dateTo, AttendanceFilters? filters}) => _client.get(
        '/attendance/summary?${Uri(queryParameters: {'date_from': dateFrom, 'date_to': dateTo, ...?filters?.toQuery()}).query}',
        parse: (d) => AttendanceTotals.fromJson(d as Map<String, dynamic>),
      );

  /// Who keeps being late or absent, looked at up to [asOf] (`YYYY-MM-DD`; the server defaults to
  /// today), for the same population as [attendanceSummary] when [filters] are given. The server
  /// limits it to the people the caller may see.
  Future<PatternAlerts> patternAlerts({String? asOf, AttendanceFilters? filters}) {
    final query = {if (asOf != null) 'as_of': asOf, ...?filters?.toQuery()};
    return _client.get(
      '/attendance/pattern-alerts${query.isEmpty ? '' : '?${Uri(queryParameters: query).query}'}',
      parse: (d) => PatternAlerts.fromJson(d as Map<String, dynamic>),
    );
  }

  /// Every attendance day in the range, as [listAttendanceDaysCovered] loads them.
  Future<List<AttendanceDay>> listAttendanceDays({String? employeeId, required String dateFrom, required String dateTo, String? attendanceStatus}) async =>
      (await listAttendanceDaysCovered(employeeId: employeeId, dateFrom: dateFrom, dateTo: dateTo, attendanceStatus: attendanceStatus)).days;

  /// The API's largest page for `/attendance/days` (`BOUNDED_MAX_PAGE_SIZE`).
  static const daysPageSize = 500;

  /// 20 pages of [daysPageSize] is 10,000 days, the same ceiling as web (`use-dashboard-data.ts`).
  static const daysMaxPages = 20;

  /// Pages through the range up to [daysMaxPages]. The list is newest first, so when it stops
  /// early the oldest days are the ones missing; [DaysCoverage.truncated] says so, and the screen
  /// must say it too.
  Future<DaysCoverage> listAttendanceDaysCovered({String? employeeId, required String dateFrom, required String dateTo, String? attendanceStatus}) async {
    final all = <AttendanceDay>[];
    int? total;
    var truncated = false;
    for (var page = 1; page <= daysMaxPages; page++) {
      final env = await _client.getList(
        '/attendance/days',
        query: PageQuery(page: page, perPage: daysPageSize),
        filters: {
          if (employeeId != null) 'employee_id': employeeId,
          'date_from': dateFrom,
          'date_to': dateTo,
          if (attendanceStatus != null) 'attendance_status': attendanceStatus,
        },
        parseItem: (d) => AttendanceDay.fromJson(d as Map<String, dynamic>),
      );
      all.addAll(env.data);
      total ??= env.pagination?.total;
      if (env.pagination == null || !env.pagination!.hasNext) break;
      if (page == daysMaxPages) truncated = true;
    }
    return DaysCoverage(days: all, total: total ?? all.length, truncated: truncated);
  }

  /// [idempotencyKey]: pass the same key when retrying after a failure with no response
  /// (timeout, network) — the server then replays the original punch instead of recording a
  /// second one. Use a new key for a new punch.
  ///
  /// [location] / [locationError] are sent only when the employee's policy asks for a location
  /// check; the server ignores them (and stores nothing) when geofencing is off, and decides for
  /// itself whether the position is acceptable.
  ///
  /// Returns the name of the workplace the punch was made at, or null when there is none.
  Future<String?> punchMe({
    required String direction,
    String? reference,
    String? idempotencyKey,
    PunchLocation? location,
    LocationFailure? locationError,
  }) =>
      _client.post(
        '/attendance/punches/me',
        body: {
          'direction': direction,
          if (reference != null) 'reference': reference,
          'idempotency_key': idempotencyKey ?? ApiClient.newIdempotencyKey(),
          if (location != null) 'location': location.toJson(),
          if (location == null && locationError?.serverCode != null) 'location_error': locationError!.serverCode,
        },
        parse: (d) => d is Map<String, dynamic> ? d['workplace_name'] as String? : null,
      );

  /// `GET /attendance/geofence-policy/me` — whether the caller's attendance policy asks for a
  /// location on self-service punches, and the accuracy/age limits to expect.
  Future<GeofencePolicyMe> getMyGeofencePolicy() => _client.get(
        '/attendance/geofence-policy/me',
        parse: (d) => GeofencePolicyMe.fromJson(d as Map<String, dynamic>),
      );

  /// Step 1 of a face punch: a fresh server-issued liveness challenge. Request one per attempt,
  /// before opening the camera.
  Future<FaceLivenessSession> startFaceLivenessSession(String direction) => _client.post(
        '/attendance/face-punches/me/liveness-sessions',
        body: {'direction': direction},
        parse: (d) => FaceLivenessSession.fromJson(d as Map<String, dynamic>),
      );

  /// Step 2: the frames captured for [livenessSessionId]. The server runs its own liveness
  /// check on every frame and matches the best one against the enrolled face before recording
  /// a punch (server-timed, source `FACE`). Nothing the app sends is read as a liveness result.
  ///
  /// [idempotencyKey] identifies the punch operation, not the attempt: when an earlier attempt
  /// for the same direction ended with an unknown outcome ([facePunchOutcomeUnknown]), retry
  /// with a NEW challenge and capture but the SAME key; the server then returns the original
  /// punch instead of recording a second one.
  Future<FacePunchResult> facePunchMe({
    required String direction,
    required String livenessSessionId,
    required List<List<int>> frames,
    required String idempotencyKey,
    PunchLocation? location,
    LocationFailure? locationError,
  }) =>
      _client.postMultipart(
        '/attendance/face-punches/me',
        buildForm: () => FormData()
          ..fields.addAll([
            MapEntry('direction', direction),
            MapEntry('liveness_session_id', livenessSessionId),
            MapEntry('idempotency_key', idempotencyKey),
            if (location != null) ...[
              MapEntry('location_latitude', '${location.latitude}'),
              MapEntry('location_longitude', '${location.longitude}'),
              MapEntry('location_accuracy_m', '${location.accuracyM}'),
              MapEntry('location_captured_at', location.capturedAt.toUtc().toIso8601String()),
            ] else if (locationError?.serverCode != null)
              MapEntry('location_error', locationError!.serverCode!),
          ])
          ..files.addAll([
            for (var i = 0; i < frames.length; i++)
              MapEntry('frames', MultipartFile.fromBytes(frames[i], filename: 'frame$i.jpg', contentType: DioMediaType('image', 'jpeg'))),
          ]),
        parse: (d) => FacePunchResult.fromJson(d as Map<String, dynamic>),
      );

  Future<AttendanceDay> getAttendanceDay(String id) =>
      _client.get('/attendance/days/$id', parse: (d) => AttendanceDay.fromJson(d as Map<String, dynamic>));

  /// `POST /attendance/days/{id}/recompute` — privileged (`ATTENDANCE.RECOMPUTE`), refused on a locked day.
  Future<AttendanceDay> recomputeAttendanceDay(String id) =>
      _client.post('/attendance/days/$id/recompute', parse: (d) => AttendanceDay.fromJson(d as Map<String, dynamic>));

  /// BUS-012 — HR confirms an approved full-day leave stands over punches on the same day.
  Future<AttendanceDay> keepLeaveOverPunches(String id, {required String reason}) => _client.post(
        '/attendance/days/$id/work-on-leave/keep-leave',
        body: {'reason': reason},
        parse: (d) => AttendanceDay.fromJson(d as Map<String, dynamic>),
      );

  /// Calculates the employee's attendance for the *business* "today" — the date is deliberately
  /// not sent; the server defaults it (a client-computed date would use the device's zone).
  Future<void> calculateToday(String employeeId) => _client.post('/attendance/days/calculate?employee_id=$employeeId', parse: (_) {});

  /// Newest first. The API returns up to 500 rows a page; this follows `hasNext` anyway (capped at
  /// 5 pages) so a long window can never be silently cut short.
  Future<List<Punch>> listPunches({required String employeeId, required String dateFrom, required String dateTo}) async {
    final all = <Punch>[];
    for (var page = 1; page <= 5; page++) {
      final env = await _client.getList(
        '/attendance/punches',
        query: PageQuery(page: page),
        filters: {'employee_id': employeeId, 'date_from': dateFrom, 'date_to': dateTo},
        parseItem: (d) => Punch.fromJson(d as Map<String, dynamic>),
      );
      all.addAll(env.data);
      if (env.pagination == null || !env.pagination!.hasNext) break;
    }
    return all;
  }

  /// `GET /attendance/breaks/day` — the break start/end events recorded for one employee-date.
  Future<List<BreakEvent>> listBreakEvents({required String employeeId, required String date}) => _client.get(
        '/attendance/breaks/day?employee_id=$employeeId&date=$date',
        parse: (d) => [for (final e in ((d as Map<String, dynamic>)['events'] as List? ?? const [])) BreakEvent.fromJson(e as Map<String, dynamic>)],
      );

  /// `POST /attendance/punches` (`ATTENDANCE.PUNCH_ON_BEHALF`) — [punchTimeUtcIso] is the UTC instant.
  Future<Punch> createPunchOnBehalf({required String employeeId, required String direction, required String punchTimeUtcIso, required String reference}) => _client.post(
        '/attendance/punches',
        body: {'employee_id': employeeId, 'punch_time': punchTimeUtcIso, 'direction': direction, 'reference': reference},
        parse: (d) => Punch.fromJson(d as Map<String, dynamic>),
      );

  /// `POST /attendance/punches/day-entries/preview`: what recording would do for each employee.
  Future<ManualDayResponse> previewDayEntries({required List<String> employeeIds, required String punchInAt, required String punchOutAt, required String reason}) => _client.post(
        '/attendance/punches/day-entries/preview',
        body: {'employee_ids': employeeIds, 'punch_in_at': punchInAt, 'punch_out_at': punchOutAt, 'reason': reason},
        parse: (d) => ManualDayResponse.fromJson(d as Map<String, dynamic>),
      );

  /// `POST /attendance/punches/day-entries`: records an IN and an OUT for each employee. The
  /// [idempotencyKey] is kept for the whole review so a retry after a network failure cannot record
  /// anyone twice.
  Future<ManualDayResponse> recordDayEntries({required List<String> employeeIds, required String punchInAt, required String punchOutAt, required String reason, required String idempotencyKey}) => _client.post(
        '/attendance/punches/day-entries',
        body: {'employee_ids': employeeIds, 'punch_in_at': punchInAt, 'punch_out_at': punchOutAt, 'reason': reason, 'idempotency_key': idempotencyKey},
        parse: (d) => ManualDayResponse.fromJson(d as Map<String, dynamic>),
      );

  Future<List<LeaveDayProjection>> listLeaveProjections({required String employeeId, required String dateFrom, required String dateTo}) => _client
      .getList('/leave-projections', filters: {'employee_id': employeeId, 'date_from': dateFrom, 'date_to': dateTo}, parseItem: (d) => LeaveDayProjection.fromJson(d as Map<String, dynamic>))
      .then((e) => e.data);

  // ---- HR face-enrollment admin (`/attendance/face-profiles/{employee_id}`) --------------------
  String _face(String employeeId) => '/attendance/face-profiles/$employeeId';

  Future<Map<String, dynamic>> getFaceProfileStatus(String employeeId) =>
      _client.get('${_face(employeeId)}/enrollment', parse: (d) => d as Map<String, dynamic>);
  Future<void> openFaceEnrollmentWindow(String employeeId) => _client.post('${_face(employeeId)}/enrollment-window', parse: (_) {});
  Future<void> cancelFaceEnrollmentWindow(String employeeId) => _client.delete('${_face(employeeId)}/enrollment-window', parse: (_) {});
  Future<void> approveFaceProfile(String employeeId) => _client.post('${_face(employeeId)}/approve', parse: (_) {});
  Future<void> rejectFaceProfile(String employeeId, {String? note, String? reasonCode}) => _client.post(
        '${_face(employeeId)}/reject',
        body: {'note': (note == null || note.isEmpty) ? null : note, if (reasonCode != null) 'reason_code': reasonCode},
        parse: (_) {},
      );
  /// Whose enrollment is not finished: [view] picks the list, one page at a time.
  Future<({List<FaceRosterEntry> items, int total})> listFaceRoster(FaceRosterView view, {int page = 1, int perPage = 50}) async {
    final env = await _client.getList(
      '/attendance/face-enrollment/roster',
      query: PageQuery(page: page, perPage: perPage),
      filters: {'view': view.code},
      parseItem: (d) => FaceRosterEntry.fromJson(d as Map<String, dynamic>),
    );
    return (items: env.data, total: env.pagination?.total ?? env.data.length);
  }

  /// Opens enrollment for several people (at most 100). The server answers person by person, so
  /// some can open while others are refused.
  Future<FaceBulkOpenResult> openFaceEnrollmentWindows(List<String> employeeIds) => _client.post(
        '/attendance/face-enrollment/windows',
        body: {'employee_ids': employeeIds},
        parse: (d) => FaceBulkOpenResult.fromJson(d as Map<String, dynamic>),
      );
  Future<void> revokeFaceProfile(String employeeId) => _client.delete(_face(employeeId), parse: (_) {});

  /// One of the photos under review (`front`, `left`, `right`), fetched through
  /// the API (auth + no-store) — they never have a URL of their own. Enrollments from before every
  /// angle was kept have only the front; the other angles answer 404.
  /// A server-built export (muster register or report) at [path], from `attendance_export.dart`.
  Future<DownloadedFile> downloadExport(String path) => _client.download(path);

  /// One employee's attendance statement for [month] (`YYYY-MM`) as `pdf`, `xlsx` or `csv`
  /// (web `statementPath`). The server only answers for people the caller may see.
  Future<DownloadedFile> downloadStatement(String employeeId, String month, {String format = 'pdf'}) =>
      _client.download('/attendance/employees/$employeeId/statement?month=$month&format=$format');

  Future<DownloadedFile> downloadFaceReviewPhoto(String employeeId, {String angle = 'front'}) =>
      _client.download(angle == 'front' ? '${_face(employeeId)}/review-photo' : '${_face(employeeId)}/review-photo?angle=$angle');

  /// The photo in the employee's documents, for HR to compare with. 404 when there is none.
  Future<DownloadedFile> downloadEmployeePhoto(String employeeId) => _client.download('/employees/$employeeId/documents/photo');

  Future<FaceEnrollmentStatus> getMyFaceEnrollment() => _client.get(
        '/attendance/face-enrollment/me',
        parse: (d) => FaceEnrollmentStatus.fromJson(d as Map<String, dynamic>),
      );

  /// Submits the three captures (keyed by [faceEnrollmentAngles]) inside an open window. The
  /// result waits for HR approval before it can be used to punch.
  ///
  /// The server spends up to `face_enrollment_provider_budget_seconds` (120 s) checking the photos
  /// and then still has to save the result, so the default 120 s transfer timeout could give up
  /// while the server went on to accept the enrollment. This upload waits longer.
  Future<void> submitFaceEnrollment({required Map<String, List<int>> photos, required bool consentConfirmed}) =>
      _client.postMultipart(
        '/attendance/face-enrollment/me',
        timeout: faceEnrollmentSubmitTimeout,
        buildForm: () => FormData.fromMap({
          'consent_confirmed': consentConfirmed ? 'true' : 'false',
          for (final angle in faceEnrollmentAngles)
            angle: MultipartFile.fromBytes(photos[angle]!, filename: '$angle.jpg', contentType: DioMediaType('image', 'jpeg')),
        }),
        parse: (_) {},
      );
}
