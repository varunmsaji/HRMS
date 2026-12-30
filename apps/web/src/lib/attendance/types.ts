/** Mirrors `hrms.modules.attendance.schemas` (W4) — Punch and AttendanceDay shapes only.
 * Policy schemas already live in `lib/attendance-policy/types.ts` (W3). */

export const PUNCH_DIRECTIONS = ["IN", "OUT"] as const;
export type PunchDirection = (typeof PUNCH_DIRECTIONS)[number];

export const PUNCH_SOURCES = ["WEB", "MOBILE", "DEVICE", "IMPORT", "ADMIN", "API"] as const;
export type PunchSource = (typeof PUNCH_SOURCES)[number];

export interface Punch {
  id: string;
  company_id: string;
  employee_id: string;
  punch_time: string;
  direction: PunchDirection;
  source: PunchSource;
  idempotency_key: string | null;
  recorded_by_user_id: string | null;
  reference: string | null;
  /** The workplace the punch was made at; null when the location was not checked or not inside one. */
  workplace_branch_id?: string | null;
  workplace_name?: string | null;
  created_at: string;
}

/** `POST /attendance/punches/day-entries[/preview]` — HR marks an IN and an OUT for up to
 * `MANUAL_DAY_MAX_EMPLOYEES` employees in one step. */
export const MANUAL_DAY_MAX_EMPLOYEES = 50;
/** The server refuses a longer IN→OUT span. */
export const MANUAL_DAY_MAX_SPAN_HOURS = 20;

export interface ManualDayEntryInput {
  employee_ids: string[];
  punch_in_at: string;
  punch_out_at: string;
  reason: string;
  idempotency_key?: string;
}

/** `READY` — preview only, would be recorded. `RECORDED` — both punches stored. `BLOCKED` —
 * nothing stored for this employee; `code`/`message` say why. */
export type ManualDayOutcome = "READY" | "RECORDED" | "BLOCKED";

export interface ManualDayEntryResult {
  employee_id: string;
  outcome: ManualDayOutcome;
  code: string | null;
  message: string | null;
  replayed: boolean;
  existing_punches: Punch[];
  punches: Punch[];
}

export interface ManualDayEntryResponse {
  punch_in_at: string;
  punch_out_at: string;
  ready_count: number;
  recorded_count: number;
  blocked_count: number;
  results: ManualDayEntryResult[];
}

export interface PunchCreateInput {
  employee_id?: string;
  punch_time?: string;
  direction: PunchDirection;
  source?: PunchSource;
  reference?: string;
  idempotency_key?: string;
}

/** `attendance_day.attendance_status` — architecture §17/WD-07. Late/OT/regularized are
 * separate boolean flags on the row, not folded into this enum. */
export const ATTENDANCE_STATUSES = [
  "NOT_JOINED",
  "EXITED",
  "NOT_EXPECTED",
  "PRESENT",
  "HALF_DAY",
  "ABSENT",
  "LEAVE",
  "ON_DUTY",
  "WFH",
  "INCOMPLETE",
  "CONFIG_ERROR",
] as const;
export type AttendanceStatus = (typeof ATTENDANCE_STATUSES)[number];

/** `work_calendar` day classification (W1, `organisation.calendar_resolution`) — carried onto
 * the day so OT/payroll can read it without re-resolving the calendar. */
export const CALENDAR_DAY_TYPES = [
  "WORKING",
  "WEEKLY_OFF",
  "HOLIDAY",
  "SPECIAL_WORKING",
  "SHUTDOWN",
] as const;
export type CalendarDayType = (typeof CALENDAR_DAY_TYPES)[number];

export interface AttendanceBreak {
  id: string;
  attendance_day_id: string;
  shift_break_id: string | null;
  break_start: string | null;
  break_end: string | null;
  minutes: number;
  is_paid: boolean;
  is_excess: boolean;
}

/** How a screen names and colours a day. Computed by the API from the stored row. */
export interface AttendanceDayDisplay {
  code: string;
  label: string;
  tone: string;
  glyph: string;
  provisional: boolean;
}

/** Why a day has its result (R-C01..C03). Written by the API from the stored day and the policy
 * in force; screens show it and never work it out. Only the single-day read carries it. */
export interface AttendanceDayExplanation {
  verdict: { status: string; label: string; tone: string };
  reason: string;
  facts: { key: string; label: string; value: string }[];
  rules_applied: string[];
  pay: { paid: string | null; unpaid: string | null; leave: string | null; label: string };
  overtime: { found_min: number; approved_min: number; pending_min: number; class_label: string | null } | null;
  action: { kind: string; deadline: string | null; consequence: string } | null;
  provisional: boolean;
}

