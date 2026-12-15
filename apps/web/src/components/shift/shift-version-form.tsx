import { ShiftBreakdownBar } from "@/components/shift/shift-breakdown-bar";
import { ShiftBreaksEditor } from "@/components/shift/shift-breaks-editor";
import { ShiftDutyBlocksEditor } from "@/components/shift/shift-duty-blocks-editor";
import { FormField } from "@/components/common/form-field";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { SELECTABLE_SHIFT_VERSION_TYPES } from "@/lib/shift/types";
import type {
  ShiftVersionFormErrors,
  ShiftVersionFormValues,
} from "@/lib/shift/validate-shift-version";
import { DEFAULT_TIMEZONE, useAllowedTimezones } from "@/lib/timezones";
import { shiftDurationMinutes, addMinutes } from "@/lib/shift/breakdown";
import { TimeInput } from "@/components/shift/time-input";
import { DateInput } from "@/components/ui/date-input";

interface ShiftVersionFormProps {
  values: ShiftVersionFormValues;
  errors: ShiftVersionFormErrors;
  onChange: (values: ShiftVersionFormValues) => void;
}

const SHIFT_TYPE_LABELS: Record<string, string> = {
  FIXED: "Fixed (e.g. 09:00–18:00)",
  FLEXIBLE: "Flexible (legacy, not available for new schedules)",
  SPLIT: "Split (legacy, not available for new configuration)",
};

const SPLIT_UNAVAILABLE_MESSAGE =
  "Split shifts are temporarily unavailable for new configuration while attendance calculation support is being finalised. This schedule is shown for reference and can't be changed here.";

/** Draft-only editor for a `ShiftVersion` — the actual schedule (type, timing, breaks, duty
 * blocks). Deliberately separate from `ShiftForm` (identity) so it's obvious SHIFT = SCHEDULE,
 * not an attendance-policy engine: no grace/half-day/late/absence fields live here. */
