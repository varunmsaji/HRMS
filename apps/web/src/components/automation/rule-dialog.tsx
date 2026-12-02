"use client";

import { useMemo, useState } from "react";

import { FormField } from "@/components/common/form-field";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/api/client";
import { describeApiError, getFieldError, isApiError } from "@/lib/api/errors";
import { zoneLabel } from "@/lib/attendance/format";
import { previewHeadline, previewPartialNote } from "@/lib/automation/labels";
import {
  buildFields,
  initialValues,
  toPayload,
  validateValues,
  type FormErrors,
  type ParamField,
} from "@/lib/automation/params";
import {
  AUTOMATION_PATH,
  type AutomationRule,
  type AutomationTemplate,
  type DryRunResult,
  type ParamValue,
} from "@/lib/automation/types";

type FormValues = Record<string, ParamValue | "">;

interface RuleDialogProps {
  template: AutomationTemplate;
  /** Whether the caller may save. Someone who may only view can still preview. */
  canManage: boolean;
  /** Whether the caller may preview (see who would be told). The API refuses a branch-limited HR
   * administrator, so the button is not offered. */
  canPreview?: boolean;
  onClose: () => void;
  onSaved: (rule: AutomationRule) => void;
  /** Called when someone else changed the rule first, so the screen can reload it. */
  onStale: () => void;
}

/** Settings for one automation, generated from the template's parameter schema, with a preview
 * that shows what would be sent today without sending anything. */
export function RuleDialog({ template, canManage, canPreview = true, onClose, onSaved, onStale }: RuleDialogProps) {
  const fields = useMemo(() => buildFields(template.param_schema), [template.param_schema]);
  const [values, setValues] = useState<FormValues>(() =>
    initialValues(template.defaults, template.rule?.params),
  );
  const [errors, setErrors] = useState<FormErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState<"save" | "preview" | null>(null);
  const [preview, setPreview] = useState<DryRunResult | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);

  function set(name: string, value: ParamValue | "") {
    setValues((current) => ({ ...current, [name]: value }));
    setPreview(null);
  }

  function checked(): ReturnType<typeof toPayload> | null {
    const found = validateValues(fields, values);
    setErrors(found);
    return Object.keys(found).length ? null : toPayload(fields, values);
  }

  async function runPreview() {
    const params = checked();
    if (!params) return;
    setBusy("preview");
    setPreviewError(null);
    try {
      setPreview(
        await apiClient.post<DryRunResult>(`${AUTOMATION_PATH}/templates/${template.code}/dry-run`, {
          params,
        }),
      );
    } catch (err) {
      setPreview(null);
      setPreviewError(describeApiError(err));
    } finally {
      setBusy(null);
    }
  }

  async function save() {
    const params = checked();
    if (!params) return;
    setBusy("save");
    setFormError(null);
    try {
      const rule = await apiClient.put<AutomationRule>(
        `${AUTOMATION_PATH}/rules/${template.code}`,
        { params },
        template.rule ? { ifMatch: String(template.rule.version) } : undefined,
      );
      onSaved(rule);
    } catch (err) {
      if (isApiError(err) && err.code === "VERSION_CONFLICT") {
        setFormError("Someone else changed this automation while you were editing. The latest settings have been loaded.");
        onStale();
      } else if (isApiError(err) && err.details.length) {
        const mapped: FormErrors = {};
        for (const field of fields) {
          const message = getFieldError(err.details, field.name);
          if (message) mapped[field.name] = message;
        }
        setErrors(mapped);
        setFormError(Object.keys(mapped).length ? "Please fix the highlighted settings." : describeApiError(err));
      } else {
        setFormError(describeApiError(err));
      }
    } finally {
      setBusy(null);
    }
  }

  return (
    <Dialog open onOpenChange={(open) => (!open && busy === null ? onClose() : null)}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>{template.title}</DialogTitle>
          <DialogDescription>{template.description}</DialogDescription>
        </DialogHeader>

        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (canManage) void save();
          }}
          noValidate
        >
          {fields.map((field) => (
            <ParamInput
              key={field.name}
              field={field}
              value={values[field.name] ?? ""}
              error={errors[field.name]}
              disabled={!canManage || busy !== null}
              timezone={template.company_timezone}
              onChange={(value) => set(field.name, value)}
            />
          ))}
          {!canManage ? (
            <p className="text-xs text-foreground-secondary">
              {canPreview
                ? "You can look at these settings and preview them, but only an administrator can change them."
                : "You can look at these settings, but only an administrator can change them."}
            </p>
          ) : null}
          {formError ? (
            <p role="alert" className="text-sm text-danger">
              {formError}
            </p>
          ) : null}
        </form>

        {canPreview ? <PreviewPanel preview={preview} error={previewError} busy={busy === "preview"} /> : null}

        <DialogFooter>
          <Button type="button" variant="outline" onClick={onClose} disabled={busy !== null}>
            {canManage ? "Cancel" : "Close"}
          </Button>
          {canPreview ? (
            <Button type="button" variant="outline" onClick={() => void runPreview()} disabled={busy !== null}>
              {busy === "preview" ? "Checking…" : "Preview"}
            </Button>
          ) : null}
          {canManage ? (
            <Button type="button" onClick={() => void save()} disabled={busy !== null}>
              {busy === "save" ? "Saving…" : "Save"}
            </Button>
          ) : null}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function ParamInput({
  field,
  value,
  error,
  disabled,
  timezone,
  onChange,
}: {
  field: ParamField;
  value: ParamValue | "";
  error?: string;
  disabled: boolean;
  timezone: string;
  onChange: (value: ParamValue | "") => void;
}) {
  const id = `param-${field.name}`;
  if (field.kind === "boolean") {
    return (
      <div className="flex items-start gap-3">
        <Checkbox
          id={id}
          checked={value === true}
          disabled={disabled}
          onChange={(event) => onChange(event.target.checked)}
          className="mt-0.5"
        />
        <div>
          <label htmlFor={id} className="text-sm font-medium text-foreground">
            {field.label}
          </label>
          {field.help ? <p className="text-xs text-foreground-secondary">{field.help}</p> : null}
          {error ? (
            <p role="alert" className="text-xs font-medium text-danger">
              {error}
            </p>
          ) : null}
        </div>
      </div>
    );
  }
  if (field.kind === "time") {
    return (
      <FormField
        id={id}
        label={field.label}
        error={error}
        description={`${field.help ?? ""} Your company's time zone is ${zoneLabel(timezone)}. The check runs every 15 minutes, so it can start up to 15 minutes after this time.`.trim()}
      >
        <Input
          type="time"
          value={typeof value === "string" ? value : ""}
          disabled={disabled}
          onChange={(event) => onChange(event.target.value)}
        />
      </FormField>
    );
  }
  return (
    <FormField
      id={id}
      label={field.label}
      error={error}
      description={[field.help, rangeHint(field)].filter(Boolean).join(" ")}
    >
      <Input
        type="number"
        inputMode="numeric"
        min={field.min}
        max={field.max}
        value={value === "" ? "" : String(value)}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value === "" ? "" : Number(event.target.value))}
      />
    </FormField>
  );
}

