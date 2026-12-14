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
export function ShiftBreakdownBar({ values }: { values: ShiftVersionFormValues }) {
  const breakdown = computeShiftBreakdown(values);
  if (!breakdown) return null;
  const { totalMinutes, workMinutes, paidBreakMinutes, unpaidBreakMinutes, extraBreakMinutes } =
    breakdown;
  const breakMinutes = paidBreakMinutes + unpaidBreakMinutes;
  const pct = (m: number) => `${(m / totalMinutes) * 100}%`;

  return (
    <section aria-label="Shift breakdown" className="space-y-3 rounded-md border border-border p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h4 className="text-sm font-medium text-foreground">Shift breakup</h4>
        <span className="text-sm text-foreground-muted">
          {formatTime12(values.startTime)}–{formatTime12(values.endTime)} · {formatMinutes(totalMinutes)} total
        </span>
      </div>

      <div className="animate-reveal-x relative h-5 w-full overflow-hidden rounded-full bg-muted">
        {breakdown.segments.map((seg) => (
          <div
            key={`${seg.kind}-${seg.start}`}
            title={`${seg.label}: ${formatMinutes(seg.minutes)}`}
            className={`absolute inset-y-0 border-r border-background transition-all duration-500 ease-out ${SEGMENT_STYLE[seg.kind]}`}
            style={{ left: pct(seg.start), width: pct(seg.minutes) }}
          />
        ))}
      </div>

      <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        <Stat swatch="bg-primary" label="Working" value={formatMinutes(workMinutes)} share={workMinutes / totalMinutes} />
        <Stat swatch="bg-amber-400" label="Paid breaks" value={formatMinutes(paidBreakMinutes)} share={paidBreakMinutes / totalMinutes} />
        <Stat swatch="bg-rose-400" label="Unpaid breaks" value={formatMinutes(unpaidBreakMinutes)} share={unpaidBreakMinutes / totalMinutes} />
        <Stat swatch="bg-muted border border-border" label="All breaks" value={formatMinutes(breakMinutes)} share={breakMinutes / totalMinutes} />
      </dl>
      {extraBreakMinutes > 0 ? (
        <p className="text-xs text-foreground-muted">
          Flexible-duration breaks are counted at their minimum; up to {formatMinutes(extraBreakMinutes)} more may be taken.
        </p>
      ) : null}
    </section>
  );
}

function Stat({ swatch, label, value, share }: { swatch: string; label: string; value: string; share: number }) {
  return (
    <div>
      <dt className="flex items-center gap-1.5 text-xs text-foreground-muted">
        <span className={`inline-block h-2.5 w-2.5 rounded-sm ${swatch}`} />
        {label}
      </dt>
      <dd className="mt-0.5 font-medium text-foreground">
        {value} <span className="text-xs font-normal text-foreground-muted">({Math.round(share * 100)}%)</span>
      </dd>
    </div>
  );
}