export function ShiftVersionForm({
  values,
  errors,
  onChange,
}: ShiftVersionFormProps) {
  function update<K extends keyof ShiftVersionFormValues>(
    key: K,
    value: ShiftVersionFormValues[K],
  ) {
    onChange({ ...values, [key]: value });
  }
  // NEW-01/SR-09 (execution gate §4.2-4.3) — this field previously had NO backend validation at
  // all (confirmed reachable by an ordinary HR admin typing "IST" -> unhandled 500 at every
  // subsequent calculation). The schema now rejects an invalid value; this select is the
  // corresponding usability fix, sourced from the runtime IANA list rather than free text.
  const timezones = useAllowedTimezones(values.timezone);

  // An existing SPLIT version stays visible but read-only: it is never offered as a choice, and
  // never silently converted to another type.
  const isLegacySplit = values.shiftType === "SPLIT";

  return (
    <fieldset
      disabled={isLegacySplit}
      className="m-0 min-w-0 space-y-6 border-0 p-0"
    >
      {isLegacySplit ? (
        <p
          role="status"
          className="rounded-md border border-border bg-muted p-3 text-sm text-foreground"
        >
          {SPLIT_UNAVAILABLE_MESSAGE}
        </p>
      ) : null}
      <section>
        <h3 className="text-sm font-medium text-foreground">Schedule type</h3>
        <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <FormField
            id="shift-type"
            label="Type"
            required
            error={errors.shiftType}
          >
            <NativeSelect
              value={values.shiftType}
              onChange={(e) =>
                update(
                  "shiftType",
                  e.target.value as ShiftVersionFormValues["shiftType"],
                )
              }
            >
              <option value="">Select a schedule type…</option>
              {SELECTABLE_SHIFT_VERSION_TYPES.map((type) => (
                <option key={type} value={type}>
                  {SHIFT_TYPE_LABELS[type]}
                </option>
              ))}
              {values.shiftType === "FLEXIBLE" ? (
                <option value="FLEXIBLE">{SHIFT_TYPE_LABELS.FLEXIBLE}</option>
              ) : null}
              {isLegacySplit ? (
                <option value="SPLIT">{SHIFT_TYPE_LABELS.SPLIT}</option>
              ) : null}
            </NativeSelect>
          </FormField>
          <FormField
            id="effective-from"
            label="Effective from"
            required
            error={errors.effectiveFrom}
          >
            <DateInput
              value={values.effectiveFrom}
              onChange={(e) => update("effectiveFrom", e.target.value)}
            />
          </FormField>
        </div>
      </section>

      {values.shiftType === "FIXED" ? (
        <section>
          <h3 className="text-sm font-medium text-foreground">Timings</h3>
          <p className="mt-1 text-xs text-foreground-muted">
            A shift that crosses midnight (for example 10:00 PM to 6:00 AM) is
            detected automatically — there is nothing extra to flag.
          </p>
          <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <FormField
              id="start-time"
              label="Start time"
              required
              error={errors.startTime}
            >
              <TimeInput
                id="start-time"
                value={values.startTime}
                onChange={(v) => update("startTime", v)}
              />
            </FormField>
            <FormField
              id="end-time"
              label="End time"
              required
              error={errors.endTime}
            >
              <TimeInput
                id="end-time"
                value={values.endTime}
                onChange={(v) => update("endTime", v)}
              />
            </FormField>
            <FormField
              id="shift-duration"
              label="Duration (hours)"
              description="Change this to move the end time."
            >
              <Input
                type="number"
                min={0.5}
                max={24}
                step={0.5}
                value={
                  shiftDurationMinutes(values.startTime, values.endTime) ===
                  null
                    ? ""
                    : String(
                        (shiftDurationMinutes(
                          values.startTime,
                          values.endTime,
                        ) as number) / 60,
                      )
                }
                onChange={(e) => {
                  const hours = Number(e.target.value);
                  const end = addMinutes(
                    values.startTime,
                    Math.round(hours * 60),
                  );
                  if (end && hours > 0 && hours < 24) update("endTime", end);
                }}
              />
            </FormField>
          </div>
        </section>
      ) : null}

      {values.shiftType === "FLEXIBLE" ? (
        <section>
          <h3 className="text-sm font-medium text-foreground">
            Flexible window
          </h3>
          <p className="mt-1 text-xs text-foreground-muted">
            The window is the earliest/latest allowed start time — not the whole
            working span. Core hours (if any) are a separate,
            independently-positioned block.
          </p>
          <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <FormField
              id="window-start"
              label="Window start (HH:mm)"
              required
              error={errors.windowStart}
            >
              <Input
                placeholder="07:00"
                value={values.windowStart}
                onChange={(e) => update("windowStart", e.target.value)}
              />
            </FormField>
            <FormField
              id="window-end"
              label="Window end (HH:mm)"
              required
              error={errors.windowEnd}
            >
              <Input
                placeholder="10:00"
                value={values.windowEnd}
                onChange={(e) => update("windowEnd", e.target.value)}
              />
            </FormField>
            <FormField
              id="required-minutes"
              label="Required minutes"
              required
              error={errors.requiredMinutes}
            >
              <Input
                type="number"
                value={values.requiredMinutes}
                onChange={(e) => update("requiredMinutes", e.target.value)}
              />
            </FormField>
            <FormField
              id="core-start"
              label="Core hours start (HH:mm)"
              error={errors.coreStart}
            >
              <Input
                placeholder="10:00"
                value={values.coreStart}
                onChange={(e) => update("coreStart", e.target.value)}
              />
            </FormField>
            <FormField
              id="core-end"
              label="Core hours end (HH:mm)"
              error={errors.coreEnd}
            >
              <Input
                placeholder="16:00"
                value={values.coreEnd}
                onChange={(e) => update("coreEnd", e.target.value)}
              />
            </FormField>
          </div>
        </section>
      ) : null}

      {values.shiftType === "SPLIT" ? (
        <section>
          <ShiftDutyBlocksEditor
            dutyBlocks={values.dutyBlocks}
            error={errors.dutyBlocks}
            onChange={(dutyBlocks) => update("dutyBlocks", dutyBlocks)}
          />
        </section>
      ) : null}

      <section>
        <h3 className="text-sm font-medium text-foreground">Flags</h3>
        <div className="mt-3 flex flex-wrap gap-4">
          <label className="flex items-center gap-2 text-sm text-foreground">
            <input
              type="checkbox"
              checked={values.isNightShift}
              onChange={(e) => update("isNightShift", e.target.checked)}
              className="rounded border-border"
            />
            Night shift
          </label>
          <label className="flex items-center gap-2 text-sm text-foreground">
            <input
              type="checkbox"
              checked={values.isOtEligible}
              onChange={(e) => update("isOtEligible", e.target.checked)}
              className="rounded border-border"
            />
            Overtime eligible
          </label>
        </div>
        <p className="mt-2 text-xs text-foreground-muted">
          Night shift only marks overtime worked on this shift as night
          overtime, where the overtime policy uses the shift flag. It does not
          change when the shift runs: a shift that crosses midnight is detected
          from its start and end times.
        </p>
      </section>

      <section>
        <ShiftBreaksEditor
          breaks={values.breaks}
          shiftStart={values.shiftType === "FIXED" ? values.startTime : ""}
          shiftEnd={values.shiftType === "FIXED" ? values.endTime : ""}
          errors={errors.breakRows}
          onChange={(breaks) => update("breaks", breaks)}
        />
      </section>

      <ShiftBreakdownBar values={values} />

      <details
        open={Boolean(errors.dutyBlocks) || undefined}
        className="rounded-md border border-border"
      >
        <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-foreground">
          Advanced settings
        </summary>
        <div className="space-y-6 border-t border-border p-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <FormField
              id="timezone"
              label="Timezone"
              description="Leave unset to inherit the branch's (or company's) timezone."
            >
              <NativeSelect
                value={values.timezone}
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
          </div>
          <div className="flex flex-wrap gap-4">
            <label className="flex items-center gap-2 text-sm text-foreground">
              <input
                type="checkbox"
                checked={values.operatesOnHoliday}
                onChange={(e) => update("operatesOnHoliday", e.target.checked)}
                className="rounded border-border"
              />
              Operates on holidays
            </label>
            <label className="flex items-center gap-2 text-sm text-foreground">
              <input
                type="checkbox"
                checked={values.operatesOnWeeklyOff}
                onChange={(e) =>
                  update("operatesOnWeeklyOff", e.target.checked)
                }
                className="rounded border-border"
              />
              Operates on weekly-off days
            </label>
          </div>
          {/* SH-14: the weekly-off pattern and scheduled minutes are not read by the engine
              (weekly offs come from the work calendar), so the form no longer offers them. */}
        </div>
      </details>
    </fieldset>
  );
}
