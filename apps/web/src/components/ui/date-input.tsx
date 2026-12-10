"use client";

import { CalendarDays, ChevronLeft, ChevronRight, X } from "lucide-react";
import * as React from "react";

import { Popover, PopoverAnchor, PopoverContent } from "@/components/ui/popover";
import { useAuth } from "@/lib/auth/auth-context";
import { businessToday } from "@/lib/attendance/format";
import { formatCompanyDate, parseCompanyDateInput } from "@/lib/dates/company-date";
import { useCompanyDatePattern } from "@/lib/dates/use-company-date";
import { cn } from "@/lib/utils";

/**
 * A date field that replaces `<Input type="date">`.
 *
 * - The value in and out is ISO `YYYY-MM-DD` (or `""`), exactly like the native input, and
 *   `onChange` receives `{ target: { value } }`, so call sites swap without other changes.
 * - It shows and accepts the company date format (e.g. DD/MM/YYYY); ISO typing also works.
 *   Only a complete, real date is emitted; a half-typed value stays a local draft and is put
 *   back to the last good value on blur.
 * - The calendar button opens a month grid with month/year jumps, Today and Clear, and full
 *   keyboard support. `min`/`max` disable days in the calendar (typed values are left to the
 *   form's own validation, as with the native input).
 */

export interface DateInputChangeEvent {
  target: { value: string; name?: string };
  currentTarget: { value: string; name?: string };
}

type NativeInputProps = Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "type" | "value" | "defaultValue" | "onChange" | "min" | "max"
>;

export interface DateInputProps extends NativeInputProps {
  value: string | null | undefined;
  onChange?: (event: DateInputChangeEvent) => void;
  min?: string;
  max?: string;
  /** Hide the Clear button (e.g. for required fields). Defaults to `required`. */
  disallowClear?: boolean;
}

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];
const WEEKDAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];

/**
 * The company timezone from the session, or `undefined` outside a signed-in session (a field
 * rendered on its own, or in a test without an AuthProvider). `useAuth` throws without a
 * provider; the hook is still called on every render, so hook order is stable.
 */
function useCompanyTimezone(): string | undefined {
  try {
    return useAuth().user?.company_timezone;
  } catch {
    return undefined;
  }
}

function pad(n: number) {
  return String(n).padStart(2, "0");
}

function toIso(year: number, month: number, day: number) {
  return `${String(year).padStart(4, "0")}-${pad(month + 1)}-${pad(day)}`;
}

function parts(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  return { year: y, month: m - 1, day: d };
}

function isIso(value: string | null | undefined): value is string {
  return Boolean(value && /^\d{4}-\d{2}-\d{2}$/.test(value));
}

/** Adds days to an ISO date using UTC arithmetic (no timezone drift). */
function addDays(iso: string, days: number) {
  const { year, month, day } = parts(iso);
  const d = new Date(Date.UTC(year, month, day + days));
  return toIso(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
}

function addMonths(iso: string, months: number) {
  const { year, month, day } = parts(iso);
  const target = new Date(Date.UTC(year, month + months, 1));
  const lastDay = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0)).getUTCDate();
  return toIso(target.getUTCFullYear(), target.getUTCMonth(), Math.min(day, lastDay));
}

function clampIso(iso: string, min?: string, max?: string) {
  if (isIso(min) && iso < min) return min;
  if (isIso(max) && iso > max) return max;
  return iso;
}

