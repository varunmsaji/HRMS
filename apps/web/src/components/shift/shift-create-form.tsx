"use client";

import { AlertTriangle, Check, Clock, Moon } from "lucide-react";
import type { ReactNode } from "react";

import { FormField } from "@/components/common/form-field";
import { ShiftBreaksEditor } from "@/components/shift/shift-breaks-editor";
import { TimeInput } from "@/components/shift/time-input";
import { Badge } from "@/components/ui/badge";
import { DateInput } from "@/components/ui/date-input";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import {
  addMinutes,
  computeShiftBreakdown,
  formatMinutes,
  shiftDurationMinutes,
} from "@/lib/shift/breakdown";
import type { ShiftTemplate } from "@/lib/shift/templates";
import { formatTime12 } from "@/lib/shift/time12";
import type { ShiftFormErrors, ShiftFormValues } from "@/lib/shift/validate-shift";
import type {
  ShiftVersionFormErrors,
  ShiftVersionFormValues,
} from "@/lib/shift/validate-shift-version";
import { formatCompanyDate } from "@/lib/dates/company-date";
import { useCompanyDatePattern } from "@/lib/dates/use-company-date";
import { DEFAULT_TIMEZONE, useAllowedTimezones } from "@/lib/timezones";
import { cn } from "@/lib/utils";

/** True when a fixed shift's end time is on the next calendar day (e.g. 10 PM to 6 AM). */
export function crossesMidnight(start: string, end: string): boolean {
  const total = shiftDurationMinutes(start, end);
  if (total === null) return false;
  return start > end;
}

interface ShiftCreateFormProps {
  templates: ShiftTemplate[];
  templateKey: string;
  onTemplateChange: (key: string) => void;
  identity: ShiftFormValues;
  identityErrors: ShiftFormErrors;
  onIdentityChange: (values: ShiftFormValues) => void;
  schedule: ShiftVersionFormValues;
  scheduleErrors: ShiftVersionFormErrors;
  onScheduleChange: (values: ShiftVersionFormValues) => void;
}

/**
 * Create-only form for a new fixed shift: name, timings, breaks and options in one place.
 *
 * Kept separate from `ShiftVersionForm`, which the shift detail page still uses to edit
 * versions (including legacy flexible and split schedules). New shifts are always FIXED, so
 * there is no schedule-type choice here; the type comes from the template.
 */
