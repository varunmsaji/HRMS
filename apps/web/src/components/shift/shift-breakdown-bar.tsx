import { computeShiftBreakdown, formatMinutes } from "@/lib/shift/breakdown";
import { formatTime12 } from "@/lib/shift/time12";
import type { ShiftVersionFormValues } from "@/lib/shift/validate-shift-version";

const SEGMENT_STYLE = {
  work: "bg-primary",
  "paid-break": "bg-amber-400",
  "unpaid-break": "bg-rose-400",
} as const;

/** Progress-bar style split of a fixed shift: how much is working time and how much is breaks.
 * Segments are positioned by percentage and ease into place as the times or breaks change. */
export function ShiftBreakdownBar({
  values,
}: {
  values: ShiftVersionFormValues;
}) {
  const breakdown = computeShiftBreakdown(values);
  if (!breakdown) return null;
  const {
    totalMinutes,
    workMinutes,
    paidBreakMinutes,
    unpaidBreakMinutes,
    extraBreakMinutes,
  } = breakdown;
  const breakMinutes = paidBreakMinutes + unpaidBreakMinutes;
  const breaks = breakdown.segments.filter((seg) => seg.kind !== "work");
  const startMin =
    Number(values.startTime.slice(0, 2)) * 60 +
    Number(values.startTime.slice(3, 5));
  const clock = (offset: number) => {
    const t = (startMin + offset) % 1440;
    return formatTime12(
      `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`,
    );
  };
  const pct = (m: number) => `${(m / totalMinutes) * 100}%`;

  return (
    <section
      aria-label="Shift breakdown"
      className="space-y-3 rounded-md border border-border p-4"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h4 className="text-sm font-medium text-foreground">Shift breakup</h4>
        <span className="text-sm text-foreground-muted">
          {formatTime12(values.startTime)}–{formatTime12(values.endTime)} ·{" "}
          {formatMinutes(totalMinutes)} total
        </span>
      </div>

      <div className="px-1 pb-5 pt-3">
        {/* A thin line for the whole shift; each break is a mark sitting on it. */}
        <div className="relative h-3 w-full">
          <div className="animate-reveal-x absolute inset-x-0 top-1/2 h-0.5 -translate-y-1/2 rounded-full bg-primary" />
          {breaks.map((seg) => (
            <div
              key={`${seg.kind}-${seg.start}`}
              title={`${seg.label}: ${clock(seg.start)}–${clock(seg.start + seg.minutes)} (${formatMinutes(seg.minutes)}, ${seg.kind === "paid-break" ? "paid" : "unpaid"})`}
              className={`absolute inset-y-0 min-w-[5px] rounded-sm transition-all duration-500 ease-out ${SEGMENT_STYLE[seg.kind]}`}
              style={{ left: pct(seg.start), width: pct(seg.minutes) }}
            />
          ))}
        </div>
        <div className="mt-1 flex justify-between text-[11px] text-foreground-muted">
          <span>{formatTime12(values.startTime)}</span>
          <span>{formatTime12(values.endTime)}</span>
        </div>
      </div>

      {breakdown.warnings.length > 0 ? (
        <ul
          role="alert"
          className="space-y-1 rounded-md border border-danger/40 bg-danger/5 p-2 text-xs text-danger"
        >
          {breakdown.warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      ) : null}

      <p className="text-sm text-foreground">
        {formatTime12(values.startTime)} to {formatTime12(values.endTime)} ·{" "}
        {formatMinutes(totalMinutes)} shift ·{" "}
        <strong>{formatMinutes(workMinutes)} of work</strong>
        {breakMinutes > 0
          ? `, ${formatMinutes(breakMinutes)} of breaks`
          : ", no breaks"}
        .
      </p>

      {breaks.length > 0 ? (
        <ul className="space-y-1 text-xs text-foreground-muted">
          {breaks.map((seg) => (
            <li
              key={`${seg.kind}-${seg.start}-row`}
              className="flex items-center gap-2"
            >
              <span
                className={`inline-block h-2.5 w-1.5 rounded-sm ${SEGMENT_STYLE[seg.kind]}`}
              />
              <span className="font-medium text-foreground">{seg.label}</span>
              {clock(seg.start)}–{clock(seg.start + seg.minutes)} ·{" "}
              {formatMinutes(seg.minutes)} ·{" "}
              {seg.kind === "paid-break" ? "paid" : "unpaid"}
            </li>
          ))}
        </ul>
      ) : null}

      <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        <Stat
          swatch="bg-primary"
          label="Working"
          value={formatMinutes(workMinutes)}
          share={workMinutes / totalMinutes}
        />
        <Stat
          swatch="bg-amber-400"
          label="Paid breaks"
          value={formatMinutes(paidBreakMinutes)}
          share={paidBreakMinutes / totalMinutes}
        />
        <Stat
          swatch="bg-rose-400"
          label="Unpaid breaks"
          value={formatMinutes(unpaidBreakMinutes)}
          share={unpaidBreakMinutes / totalMinutes}
        />
        <Stat
          swatch="bg-muted border border-border"
          label="All breaks"
          value={formatMinutes(breakMinutes)}
          share={breakMinutes / totalMinutes}
        />
      </dl>
      {extraBreakMinutes > 0 ? (
        <p className="text-xs text-foreground-muted">
          Flexible-duration breaks are counted at their minimum; up to{" "}
          {formatMinutes(extraBreakMinutes)} more may be taken.
        </p>
      ) : null}
    </section>
  );
}

function Stat({
  swatch,
  label,
  value,
  share,
}: {
  swatch: string;
  label: string;
  value: string;
  share: number;
}) {
  return (
    <div>
      <dt className="flex items-center gap-1.5 text-xs text-foreground-muted">
        <span className={`inline-block h-2.5 w-2.5 rounded-sm ${swatch}`} />
        {label}
      </dt>
      <dd className="mt-0.5 font-medium text-foreground">
        {value}{" "}
        <span className="text-xs font-normal text-foreground-muted">
          ({Math.round(share * 100)}%)
        </span>
      </dd>
    </div>
  );
}
