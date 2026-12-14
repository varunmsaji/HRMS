import type { ShiftVersionFormValues } from "@/lib/shift/validate-shift-version";

const DAY = 1440;
const TIME = /^(\d{2}):(\d{2})$/;

export interface BreakdownSegment {
  kind: "work" | "paid-break" | "unpaid-break";
  label: string;
  /** Offset from shift start, in minutes. */
  start: number;
  minutes: number;
}

export interface ShiftBreakdown {
  totalMinutes: number;
  workMinutes: number;
  paidBreakMinutes: number;
  unpaidBreakMinutes: number;
  /** Flexible-duration breaks are counted at their minimum; this is the extra they may take. */
  extraBreakMinutes: number;
  segments: BreakdownSegment[];
  /** Plain-language problems with the breaks, shown before the server would reject them. */
  warnings: string[];
}

function toMinutes(value: string): number | null {
  const m = TIME.exec(value.trim());
  if (!m) return null;
  const h = Number(m[1]);
  const min = Number(m[2]);
  if (h > 23 || min > 59) return null;
  return h * 60 + min;
}

const wrap = (n: number) => ((n % DAY) + DAY) % DAY;

/** Splits a fixed shift into working time and breaks for the preview bar. Returns null until
 * the start/end times are valid. Handles shifts that cross midnight (evening/night, 12-hour). */
export function computeShiftBreakdown(
  values: ShiftVersionFormValues,
): ShiftBreakdown | null {
  if (values.shiftType !== "FIXED") return null;
  const start = toMinutes(values.startTime);
  const end = toMinutes(values.endTime);
  if (start === null || end === null || start === end) return null;
  const total = wrap(end - start);

  const raw: {
    label: string;
    start: number;
    minutes: number;
    paid: boolean;
    extra: number;
  }[] = [];
  for (const row of values.breaks) {
    const label = row.name.trim() || "Break";
    if (row.breakKind === "FIXED_WINDOW") {
      const bs = toMinutes(row.startTime);
      const be = toMinutes(row.endTime);
      if (bs === null || be === null || bs === be) continue;
      raw.push({
        label,
        start: wrap(bs - start),
        minutes: wrap(be - bs),
        paid: row.isPaid,
        extra: 0,
      });
    } else {
      const ws = toMinutes(row.windowStart);
      const min = Number(row.minMinutes);
      const max = Number(row.maxMinutes);
      if (ws === null || !Number.isFinite(min) || min <= 0) continue;
      const extra = Number.isFinite(max) && max > min ? max - min : 0;
      raw.push({
        label,
        start: wrap(ws - start),
        minutes: min,
        paid: row.isPaid,
        extra,
      });
    }
  }

  const warnings: string[] = [];
  for (const b of raw) {
    if (b.start + b.minutes > total)
      warnings.push(`"${b.label}" runs outside the shift hours.`);
  }
  const byStart = raw.slice().sort((a, b) => a.start - b.start);
  for (let i = 1; i < byStart.length; i++) {
    if (byStart[i].start < byStart[i - 1].start + byStart[i - 1].minutes) {
      warnings.push(
        `"${byStart[i - 1].label}" and "${byStart[i].label}" overlap.`,
      );
    }
  }
  const allBreaks = raw.reduce((a, b) => a + b.minutes, 0);
  if (allBreaks >= total) warnings.push("Breaks take up the whole shift.");

  // Keep only the part of each break that falls inside the shift and does not overlap an earlier one.
  raw.sort((a, b) => a.start - b.start);
  const breaks: typeof raw = [];
  let cursor = 0;
  for (const b of raw) {
    const s = Math.max(b.start, cursor);
    const e = Math.min(b.start + b.minutes, total);
    if (e <= s) continue;
    breaks.push({ ...b, start: s, minutes: e - s });
    cursor = e;
  }

  const segments: BreakdownSegment[] = [];
  let pos = 0;
  for (const b of breaks) {
    if (b.start > pos) {
      segments.push({
        kind: "work",
        label: "Work",
        start: pos,
        minutes: b.start - pos,
      });
    }
    segments.push({
      kind: b.paid ? "paid-break" : "unpaid-break",
      label: b.label,
      start: b.start,
      minutes: b.minutes,
    });
    pos = b.start + b.minutes;
  }
  if (pos < total)
    segments.push({
      kind: "work",
      label: "Work",
      start: pos,
      minutes: total - pos,
    });

  const sum = (kind: BreakdownSegment["kind"]) =>
    segments.filter((s) => s.kind === kind).reduce((a, s) => a + s.minutes, 0);
  return {
    totalMinutes: total,
    workMinutes: sum("work"),
    paidBreakMinutes: sum("paid-break"),
    unpaidBreakMinutes: sum("unpaid-break"),
    extraBreakMinutes: breaks.reduce((a, b) => a + b.extra, 0),
    segments,
    warnings,
  };
}

export function formatMinutes(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h === 0) return `${m}m`;
  return m === 0 ? `${h}h` : `${h}h ${m}m`;
}

/** Minutes from `start` to `end` ("HH:mm"), wrapping past midnight; null if either is invalid. */
export function shiftDurationMinutes(
  start: string,
  end: string,
): number | null {
  const s = toMinutes(start);
  const e = toMinutes(end);
  if (s === null || e === null || s === e) return null;
  return wrap(e - s);
}

/** "HH:mm" plus `minutes`, wrapping past midnight; null if `start` is invalid. */
export function addMinutes(start: string, minutes: number): string | null {
  const s = toMinutes(start);
  if (s === null) return null;
  const t = wrap(s + minutes);
  return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
}
