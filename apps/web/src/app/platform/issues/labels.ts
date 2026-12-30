import type { HealthCheck, Issue, IssueKind } from "@/lib/platform/api";

export const KIND: Record<IssueKind, string> = {
  server: "Server",
  job: "Background job",
  app: "Web or mobile app",
  email: "Email",
  slow: "Too slow",
};

const EVENT: Record<string, string> = {
  unhandled_exception: "Server crashed on a request",
  app_error: "A service was unavailable",
  http_exception: "Server error",
  db_error: "Database error",
  db_wait_timeout: "Database was busy",
  db_pool_exhausted: "Database was busy",
  db_deadlock: "Database was busy",
  db_serialization: "Database was busy",
  readiness_dependency_failed: "Database or Redis could not be reached",
  rate_limiter_unavailable: "Redis could not be reached",
  celery_task_failed: "Background job failed",
  celery_task_unknown: "Background job not recognised",
  celery_task_rejected: "Background job rejected",
  celery_task_dispatch_failed: "Background job could not be started",
  celery_fanout_incomplete: "Background job skipped some companies",
  "email.delivery.failed": "Email could not be sent",
  "email.outbox.dispatch_failed": "Email could not be queued",
  "automation.rule_failed": "Automation rule failed",
  "automation.rule_skipped": "Automation rule could not run",
  "automation.sweep_unhealthy": "Automation check did not finish",
  "attendance.day.calculate": "Attendance day could not be calculated",
  log_file_writes_dropped: "Some log lines were lost",
  log_writes_dropped: "Some log lines were lost",
};

const ERROR: Record<string, string> = {
  FACE_PROVIDER_FAILED: "Face service failed",
  FACE_PROVIDER_OUTAGE: "Face service is down",
  RATE_LIMITER_UNAVAILABLE: "Redis could not be reached",
  DATABASE_BUSY: "Database was busy",
};

/** A plain title. An event nobody has named yet still reads as words, never as nothing. */
export function issueTitle(issue: Issue): string {
  if (issue.kind === "slow") return "Took more than 30 seconds";
  if (issue.event === "client_error") {
    const app = issue.service === "mobile" ? "Mobile app" : "Web app";
    return issue.error?.startsWith("ApiError") ? `${app}: a request failed` : `${app} crashed`;
  }
  if (issue.event === "app_error" && issue.error && ERROR[issue.error]) return ERROR[issue.error]!;
  if (issue.event.startsWith("message:")) return `Error from ${issue.event.slice("message:".length)}`;
  const known = EVENT[issue.event];
  if (known) return known;
  const words = issue.event.replace(/[._]+/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function duration(seconds: number): string {
  if (seconds < 90) return `${Math.round(seconds)} seconds`;
  if (seconds < 5400) return `${Math.round(seconds / 60)} minutes`;
  if (seconds < 172_800) return `${Math.round(seconds / 3600)} hours`;
  return `${Math.round(seconds / 86_400)} days`;
}

const ago = (value: number | null, never: string) =>
  value === null ? never : `Last ran ${duration(value)} ago`;
const waiting = (value: number | null) => `${value ?? 0} waiting`;

/** Name and one-line state of a health check. */
export function healthText(check: HealthCheck): { label: string; detail: string } {
  const { key, value, status } = check;
  if (key.startsWith("queue_depth:")) {
    return { label: `Job queue: ${key.split(":")[1]!.replaceAll("_", " ")}`, detail: waiting(value) };
  }
  if (key.startsWith("queue_oldest_age:")) {
    return {
      label: `Oldest waiting job: ${key.split(":")[1]!.replaceAll("_", " ")}`,
      detail: value === null ? "Nothing waiting" : `Waiting ${duration(value)}`,
    };
  }
  const reachable = status === "ok" ? "Working" : "Cannot be reached";
  switch (key) {
    case "database":
      return { label: "Database", detail: reachable };
    case "redis":
      return { label: "Redis", detail: reachable };
    case "background_jobs":
      return { label: "Background jobs", detail: "Could not be checked" };
    case "scheduler_heartbeat":
      return { label: "Job scheduler", detail: ago(value, "Has not run") };
    case "automation_tick":
      return { label: "Automation: scheduled check", detail: ago(value, "Has not run") };
    case "automation_dispatched":
      return {
        label: "Automation: companies checked",
        detail: value === null ? "Not known yet" : `${value} in the last check`,
      };
    case "automation_completion":
      return { label: "Automation: last finished", detail: ago(value, "Has not finished once") };
    case "automation_continuing_idle":
      return {
        label: "Automation: long checks",
        detail: value === null ? "None in progress" : `Last moved ${duration(value)} ago`,
      };
    case "emails":
      return { label: "Emails", detail: "Could not be checked" };
    case "emails_late":
      return {
        label: "Emails waiting over 15 minutes",
        detail: value ? `${value} waiting` : "None",
      };
    case "emails_failed_24h":
      return { label: "Failed emails, last 24 hours", detail: value ? `${value} failed` : "None" };
    case "disk_used_percent":
      return { label: "Disk", detail: value === null ? "Could not be checked" : `${value}% used` };
    case "server_started":
      return {
        label: "Server last started",
        detail: check.at ? new Date(check.at).toLocaleString() : "Not known",
      };
    default:
      return { label: key.replace(/[._:]+/g, " "), detail: value === null ? "" : String(value) };
  }
}