function rangeHint(field: ParamField): string {
  if (field.min !== undefined && field.max !== undefined) return `Between ${field.min} and ${field.max}.`;
  return "";
}

/** What the automation would do today. Nothing has been sent or saved. */
export function PreviewPanel({
  preview,
  error,
  busy,
}: {
  preview: DryRunResult | null;
  error: string | null;
  busy: boolean;
}) {
  if (busy) return <p className="text-sm text-foreground-secondary">Checking who would be told…</p>;
  if (error) {
    return (
      <p role="alert" className="text-sm text-danger">
        {error}
      </p>
    );
  }
  if (!preview) return null;
  return (
    <section aria-label="Preview" className="space-y-2 rounded-md border border-border bg-surface-secondary/50 p-3">
      <p role="status" className="text-sm font-medium text-foreground">
        {previewHeadline(preview)}{" "}
        <span className="font-normal text-foreground-secondary">Nothing has been sent.</span>
      </p>
      {preview.items.length > 0 ? (
        <ul className="max-h-48 space-y-2 overflow-y-auto text-sm">
          {preview.items.map((item) => (
            <li key={`${item.subject_id}-${item.period}`} className="rounded border border-border bg-surface p-2">
              <p className="font-medium text-foreground">{item.title}</p>
              <p className="text-foreground-secondary">{item.body}</p>
              <p className="text-xs text-foreground-muted">
                To {item.recipient_count} {item.recipient_count === 1 ? "person" : "people"}
              </p>
            </li>
          ))}
        </ul>
      ) : null}
      {preview.truncated ? (
        <p className="text-xs text-foreground-secondary">
          Showing the first {preview.items.length} of {preview.total_exact === false ? "at least " : ""}
          {preview.total}.
        </p>
      ) : null}
      {previewPartialNote(preview) ? (
        <p role="note" className="text-xs text-foreground-secondary">
          {previewPartialNote(preview)}
        </p>
      ) : null}
    </section>
  );
}
