/** Display-only 12-hour helpers. Stored and API values stay 24-hour "HH:mm"; nothing here is
 * ever sent to the server, so attendance and payroll calculations are unaffected. */

const PATTERN = /^(\d{2}):(\d{2})/;

/** "14:30" or "14:30:00" -> "2:30 PM". Anything unparseable is returned unchanged. */
export function formatTime12(value: string | null | undefined): string {
  if (!value) return "";
  const m = PATTERN.exec(value.trim());
  if (!m) return value;
  const h = Number(m[1]);
  const min = m[2];
  if (h > 23 || Number(min) > 59) return value;
  const suffix = h >= 12 ? "PM" : "AM";
  return `${h % 12 === 0 ? 12 : h % 12}:${min} ${suffix}`;
}

export interface Time12Parts {
  hour: string; // "1".."12" or ""
  minute: string; // "00".."59" or ""
  period: "AM" | "PM";
}

export function parseTime24(value: string): Time12Parts {
  const m = PATTERN.exec(value.trim());
  if (!m || Number(m[1]) > 23 || Number(m[2]) > 59)
    return { hour: "", minute: "", period: "AM" };
  const h = Number(m[1]);
  return {
    hour: String(h % 12 === 0 ? 12 : h % 12),
    minute: m[2],
    period: h >= 12 ? "PM" : "AM",
  };
}

/** Returns "HH:mm", or "" until hour and minute are both chosen. */
export function toTime24(parts: Time12Parts): string {
  if (!parts.hour || !parts.minute) return "";
  const h12 = Number(parts.hour) % 12;
  const h = parts.period === "PM" ? h12 + 12 : h12;
  return `${String(h).padStart(2, "0")}:${parts.minute}`;
}
