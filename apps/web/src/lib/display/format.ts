/**
 * Read-only display formatters for settings and detail pages: turn stored codes
 * (IN, INR, en-IN, Asia/Kolkata, 4, 09:00:00, MANUFACTURING…) into what a person reads.
 *
 * Every helper returns `null` for a blank input (so callers can show "Not configured") and falls
 * back to the raw value when it cannot do better, never hiding data.
 */

export const MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
] as const;

export const WEEK_DAYS = [
  { code: "MON", short: "Mon", long: "Monday" },
  { code: "TUE", short: "Tue", long: "Tuesday" },
  { code: "WED", short: "Wed", long: "Wednesday" },
  { code: "THU", short: "Thu", long: "Thursday" },
  { code: "FRI", short: "Fri", long: "Friday" },
  { code: "SAT", short: "Sat", long: "Saturday" },
  { code: "SUN", short: "Sun", long: "Sunday" },
] as const;

function displayName(type: "region" | "language" | "currency", code: string): string | null {
  try {
    const name = new Intl.DisplayNames(["en"], { type }).of(code);
    return name && name !== code ? name : null;
  } catch {
    return null;
  }
}

/** "MANUFACTURING" / "night_shift" → "Manufacturing" / "Night Shift". */
export function humanizeCode(code: string | null | undefined): string | null {
  if (!code || !code.trim()) return null;
  return code
    .trim()
    .toLowerCase()
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map((word) => word[0].toUpperCase() + word.slice(1))
    .join(" ");
}

/** "IN" → "India". */
export function countryName(code: string | null | undefined): string | null {
  if (!code || !code.trim()) return null;
  return displayName("region", code.trim().toUpperCase()) ?? code;
}

/** "IN" → "India (IN)". */
export function countryLabel(code: string | null | undefined): string | null {
  if (!code || !code.trim()) return null;
  const upper = code.trim().toUpperCase();
  const name = displayName("region", upper);
  return name ? `${name} (${upper})` : code;
}

/** "INR" → "Indian Rupee (INR · ₹)". */
export function currencyLabel(code: string | null | undefined): string | null {
  if (!code || !code.trim()) return null;
  const upper = code.trim().toUpperCase();
  const name = displayName("currency", upper);
  let symbol: string | null = null;
  try {
    symbol =
      new Intl.NumberFormat("en", { style: "currency", currency: upper, currencyDisplay: "narrowSymbol" })
        .formatToParts(0)
        .find((part) => part.type === "currency")?.value ?? null;
  } catch {
    symbol = null;
  }
  const suffix = symbol && symbol !== upper ? `${upper} · ${symbol}` : upper;
  return name ? `${name} (${suffix})` : code;
}

/** "en-IN" → "English (India)". */
export function languageLabel(code: string | null | undefined): string | null {
  if (!code || !code.trim()) return null;
  return displayName("language", code.trim()) ?? code;
}

/** "Asia/Kolkata" → "Kolkata (UTC+05:30)". */
export function timezoneLabel(tz: string | null | undefined): string | null {
  if (!tz || !tz.trim()) return null;
  try {
    const offset = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "longOffset" })
      .formatToParts(new Date())
      .find((part) => part.type === "timeZoneName")?.value;
    const city = tz.split("/").pop()?.replace(/_/g, " ");
    if (!offset) return tz;
    // Node/ICU versions differ: UTC itself is "GMT" in some and "GMT+00:00" in others.
    const utc = offset === "GMT" ? "UTC+00:00" : offset.replace("GMT", "UTC");
    return `${city} (${utc})`;
  } catch {
    return tz;
  }
}

function minutesOf(value: string): number | null {
  const match = /^(\d{1,2}):(\d{2})/.exec(value.trim());
  if (!match) return null;
  const hours = Number(match[1]);
  const minutes = Number(match[2]);
  if (hours > 23 || minutes > 59) return null;
  return hours * 60 + minutes;
}

/** "09:00:00" → "9:00 am"; "18:30" → "6:30 pm". Unparseable input is returned unchanged. */
export function clockLabel(value: string | null | undefined): string | null {
  if (!value || !value.trim()) return null;
  const total = minutesOf(value);
  if (total == null) return value;
  const hours = Math.floor(total / 60);
  const minutes = String(total % 60).padStart(2, "0");
  const meridiem = hours >= 12 ? "pm" : "am";
  const hour12 = hours % 12 === 0 ? 12 : hours % 12;
  return `${hour12}:${minutes} ${meridiem}`;
}

/** "09:00" → "18:00" = "9 hours"; overnight spans wrap ("22:00" → "06:00" = "8 hours"). */
export function durationBetween(start: string | null | undefined, end: string | null | undefined): string | null {
  if (!start || !end) return null;
  const from = minutesOf(start);
  const to = minutesOf(end);
  if (from == null || to == null) return null;
  let diff = to - from;
  if (diff <= 0) diff += 24 * 60;
  return minutesLabel(diff);
}

