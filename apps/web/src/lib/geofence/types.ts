export interface GeofenceWorkplace {
  branch_id: string;
  name: string;
  code: string | null;
  is_active: boolean;
  latitude: number | null;
  longitude: number | null;
  radius_m: number | null;
  configured: boolean;
  assigned_employee_count: number;
  authorized_employee_count: number;
}

/** Decided by the server from the company's date, so the browser never works out "today". */
export type WorkplaceStatus = "ACTIVE" | "UPCOMING" | "EXPIRED";

export interface WorkplaceAuthorization {
  id: string;
  employee_id: string;
  branch_id: string;
  /** Inclusive company dates (YYYY-MM-DD); null = no start / no end. */
  effective_from: string | null;
  effective_to: string | null;
  status: WorkplaceStatus;
  created_by_user_id: string | null;
  created_at: string;
}

/** One workplace an employee may punch at (`GET /attendance/employees/{id}/workplaces`). */
export interface EmployeeWorkplace {
  branch_id: string;
  name: string;
  city: string | null;
  address_line1: string | null;
  is_assigned_branch: boolean;
  authorization_id: string | null;
  effective_from: string | null;
  effective_to: string | null;
  status: WorkplaceStatus;
  usable: boolean;
}

export interface EmployeeWorkplaces {
  mode: string;
  workplaces: EmployeeWorkplace[];
}

export interface EmployeeWithoutWorkplace {
  employee_id: string;
  employee_code: string;
  name: string;
  reason: "NO_WORKPLACE" | "WORKPLACE_NOT_USABLE";
  mode: string;
}

export interface BulkAssignResult {
  created: number;
  renewed: number;
  unchanged: number;
}

/** What a bulk assignment did. Workplaces someone already had are left alone, dates included. */
export function describeBulkResult({ created, renewed, unchanged }: BulkAssignResult): string {
  const parts = [
    created ? `${created} added` : "",
    renewed ? `${renewed} renewed` : "",
    unchanged ? `${unchanged} already in place (dates not changed)` : "",
  ].filter(Boolean);
  return `Workplaces: ${parts.join(", ")}.`;
}

export const WORKPLACE_STATUS_LABELS: Record<WorkplaceStatus, string> = {
  ACTIVE: "Active",
  UPCOMING: "Not started",
  EXPIRED: "Ended",
};

/** "No end date", "From 1 Jan", "Until 5 Jan" or "1 Jan to 5 Jan", with `format` applied to each date. */
export function workplacePeriod(
  from: string | null,
  to: string | null,
  format: (iso: string) => string,
): string {
  if (from && to) return from === to ? format(from) : `${format(from)} to ${format(to)}`;
  if (from) return `From ${format(from)}`;
  if (to) return `Until ${format(to)}`;
  return "No end date";
}

export interface GeofenceAttempt {
  id: string;
  employee_id: string;
  punch_id: string | null;
  direction: string;
  source: string;
  mode: string;
  outcome: string;
  accepted: boolean;
  branch_id: string | null;
  /** The workplace nearest to the reported position, not necessarily one the employee was in. */
  workplace_name?: string | null;
  distance_m: string | null;
  radius_m: string | null;
  accuracy_m: string | null;
  latitude: string | null;
  longitude: string | null;
  captured_at: string | null;
  client_error: string | null;
  created_at: string;
}

/** Plain-language reading of an attempt outcome for HR reviewers. */
export const OUTCOME_LABELS: Record<string, string> = {
  INSIDE: "Inside the workplace",
  OUTSIDE_GEOFENCE: "Outside the workplace",
  OUTSIDE_GEOFENCE_UNCERTAIN: "Just outside, GPS too imprecise to be sure",
  LOCATION_TOO_INACCURATE: "GPS accuracy too poor",
  LOCATION_STALE: "Location reading too old",
  LOCATION_INVALID: "Location reading invalid",
  LOCATION_REQUIRED: "No location sent",
  LOCATION_UNAVAILABLE_CLIENT: "Phone could not provide a location",
  NO_APPLICABLE_WORKPLACE: "No approved workplace configured",
  NOT_PROVIDED: "No location sent (optional mode)",
};

export function outcomeLabel(outcome: string): string {
  return OUTCOME_LABELS[outcome] ?? outcome;
}

/** A geofence is only usable when it has coordinates and a radius. */
export function isUsableGeofence(workplace: GeofenceWorkplace): boolean {
  return workplace.is_active && workplace.configured;
}

/** External map link (no mapping library or paid provider is bundled). */
export function mapLink(latitude: number, longitude: number): string {
  return `https://www.openstreetmap.org/?mlat=${latitude}&mlon=${longitude}#map=18/${latitude}/${longitude}`;
}

export function formatMetres(value: string | number | null): string {
  if (value === null || value === undefined || value === "") return "—";
  const n = Number(value);
  return Number.isFinite(n) ? `${Math.round(n)} m` : "—";
}