export interface AttendanceDay {
  id: string;
  company_id: string;
  employee_id: string;
  attendance_date: string;
  timezone: string;

  shift_id: string | null;
  shift_version_id: string | null;
  work_calendar_id: string | null;
  attendance_policy_version_id: string | null;
  overtime_policy_version_id: string | null;
  regularization_policy_version_id: string | null;

  calendar_day_type: CalendarDayType | null;
  holiday_name: string | null;
  holiday_on_weekly_off: boolean;

  scheduled_start: string | null;
  scheduled_end: string | null;
  scheduled_minutes: number | null;

  actual_first_in: string | null;
  actual_last_out: string | null;
  worked_minutes: number;
  unpaid_break_minutes: number;
  paid_break_minutes: number;
  excess_break_minutes: number;

  attendance_status: AttendanceStatus;
  late_minutes: number;
  early_departure_minutes: number;
  late_classification: string | null;
  early_departure_classification: string | null;
  missing_punch: boolean;
  auto_closed: boolean;

  is_late: boolean;
  is_early_out: boolean;
  is_overtime: boolean;
  is_regularized: boolean;
  is_pending_approval: boolean;
  worked_on_holiday: boolean;
  worked_on_weekly_off: boolean;
  work_on_leave_flagged: boolean;
  /** BUS-012 — `KEEP_LEAVE` once HR confirmed the leave stands over the punches. */
  work_on_leave_resolution: "KEEP_LEAVE" | null;
  work_on_leave_resolution_reason: string | null;
  work_on_leave_resolved_by: string | null;
  work_on_leave_resolved_at: string | null;
  is_core_hours_breach: boolean;
  on_duty: boolean;
  on_duty_regularization_id: string | null;

  paid_day_fraction: string;
  leave_fraction: string;
  weekly_off_fraction: string;
  unpaid_off_fraction: string;
  lop_fraction: string;

  ot_minutes_detected: number;
  ot_minutes_approved: number;
  ot_pending: boolean;
  ot_classification: string | null;
  ot_day_class: string | null;
  comp_off_minutes_earned: number;

  calculation_version: number;
  computation_snapshot: Record<string, unknown> | null;
  calculated_at: string | null;
  /** The backend's name, tone and glyph for the day (R-B02). Absent on an older API. */
  display?: AttendanceDayDisplay | null;
  /** Why the day has this result. Absent on lists and on an older API. */
  explanation?: AttendanceDayExplanation | null;

  is_locked: boolean;
  locked_at: string | null;
  locked_by: string | null;

  breaks: AttendanceBreak[];

  created_at: string;
  updated_at: string;
}

/** Labels + tone for `attendance_status` badges — display-only, not a second source of truth. */
export const ATTENDANCE_STATUS_LABELS: Record<AttendanceStatus, string> = {
  NOT_JOINED: "Not joined",
  EXITED: "Exited",
  NOT_EXPECTED: "Not expected",
  PRESENT: "Present",
  HALF_DAY: "Half day",
  ABSENT: "Absent",
  LEAVE: "On leave",
  ON_DUTY: "On duty",
  WFH: "WFH",
  INCOMPLETE: "Incomplete",
  CONFIG_ERROR: "Config error",
};

export type FaceProfileStatus = "PENDING_APPROVAL" | "ENROLLED" | "REJECTED" | "REVOKED";

/** A face profile — enrollment and review state only, never biometric data. */
export interface FaceProfile {
  id: string;
  employee_id: string;
  provider: string;
  status: FaceProfileStatus;
  reference_photo_count: number;
  consent_recorded_at: string;
  enrolled_at: string;
  enrolled_by_user_id: string | null;
  has_review_photo: boolean;
  reviewed_at: string | null;
  reviewed_by_user_id: string | null;
  review_note: string | null;
  /** With REJECTED: HR's reason code (see `FACE_REJECT_REASONS`), or null when none was given. */
  review_reason_code?: string | null;
  revoked_at: string | null;
  revoked_by_user_id: string | null;
}

/** One photo of a face scan. A null result means that check did not run on this photo. */
export interface FaceScanPhoto {
  number: number;
  live_result: string | null;
  live_problem: string | null;
  live_score: string | null;
  match_result: string | null;
  similarity: string | null;
}

/** One attempt to punch with a face: results and scores only, never a photo. */
export interface FaceScan {
  id: string;
  employee_id: string;
  employee_name: string;
  scanned_at: string;
  direction: "IN" | "OUT" | null;
  result: string;
  /** The face service or our own check failed; not the employee's doing. */
  service_problem: boolean;
  provider_down: boolean;
  similarity: string | null;
  live_score: string | null;
  punch_id: string | null;
  photos: FaceScanPhoto[];
}

