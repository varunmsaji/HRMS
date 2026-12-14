"use client";

import { NativeSelect } from "@/components/ui/native-select";
import { parseTime24, toTime24, type Time12Parts } from "@/lib/shift/time12";

const HOURS = Array.from({ length: 12 }, (_, i) => String(i + 1));
const MINUTES = Array.from({ length: 60 }, (_, i) =>
  String(i).padStart(2, "0"),
);

interface TimeInputProps {
  id: string;
  /** 24-hour "HH:mm" or "". */
  value: string;
  /** Called with 24-hour "HH:mm", or "" while the time is incomplete. */
  onChange: (value: string) => void;
}

/** Hour / minute / AM-PM pickers that read and write the same 24-hour "HH:mm" string the
 * form already uses, so only the display changes. */
export function TimeInput({ id, value, onChange }: TimeInputProps) {
  const parts = parseTime24(value);
  function set(patch: Partial<Time12Parts>) {
    const next = { ...parts, ...patch };
    // Picking just the hour defaults the minutes so the time is usable straight away.
    if (next.hour && !next.minute) next.minute = "00";
    onChange(toTime24(next));
  }
  return (
    <div className="flex gap-2">
      <NativeSelect
        id={id}
        aria-label="Hour"
        value={parts.hour}
        onChange={(e) => set({ hour: e.target.value })}
      >
        <option value="">Hr</option>
        {HOURS.map((h) => (
          <option key={h} value={h}>
            {h}
          </option>
        ))}
      </NativeSelect>
      <NativeSelect
        aria-label="Minute"
        value={parts.minute}
        onChange={(e) => set({ minute: e.target.value })}
      >
        <option value="">Min</option>
        {MINUTES.map((m) => (
          <option key={m} value={m}>
            {m}
          </option>
        ))}
      </NativeSelect>
      <NativeSelect
        aria-label="AM or PM"
        value={parts.period}
        onChange={(e) => set({ period: e.target.value as "AM" | "PM" })}
      >
        <option value="AM">AM</option>
        <option value="PM">PM</option>
      </NativeSelect>
    </div>
  );
}
