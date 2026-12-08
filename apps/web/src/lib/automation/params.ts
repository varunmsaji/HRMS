import type { ParamSchema, ParamValue, ParamValues } from "@/lib/automation/types";

/** One editable setting, derived from a template's parameter schema. The form is generated from
 * the schema, so adding a template needs no web change unless it adds a new kind of setting. */
export interface ParamField {
  name: string;
  label: string;
  help?: string;
  kind: "integer" | "boolean" | "time";
  min?: number;
  max?: number;
}

/** Wording for the settings that exist today. An unknown name falls back to a readable version of
 * the name, so a new template still renders. */
const COPY: Record<string, { label: string; help?: string }> = {
  local_time: { label: "Run after", help: "Time of day, in your company's time zone." },
  lookback_days: {
    label: "Look back (days)",
    help: "How many recent days to check. Today is never included.",
  },
  notify_employee: { label: "Tell the employee" },
  notify_manager: { label: "Tell their reporting manager" },
  include_same_weekday: {
    label: "Also flag the same weekday missed again and again",
    help: "For example someone absent on three Mondays.",
  },
  min_age_days: {
    label: "Remind after waiting (days)",
    help: "A request must have been waiting at least this long.",
  },
  include_leave: { label: "Leave requests" },
  include_overtime: { label: "Overtime requests" },
  include_regularization: { label: "Attendance correction requests" },
  lead_days: {
    label: "Remind this many days before (days)",
    help: "A second note is sent once if the end date passes and they are still on probation.",
  },
};

function humanize(name: string): string {
  const spaced = name.replace(/_/g, " ").trim();
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

export function buildFields(schema: ParamSchema): ParamField[] {
  const fields: ParamField[] = [];
  for (const [name, prop] of Object.entries(schema.properties ?? {})) {
    const copy = COPY[name];
    const label = copy?.label ?? humanize(name);
    const help = copy?.help;
    if (prop.type === "boolean") {
      fields.push({ name, label, help, kind: "boolean" });
    } else if (prop.type === "integer") {
      fields.push({ name, label, help, kind: "integer", min: prop.minimum, max: prop.maximum });
    } else if (prop.type === "string" && prop.pattern && /\[0-5\]\\d/.test(prop.pattern)) {
      fields.push({ name, label, help, kind: "time" });
    }
    // Anything else is not editable here. Its saved value is still sent back unchanged.
  }
  // The run time comes first: it is the one setting every automation has.
  return fields.sort((a, b) => Number(b.name === "local_time") - Number(a.name === "local_time"));
}

/** The values to start the form with: the saved rule's, over the template's defaults. */
export function initialValues(defaults: ParamValues, saved: ParamValues | null | undefined): ParamValues {
  return { ...defaults, ...(saved ?? {}) };
}

export type FormErrors = Record<string, string>;

/** Client-side checks, so the common mistakes do not need a round trip. The server validates the
 * same rules again and is the authority. Numbers stay as typed text while editing. */
export function validateValues(fields: ParamField[], values: Record<string, ParamValue | "">): FormErrors {
  const errors: FormErrors = {};
  for (const field of fields) {
    const raw = values[field.name];
    if (field.kind === "integer") {
      const n = typeof raw === "number" ? raw : Number(raw);
      if (raw === "" || raw === undefined || !Number.isInteger(n)) {
        errors[field.name] = "Enter a whole number.";
      } else if (field.min !== undefined && n < field.min) {
        errors[field.name] = `Must be at least ${field.min}.`;
      } else if (field.max !== undefined && n > field.max) {
        errors[field.name] = `Must be at most ${field.max}.`;
      }
    } else if (field.kind === "time") {
      if (typeof raw !== "string" || !/^([01]\d|2[0-3]):[0-5]\d$/.test(raw)) {
        errors[field.name] = "Choose a time.";
      }
    }
  }
  return errors;
}

/** The payload to send: numbers as numbers, everything else as it is. */
export function toPayload(fields: ParamField[], values: Record<string, ParamValue | "">): ParamValues {
  const out: ParamValues = {};
  for (const [name, value] of Object.entries(values)) {
    if (value === "") continue;
    const field = fields.find((f) => f.name === name);
    out[name] = field?.kind === "integer" ? Number(value) : (value as ParamValue);
  }
  return out;
}

export function sameValues(a: ParamValues, b: ParamValues): boolean {
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
  for (const key of keys) {
    if (a[key] !== b[key]) return false;
  }
  return true;
}