export function ShiftCreateForm({
  templates,
  templateKey,
  onTemplateChange,
  identity,
  identityErrors,
  onIdentityChange,
  schedule,
  scheduleErrors,
  onScheduleChange,
}: ShiftCreateFormProps) {
  const timezones = useAllowedTimezones(schedule.timezone);

  function update<K extends keyof ShiftVersionFormValues>(
    key: K,
    value: ShiftVersionFormValues[K],
  ) {
    onScheduleChange({ ...schedule, [key]: value });
  }

  const duration = shiftDurationMinutes(schedule.startTime, schedule.endTime);
  const overnight = crossesMidnight(schedule.startTime, schedule.endTime);
  const advancedHasError = Boolean(scheduleErrors.shiftType);

  return (
    <div className="space-y-8">
      <Step number={1} title="Start from">
        <div
          className="grid gap-2 sm:grid-cols-2"
          role="radiogroup"
          aria-label="Start from"
        >
          {templates.map((template) => {
            const selected = templateKey === template.key;
            return (
              <label
                key={template.key}
                className={cn(
                  "relative flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-colors",
                  "has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring",
                  selected
                    ? "border-primary bg-primary-subtle"
                    : "border-border hover:border-primary/40",
                )}
              >
                <input
                  type="radio"
                  name="shift-template"
                  className="sr-only"
                  checked={selected}
                  onChange={() => onTemplateChange(template.key)}
                />
                <span
                  aria-hidden="true"
                  className={cn(
                    "mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border",
                    selected
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-border bg-surface",
                  )}
                >
                  {selected ? <Check className="h-3 w-3" /> : null}
                </span>
                <span>
                  <span className="block text-sm font-medium text-foreground">
                    {template.label}
                  </span>
                  <span className="block text-xs text-foreground-secondary">
                    {template.description}
                  </span>
                </span>
              </label>
            );
          })}
        </div>
      </Step>

      <Step number={2} title="Name and start date">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <FormField
            id="create-name"
            label="Shift name"
            required
            error={identityErrors.name}
          >
            <Input
              value={identity.name}
              placeholder="e.g. General shift"
              onChange={(e) => onIdentityChange({ ...identity, name: e.target.value })}
            />
          </FormField>
          <FormField
            id="effective-from"
            label="Effective from"
            required
            description="The first day this schedule applies."
            error={scheduleErrors.effectiveFrom}
          >
            <DateInput
              value={schedule.effectiveFrom}
              onChange={(e) => update("effectiveFrom", e.target.value)}
            />
          </FormField>
        </div>
      </Step>

      <Step
        number={3}
        title="Timings"
        hint="A shift that ends after midnight is detected from its times; there is nothing extra to set."
      >
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <FormField
            id="start-time"
            label="Start time"
            required
            error={scheduleErrors.startTime}
          >
            <TimeInput
              id="start-time"
              value={schedule.startTime}
              onChange={(v) => update("startTime", v)}
            />
          </FormField>
          <FormField
            id="end-time"
            label="End time"
            required
            error={scheduleErrors.endTime}
          >
            <TimeInput
              id="end-time"
              value={schedule.endTime}
              onChange={(v) => update("endTime", v)}
            />
          </FormField>
          <FormField
            id="shift-duration"
            label="Length (hours)"
            description="Change this to move the end time."
          >
            <Input
              type="number"
              min={0.5}
              max={23.5}
              step={0.5}
              value={duration === null ? "" : String(duration / 60)}
              onChange={(e) => {
                const hours = Number(e.target.value);
                const end = addMinutes(schedule.startTime, Math.round(hours * 60));
                if (end && hours > 0 && hours < 24) update("endTime", end);
              }}
            />
          </FormField>
          {overnight ? (
            <p className="flex items-start gap-2 self-end rounded-md border border-info-border bg-info-subtle p-2.5 text-xs text-info">
              <Moon className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              Ends the next day at {formatTime12(schedule.endTime)}.
            </p>
          ) : null}
        </div>
      </Step>

      <Step number={4} title="Breaks">
        <ShiftBreaksEditor
          breaks={schedule.breaks}
          shiftStart={schedule.startTime}
          shiftEnd={schedule.endTime}
          errors={scheduleErrors.breakRows}
          onChange={(breaks) => update("breaks", breaks)}
        />
        {scheduleErrors.breaks ? (
          <p role="alert" className="mt-2 text-sm text-danger">
            {scheduleErrors.breaks}
          </p>
        ) : null}
      </Step>

      <Step number={5} title="Options">
        <div className="space-y-3">
          <CheckRow
            checked={schedule.isOtEligible}
            onChange={(v) => update("isOtEligible", v)}
            label="Overtime eligible"
            description="Time worked beyond this shift can count as overtime."
          />
          <CheckRow
            checked={schedule.isNightShift}
            onChange={(v) => update("isNightShift", v)}
            label="Night shift"
            description={
              overnight && !schedule.isNightShift
                ? "This shift runs past midnight. Tick this if overtime on it should count as night overtime."
                : "Only marks overtime on this shift as night overtime. It does not change when the shift runs."
            }
          />
        </div>

        <details
          open={advancedHasError || undefined}
          className="mt-4 rounded-md border border-border"
        >
          <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-foreground">
            Advanced settings
          </summary>
          <div className="space-y-4 border-t border-border p-4">
            <FormField
              id="timezone"
              label="Timezone"
              description="Leave unset to inherit the branch's (or company's) timezone."
            >
              <NativeSelect
                value={schedule.timezone}
                onChange={(e) => update("timezone", e.target.value)}
              >
                <option value={DEFAULT_TIMEZONE}>
                  Asia/Kolkata (Indian Standard Time, IST)
                </option>
                <option value="">Inherit from branch/company</option>
                {timezones
                  .filter((tz) => tz !== DEFAULT_TIMEZONE)
                  .map((tz) => (
                    <option key={tz} value={tz}>
                      {tz}
                    </option>
                  ))}
              </NativeSelect>
            </FormField>
            <div className="space-y-3">
              <CheckRow
                checked={schedule.operatesOnHoliday}
                onChange={(v) => update("operatesOnHoliday", v)}
                label="Operates on holidays"
              />
              <CheckRow
                checked={schedule.operatesOnWeeklyOff}
                onChange={(v) => update("operatesOnWeeklyOff", v)}
                label="Operates on weekly-off days"
              />
            </div>
            {scheduleErrors.shiftType ? (
              <p role="alert" className="text-sm text-danger">
                {scheduleErrors.shiftType}
              </p>
            ) : null}
          </div>
        </details>
      </Step>
    </div>
  );
}