/** 540 → "9 hours"; 90 → "1h 30m"; 45 → "45 min". */
export function minutesLabel(total: number | null | undefined): string | null {
  if (total == null || !Number.isFinite(total)) return null;
  const hours = Math.floor(total / 60);
  const minutes = Math.round(total % 60);
  if (hours === 0) return `${minutes} min`;
  if (minutes === 0) return `${hours} ${hours === 1 ? "hour" : "hours"}`;
  return `${hours}h ${minutes}m`;
}

/** "09:00", "18:00" → "9:00 am – 6:00 pm". */
export function timeRangeLabel(start: string | null | undefined, end: string | null | undefined): string | null {
  const from = clockLabel(start);
  const to = clockLabel(end);
  if (!from || !to) return null;
  return `${from} – ${to}`;
}

/** 4 → "April – March". */
export function fiscalYearLabel(startMonth: number | null | undefined): string | null {
  if (!startMonth || startMonth < 1 || startMonth > 12) return null;
  const endMonth = startMonth === 1 ? 12 : startMonth - 1;
  return `${MONTH_NAMES[startMonth - 1]} – ${MONTH_NAMES[endMonth - 1]}`;
}

/** 1 → "January". */
export function monthName(month: number | null | undefined): string | null {
  if (!month || month < 1 || month > 12) return null;
  return MONTH_NAMES[month - 1];
}

/** Whole days from now until an instant (rounded up; negative once it has passed). */
export function daysUntil(iso: string | null | undefined, now: Date = new Date()): number | null {
  if (!iso) return null;
  const target = new Date(iso).getTime();
  if (Number.isNaN(target)) return null;
  return Math.ceil((target - now.getTime()) / (24 * 60 * 60 * 1000));
}

/** "Acme Manufacturing" → "AM". */
export function initials(name: string | null | undefined): string {
  return (
    (name ?? "")
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((word) => word[0]?.toUpperCase())
      .join("") || "?"
  );
}

/** "acme.com" → "https://acme.com". */
export function websiteHref(url: string): string {
  return /^https?:\/\//i.test(url) ? url : `https://${url}`;
}

/** A Google Maps link for a coordinate pair, or null if either half is missing or not a number. */
export function mapHref(
  latitude: string | number | null | undefined,
  longitude: string | number | null | undefined,
): string | null {
  if (latitude == null || longitude == null || latitude === "" || longitude === "") return null;
  const lat = Number(latitude);
  const lng = Number(longitude);
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null;
  return `https://www.google.com/maps?q=${lat},${lng}`;
}

/** 1500 → "1.5 km"; 200 → "200 m". */
export function distanceLabel(metres: number | null | undefined): string | null {
  if (metres == null || !Number.isFinite(metres)) return null;
  if (metres >= 1000) {
    const km = metres / 1000;
    return `${Number.isInteger(km) ? km : km.toFixed(1)} km`;
  }
  return `${metres} m`;
}

/** Joins non-blank address parts into display lines: street lines, "City, State PIN", country. */
export function addressLines(parts: {
  line1?: string | null;
  line2?: string | null;
  city?: string | null;
  state?: string | null;
  postalCode?: string | null;
  country?: string | null;
}): string[] {
  const cityLine = [parts.city, [parts.state, parts.postalCode].filter((p) => p && p.trim()).join(" ")]
    .filter((p) => p && p.trim())
    .join(", ");
  return [parts.line1, parts.line2, cityLine, parts.country].filter(
    (line): line is string => Boolean(line && line.trim()),
  );
}

/** Paise → "₹10,00,000" (Indian grouping; paise only when present). */
export function rupeesLabel(minor: number | null | undefined): string | null {
  if (minor == null || !Number.isFinite(minor)) return null;
  const rupees = minor / 100;
  return `₹${rupees.toLocaleString("en-IN", {
    minimumFractionDigits: Number.isInteger(rupees) ? 0 : 2,
    maximumFractionDigits: 2,
  })}`;
}

/** Paise → short Indian notation for tight spaces: "₹50K", "₹10L", "₹1.5Cr". */
export function compactRupees(minor: number | null | undefined): string | null {
  if (minor == null || !Number.isFinite(minor)) return null;
  const rupees = minor / 100;
  const trim = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(1).replace(/\.0$/, ""));
  if (rupees >= 1_00_00_000) return `₹${trim(rupees / 1_00_00_000)}Cr`;
  if (rupees >= 1_00_000) return `₹${trim(rupees / 1_00_000)}L`;
  if (rupees >= 1_000) return `₹${trim(rupees / 1_000)}K`;
  return `₹${trim(rupees)}`;
}

/** 90 → "90 days"; 1 → "1 day". */
export function daysLabel(days: number | null | undefined): string | null {
  if (days == null || !Number.isFinite(days)) return null;
  return `${days} ${days === 1 ? "day" : "days"}`;
}

/** 90 → "about 3 months"; 14 → "2 weeks"; null when it would not help (under a week). */
export function daysApproxHint(days: number | null | undefined): string | null {
  if (days == null || !Number.isFinite(days) || days < 7) return null;
  if (days < 28) {
    const weeks = Math.round(days / 7);
    return `${days % 7 === 0 ? "" : "about "}${weeks} ${weeks === 1 ? "week" : "weeks"}`;
  }
  const months = Math.round(days / 30);
  return `about ${months} ${months === 1 ? "month" : "months"}`;
}