export const DateInput = React.forwardRef<HTMLInputElement, DateInputProps>(function DateInput(
  {
    value,
    onChange,
    min,
    max,
    disabled,
    readOnly,
    required,
    disallowClear,
    className,
    placeholder,
    name,
    onBlur,
    onFocus,
    onKeyDown,
    ...rest
  },
  ref,
) {
  const pattern = useCompanyDatePattern();
  const today = businessToday(useCompanyTimezone() ?? "Asia/Kolkata");
  const current = isIso(value) ? value : "";

  const [draft, setDraft] = React.useState<string | null>(null);
  const [open, setOpen] = React.useState(false);
  const [focusDay, setFocusDay] = React.useState<string>(() => clampIso(current || today, min, max));
  const gridRef = React.useRef<HTMLDivElement>(null);
  const inputRef = React.useRef<HTMLInputElement | null>(null);

  const setRefs = React.useCallback(
    (node: HTMLInputElement | null) => {
      inputRef.current = node;
      if (typeof ref === "function") ref(node);
      else if (ref) (ref as React.MutableRefObject<HTMLInputElement | null>).current = node;
    },
    [ref],
  );

  const display = draft ?? (current ? formatCompanyDate(current, pattern) : "");
  const interactive = !disabled && !readOnly;
  const canClear = !(disallowClear ?? required) && Boolean(current);

  function emit(next: string) {
    if (next === current) return;
    onChange?.({ target: { value: next, name }, currentTarget: { value: next, name } });
  }

  function openCalendar() {
    if (!interactive) return;
    setFocusDay(clampIso(current || today, min, max));
    setOpen(true);
  }

  function pick(iso: string) {
    emit(iso);
    setDraft(null);
    setOpen(false);
    inputRef.current?.focus();
  }

  function handleTextChange(event: React.ChangeEvent<HTMLInputElement>) {
    const text = event.target.value;
    setDraft(text);
    if (!text.trim()) {
      emit("");
      return;
    }
    const parsed = parseCompanyDateInput(text, pattern);
    if (parsed) emit(parsed);
  }

  function handleBlur(event: React.FocusEvent<HTMLInputElement>) {
    setDraft(null);
    onBlur?.(event);
  }

  function handleInputKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    onKeyDown?.(event);
    if (event.defaultPrevented) return;
    if (event.key === "ArrowDown" && (event.altKey || !draft)) {
      event.preventDefault();
      openCalendar();
    }
  }

  // Move keyboard focus to the highlighted day whenever the calendar is open.
  React.useEffect(() => {
    if (!open) return;
    const button = gridRef.current?.querySelector<HTMLButtonElement>(`[data-day="${focusDay}"]`);
    button?.focus({ preventScroll: true });
  }, [open, focusDay]);

  function isDisabledDay(iso: string) {
    return (isIso(min) && iso < min) || (isIso(max) && iso > max);
  }

  function handleGridKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    const moves: Record<string, () => string> = {
      ArrowLeft: () => addDays(focusDay, -1),
      ArrowRight: () => addDays(focusDay, 1),
      ArrowUp: () => addDays(focusDay, -7),
      ArrowDown: () => addDays(focusDay, 7),
      PageUp: () => addMonths(focusDay, event.shiftKey ? -12 : -1),
      PageDown: () => addMonths(focusDay, event.shiftKey ? 12 : 1),
      Home: () => {
        const { year, month } = parts(focusDay);
        return toIso(year, month, 1);
      },
      End: () => {
        const { year, month } = parts(focusDay);
        return toIso(year, month, new Date(Date.UTC(year, month + 1, 0)).getUTCDate());
      },
    };
    const move = moves[event.key];
    if (move) {
      event.preventDefault();
      setFocusDay(move());
    }
  }

  const view = parts(focusDay);
  const firstOfMonth = new Date(Date.UTC(view.year, view.month, 1));
  const leading = (firstOfMonth.getUTCDay() + 6) % 7; // Monday-first
  const daysInMonth = new Date(Date.UTC(view.year, view.month + 1, 0)).getUTCDate();
  const cells: Array<string | null> = [
    ...Array.from({ length: leading }, () => null),
    ...Array.from({ length: daysInMonth }, (_, i) => toIso(view.year, view.month, i + 1)),
  ];
  while (cells.length % 7 !== 0) cells.push(null);

  const minYear = isIso(min) ? parts(min).year : Math.min(parts(today).year, view.year) - 100;
  const maxYear = isIso(max) ? parts(max).year : Math.max(parts(today).year, view.year) + 10;
  const years: number[] = [];
  for (let y = maxYear; y >= minYear; y -= 1) years.push(y);

  function jumpTo(year: number, month: number) {
    const lastDay = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
    setFocusDay(toIso(year, month, Math.min(view.day, lastDay)));
  }

  const prevMonthDisabled = isIso(min) && toIso(view.year, view.month, 1) <= min;
  const nextMonthDisabled = isIso(max) && toIso(view.year, view.month, daysInMonth) >= max;

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverAnchor asChild>
        <div className={cn("relative w-full", className)}>
          <input
            {...rest}
            ref={setRefs}
            type="text"
            inputMode="numeric"
            autoComplete="off"
            name={name}
            value={display}
            placeholder={placeholder ?? pattern}
            disabled={disabled}
            readOnly={readOnly}
            required={required}
            onChange={handleTextChange}
            onBlur={handleBlur}
            onFocus={onFocus}
            onKeyDown={handleInputKeyDown}
            className="flex h-9 w-full rounded-md border border-border bg-surface py-1.5 pl-3 pr-16 text-sm tabular-nums text-foreground transition-colors duration-motion-instant placeholder:text-foreground-disabled hover:border-border-strong focus-visible:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/20 aria-[invalid=true]:border-danger aria-[invalid=true]:focus-visible:ring-danger/20 disabled:cursor-not-allowed disabled:bg-surface-secondary disabled:opacity-60"
          />
          {interactive ? (
            <div className="absolute inset-y-0 right-1 flex items-center gap-0.5">
              {canClear ? (
                <button
                  type="button"
                  tabIndex={-1}
                  aria-label="Clear date"
                  onClick={() => {
                    setDraft(null);
                    emit("");
                    inputRef.current?.focus();
                  }}
                  className="flex size-7 items-center justify-center rounded text-foreground-muted hover:bg-muted hover:text-foreground"
                >
                  <X className="size-3.5" aria-hidden="true" />
                </button>
              ) : null}
              <button
                type="button"
                aria-label="Open calendar"
                aria-haspopup="dialog"
                aria-expanded={open}
                onClick={() => (open ? setOpen(false) : openCalendar())}
                className="flex size-7 items-center justify-center rounded text-foreground-muted hover:bg-muted hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40"
              >
                <CalendarDays className="size-4" aria-hidden="true" />
              </button>
            </div>
          ) : null}
        </div>
      </PopoverAnchor>

      <PopoverContent
        className="w-[18.5rem]"
        aria-label="Choose a date"
        onOpenAutoFocus={(event) => {
          // The grid exists only once the content has mounted; focus the highlighted day then.
          event.preventDefault();
          const content = event.currentTarget as HTMLElement | null;
          content?.querySelector<HTMLButtonElement>(`[data-day="${focusDay}"]`)?.focus({ preventScroll: true });
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          inputRef.current?.focus();
        }}
      >
        <div className="mb-2 flex items-center gap-1">
          <button
            type="button"
            aria-label="Previous month"
            disabled={prevMonthDisabled}
            onClick={() => setFocusDay(addMonths(focusDay, -1))}
            className="flex size-8 items-center justify-center rounded-md text-foreground-secondary hover:bg-muted disabled:opacity-40"
          >
            <ChevronLeft className="size-4" aria-hidden="true" />
          </button>
          <select
            aria-label="Month"
            value={view.month}
            onChange={(e) => jumpTo(view.year, Number(e.target.value))}
            className="h-8 flex-1 rounded-md border border-border bg-surface px-1.5 text-sm font-medium"
          >
            {MONTHS.map((label, index) => (
              <option key={label} value={index}>
                {label}
              </option>
            ))}
          </select>
          <select
            aria-label="Year"
            value={view.year}
            onChange={(e) => jumpTo(Number(e.target.value), view.month)}
            className="h-8 w-[5.25rem] rounded-md border border-border bg-surface px-1.5 text-sm font-medium tabular-nums"
          >
            {years.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
          <button
            type="button"
            aria-label="Next month"
            disabled={nextMonthDisabled}
            onClick={() => setFocusDay(addMonths(focusDay, 1))}
            className="flex size-8 items-center justify-center rounded-md text-foreground-secondary hover:bg-muted disabled:opacity-40"
          >
            <ChevronRight className="size-4" aria-hidden="true" />
          </button>
        </div>

        <div
          ref={gridRef}
          role="grid"
          aria-label={`${MONTHS[view.month]} ${view.year}`}
          onKeyDown={handleGridKeyDown}
        >
          <div role="row" className="grid grid-cols-7">
            {WEEKDAYS.map((label) => (
              <span
                key={label}
                role="columnheader"
                className="flex h-8 items-center justify-center text-xs font-medium text-foreground-muted"
              >
                {label}
              </span>
            ))}
          </div>
          {Array.from({ length: cells.length / 7 }, (_, week) => (
            <div key={week} role="row" className="grid grid-cols-7">
              {cells.slice(week * 7, week * 7 + 7).map((iso, index) =>
                iso ? (
                  <button
                    key={iso}
                    type="button"
                    role="gridcell"
                    data-day={iso}
                    tabIndex={iso === focusDay ? 0 : -1}
                    disabled={isDisabledDay(iso)}
                    aria-selected={iso === current}
                    aria-current={iso === today ? "date" : undefined}
                    aria-label={formatCompanyDate(iso, pattern)}
                    onClick={() => pick(iso)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        if (!isDisabledDay(iso)) pick(iso);
                      }
                    }}
                    className={cn(
                      "m-0.5 flex h-8 items-center justify-center rounded-md text-sm tabular-nums transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
                      iso === current
                        ? "bg-primary font-semibold text-primary-foreground hover:bg-primary"
                        : "text-foreground hover:bg-primary-subtle hover:text-primary",
                      iso === today && iso !== current && "font-semibold text-primary ring-1 ring-inset ring-primary/40",
                      index >= 5 && iso !== current && "text-foreground-secondary",
                      "disabled:cursor-not-allowed disabled:text-foreground-disabled disabled:opacity-50 disabled:hover:bg-transparent",
                    )}
                  >
                    {parts(iso).day}
                  </button>
                ) : (
                  <span key={`empty-${week}-${index}`} role="gridcell" aria-hidden="true" />
                ),
              )}
            </div>
          ))}
        </div>

        <div className="mt-2 flex items-center justify-between border-t border-border pt-2">
          <button
            type="button"
            disabled={isDisabledDay(today)}
            onClick={() => pick(today)}
            className="rounded-md px-2 py-1 text-sm font-medium text-primary hover:bg-primary-subtle disabled:opacity-40"
          >
            Today
          </button>
          <span className="text-xs text-foreground-muted">{pattern}</span>
          {canClear ? (
            <button
              type="button"
              onClick={() => {
                emit("");
                setOpen(false);
              }}
              className="rounded-md px-2 py-1 text-sm text-foreground-secondary hover:bg-muted"
            >
              Clear
            </button>
          ) : (
            <span className="w-10" aria-hidden="true" />
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
});