const SEGMENT_STYLE = {
  work: "bg-primary",
  "paid-break": "bg-amber-400",
  "unpaid-break": "bg-sky-300",
} as const;

/** Compact, always-visible summary of the shift being created. Updates as the form changes. */
export function ShiftCreatePreview({
  identity,
  schedule,
  errorCount,
}: {
  identity: ShiftFormValues;
  schedule: ShiftVersionFormValues;
  errorCount: number;
}) {
  const datePattern = useCompanyDatePattern();
  const breakdown = computeShiftBreakdown(schedule);
  const overnight = crossesMidnight(schedule.startTime, schedule.endTime);
  const name = identity.name.trim();

  const startMin = breakdown
    ? Number(schedule.startTime.slice(0, 2)) * 60 + Number(schedule.startTime.slice(3, 5))
    : 0;
  const clock = (offset: number) => {
    const t = (startMin + offset) % 1440;
    return formatTime12(
      `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`,
    );
  };

  return (
    <aside
      aria-label="Shift preview"
      className="space-y-4 rounded-lg border border-border bg-muted/40 p-4"
    >
      <div>
        <p className="text-xs font-medium uppercase tracking-wide text-foreground-muted">
          Preview
        </p>
        <p
          className={cn(
            "mt-1 truncate text-base font-semibold",
            name ? "text-foreground" : "text-foreground-muted",
          )}
        >
          {name || "Untitled shift"}
        </p>
      </div>

      {breakdown ? (
        <>
          <div>
            <p className="flex flex-wrap items-center gap-2 text-lg font-semibold text-foreground">
              <Clock className="h-4 w-4 text-foreground-muted" aria-hidden="true" />
              {formatTime12(schedule.startTime)} – {formatTime12(schedule.endTime)}
            </p>
            {overnight ? (
              <Badge variant="info" className="mt-1">
                Ends next day
              </Badge>
            ) : null}
          </div>

          <div>
            {/* A thin line for the whole shift; each break is a mark sitting on it. */}
            <div className="relative h-3 w-full">
              <div className="absolute inset-x-0 top-1/2 h-0.5 -translate-y-1/2 rounded-full bg-primary" />
              {breakdown.segments
                .filter((seg) => seg.kind !== "work")
                .map((seg) => (
                  <div
                    key={`${seg.kind}-${seg.start}`}
                    title={`${seg.label}: ${clock(seg.start)}–${clock(seg.start + seg.minutes)}`}
                    className={cn(
                      "absolute inset-y-0 min-w-[5px] rounded-sm transition-all duration-500 ease-out",
                      SEGMENT_STYLE[seg.kind],
                    )}
                    style={{
                      left: `${(seg.start / breakdown.totalMinutes) * 100}%`,
                      width: `${(seg.minutes / breakdown.totalMinutes) * 100}%`,
                    }}
                  />
                ))}
            </div>
            <div className="mt-1 flex justify-between text-[11px] text-foreground-muted">
              <span>{formatTime12(schedule.startTime)}</span>
              <span>{formatTime12(schedule.endTime)}</span>
            </div>
          </div>

          <dl className="space-y-1.5 text-sm">
            <PreviewRow label="Shift length" value={formatMinutes(breakdown.totalMinutes)} />
            <PreviewRow
              swatch="bg-primary"
              label="Working time"
              value={formatMinutes(breakdown.workMinutes)}
              strong
            />
            {breakdown.paidBreakMinutes > 0 ? (
              <PreviewRow
                swatch="bg-amber-400"
                label="Paid breaks"
                value={formatMinutes(breakdown.paidBreakMinutes)}
              />
            ) : null}
            {breakdown.unpaidBreakMinutes > 0 ? (
              <PreviewRow
                swatch="bg-sky-300"
                label="Unpaid breaks"
                value={formatMinutes(breakdown.unpaidBreakMinutes)}
              />
            ) : null}
            {breakdown.paidBreakMinutes + breakdown.unpaidBreakMinutes === 0 ? (
              <PreviewRow label="Breaks" value="None" />
            ) : null}
          </dl>

          {breakdown.warnings.length > 0 ? (
            <ul className="space-y-1 rounded-md border border-danger-border bg-danger-subtle p-2 text-xs text-danger">
              {breakdown.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          ) : null}
        </>
      ) : (
        <p className="text-sm text-foreground-muted">
          Pick a start and end time to see the shift here.
        </p>
      )}

      <dl className="space-y-1.5 border-t border-border pt-3 text-sm">
        <PreviewRow
          label="Starts on"
          value={schedule.effectiveFrom ? formatCompanyDate(schedule.effectiveFrom, datePattern) : "—"}
        />
        <PreviewRow label="Timezone" value={schedule.timezone || "Branch/company"} />
      </dl>

      {schedule.isOtEligible || schedule.isNightShift ? (
        <div className="flex flex-wrap gap-1.5">
          {schedule.isOtEligible ? <Badge variant="secondary">Overtime eligible</Badge> : null}
          {schedule.isNightShift ? <Badge variant="secondary">Night shift</Badge> : null}
        </div>
      ) : null}

      {errorCount > 0 ? (
        <p className="flex items-start gap-2 rounded-md border border-danger-border bg-danger-subtle p-2 text-xs text-danger">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          {errorCount === 1
            ? "1 field needs fixing before you can publish."
            : `${errorCount} fields need fixing before you can publish.`}
        </p>
      ) : null}
    </aside>
  );
}

function Step({
  number,
  title,
  hint,
  children,
}: {
  number: number;
  title: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <section>
      <div className="flex items-center gap-2">
        <span
          aria-hidden="true"
          className="flex h-5 w-5 items-center justify-center rounded-full bg-primary-subtle text-[11px] font-semibold text-primary"
        >
          {number}
        </span>
        <h3 className="text-sm font-semibold text-foreground">{title}</h3>
      </div>
      {hint ? <p className="mt-1 pl-7 text-xs text-foreground-muted">{hint}</p> : null}
      <div className="mt-3 sm:pl-7">{children}</div>
    </section>
  );
}

function CheckRow({
  checked,
  onChange,
  label,
  description,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  label: string;
  description?: string;
}) {
  return (
    <label className="flex cursor-pointer items-start gap-2.5">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 rounded border-border"
      />
      <span>
        <span className="block text-sm text-foreground">{label}</span>
        {description ? (
          <span className="block text-xs text-foreground-muted">{description}</span>
        ) : null}
      </span>
    </label>
  );
}

function PreviewRow({
  label,
  value,
  swatch,
  strong,
}: {
  label: string;
  value: string;
  swatch?: string;
  strong?: boolean;
}) {
  return (
    <div className="flex items-center justify-between gap-3">
      <dt className="flex items-center gap-1.5 text-foreground-muted">
        {swatch ? <span className={cn("inline-block h-2.5 w-2.5 rounded-sm", swatch)} /> : null}
        {label}
      </dt>
      <dd className={cn("text-right text-foreground", strong && "font-semibold")}>{value}</dd>
    </div>
  );
}
