/** Mirrors `apps/api/src/hrms/modules/automation/schemas.py` (`/v1/automation/...`).
 *
 * Phase 1 has one channel (an in-app notification, followed by the existing push), so there is no
 * channel or action field anywhere in these shapes. */

export const AUTOMATION_PATH = "/automation";
export const AUTOMATION_VIEW = "AUTOMATION.VIEW";
export const AUTOMATION_MANAGE = "AUTOMATION.MANAGE";

export type RunStatus = "PENDING" | "RUNNING" | "SUCCEEDED" | "PARTIAL" | "FAILED" | "SKIPPED" | "DEAD";

export type ParamValue = string | number | boolean;
export type ParamValues = Record<string, ParamValue>;

export interface AutomationRule {
  id: string;
  template_code: string;
  template_version: number;
  enabled: boolean;
  params: ParamValues;
  /** Send back as `If-Match` on the next change. */
  version: number;
  updated_at: string;
  /** Saved under another template version than this build supports. The scheduler has switched it
   * off; an administrator reviews the settings and turns it on again. */
  outdated: boolean;
}

export interface LastRun {
  status: RunStatus;
  /** A calendar date, `YYYY-MM-DD`. */
  business_date: string;
  finished_at: string | null;
  /** Counts only, never people. Empty for a caller who may not see counts. */
  summary: Record<string, number | boolean | string>;
  /** Why the check did not run, e.g. `no_valid_company_timezone`. */
  skip_reason: string | null;
  /** `business_date` is then the UTC day a bad company time zone was noticed, not the company's
   * business date: show it as "noticed ... (UTC)". */
  date_is_utc_detection: boolean;
}

/** The slice of JSON Schema the parameter form understands. */
export interface ParamSchemaProperty {
  type?: string;
  title?: string;
  default?: ParamValue;
  minimum?: number;
  maximum?: number;
  pattern?: string;
}

export interface ParamSchema {
  properties?: Record<string, ParamSchemaProperty>;
}

export interface AutomationTemplate {
  code: string;
  version: number;
  title: string;
  description: string;
  category: string;
  notification_type: string;
  param_schema: ParamSchema;
  defaults: ParamValues;
  company_timezone: string;
  rule: AutomationRule | null;
  last_run: LastRun | null;
}

export interface DryRunItem {
  subject_type: string;
  subject_id: string;
  period: string;
  recipient_count: number;
  title: string;
  body: string;
}

export interface DryRunResult {
  business_date: string;
  total: number;
  truncated: boolean;
  items: DryRunItem[];
}

export interface AutomationExecution {
  id: string;
  template_code: string;
  /** `RULE` for a rule's daily run, otherwise what the rule acted on. */
  subject_type: string;
  subject_id: string | null;
  subject_name: string | null;
  business_date: string;
  status: RunStatus;
  attempt: number;
  skip_reason: string | null;
  failure_code: string | null;
  trace: Record<string, number | boolean | string>;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  /** As on `LastRun`: `business_date` is the UTC detection day, not a business date. */
  date_is_utc_detection: boolean;
}

export interface AutomationStats {
  days: number;
  by_status: Partial<Record<RunStatus, number>>;
  /** Template codes whose latest daily run failed, only partly finished, or could not run. */
  rules_needing_attention: string[];
  /** What the caller may see of runs. `full`: everything. `status`: each rule's last-run status
   * only (company-wide HR). `none`: rule settings only (branch-limited HR, branch managers). The
   * API refuses or omits the rest; the screen hides it. */
  visibility: "full" | "status" | "none";
}