/** A one-time, HR-opened window in which the employee self-enrolls from the mobile app. */
export interface FaceEnrollmentWindow {
  id: string;
  employee_id: string;
  status: "OPEN" | "USED" | "CANCELLED" | "EXPIRED";
  opened_by_user_id: string | null;
  opened_at: string;
  expires_at: string;
  /** Only on the response to an HR initiation. QUEUED = an email is in the outbox (not proof of
   * delivery); NOT_SUPPORTED = no usable email; FAILED = could not be queued. */
  notification_status?: "QUEUED" | "NOT_SUPPORTED" | "FAILED" | null;
}

/** `GET /v1/attendance/face-profiles/{employee_id}/enrollment`. `open_window` is set only while
 * a window is OPEN and unexpired. */
export interface FaceEnrollmentStatus {
  profile: FaceProfile | null;
  open_window: FaceEnrollmentWindow | null;
  /** Derived server-side; the one answer to "where is this employee in enrollment". */
  enrollment_state?: FaceEnrollmentState;
  company_requires_enrollment?: boolean;
  /** While a window is open: rejected submits it still allows (null otherwise / older server). */
  attempts_remaining?: number | null;
  max_attempts?: number | null;
  /** Outside companies that face photos can be sent to; empty when only our servers check them. */
  photo_recipients?: string[];
}

/** `GET /v1/attendance/face-enrollment/roster` — one person whose face enrollment is not finished. */
export interface FaceRosterEntry {
  employee_id: string;
  employee_code: string;
  employee_name: string;
  enrollment_state: FaceEnrollmentState;
  /** False until they set up their login; nobody can enroll without one. */
  has_login: boolean;
  /** When the current window closes, or when the last one lapsed. */
  window_expires_at: string | null;
  tries_used_up: boolean;
  /** When the photos waiting for approval were sent; null in the other lists. */
  submitted_at?: string | null;
}

/** `PENDING_APPROVAL`: photos sent, HR has to decide (longest wait first). `NEEDS_OPENING`: cannot
 * start until HR opens it. `OPEN`: can enroll now and has not yet. */
export type FaceRosterView = "PENDING_APPROVAL" | "NEEDS_OPENING" | "OPEN";

/** `POST /v1/attendance/face-enrollment/windows` — the outcome, person by person. */
export interface FaceBulkOpenResult {
  opened: number;
  results: {
    employee_id: string;
    opened: boolean;
    code: string | null;
    message: string | null;
    notification_status: "QUEUED" | "NOT_SUPPORTED" | "FAILED" | null;
  }[];
}

export type FaceEnrollmentState =
  | "NOT_ENROLLED"
  | "ENROLLMENT_AVAILABLE"
  | "PENDING_APPROVAL"
  | "ENROLLED"
  | "REJECTED"
  | "REVOKED";

export const FACE_ENROLLMENT_STATE_LABEL: Record<FaceEnrollmentState, string> = {
  NOT_ENROLLED: "Not enrolled",
  ENROLLMENT_AVAILABLE: "Enrollment open",
  PENDING_APPROVAL: "Awaiting approval",
  ENROLLED: "Enrolled",
  REJECTED: "Rejected",
  REVOKED: "Revoked",
};

/** `GET/PUT /v1/attendance/face-enrollment-policy`. */
export interface FaceEnrollmentPolicy {
  require_enrollment_on_onboarding: boolean;
}

/** `GET /v1/attendance/punch-changes` — one punch a person added, replaced or dismissed by hand,
 * or a check-in the employee made without a face check while the face service was down (`UNVERIFIED`).
 * Read-only history: who did it (`changed_by_name`), when (`changed_at`) and the reason given. */
export type PunchChangeKind = "ADDED" | "REPLACED" | "DISMISSED" | "UNVERIFIED";

export interface PunchChange {
  id: string;
  kind: PunchChangeKind;
  employee_id: string;
  employee_name: string | null;
  punch_id: string;
  direction: PunchDirection;
  /** The punch that was added / the replacement / the one dismissed. */
  punch_time: string;
  source: "ADMIN" | "REGULARIZATION" | "WEB";
  reason: string | null;
  /** `REPLACED` only — the wrong punch that no longer counts. */
  replaced_punch_time: string | null;
  replaced_direction: PunchDirection | null;
  regularization_request_id: string | null;
  /** Regularization only: who raised the request (`changed_by_name` approved it). */
  requested_by_name: string | null;
  changed_by_user_id: string | null;
  changed_by_name: string | null;
  changed_at: string;
}
