"use client";

import { useState, type ReactNode } from "react";
import {
  Building2,
  CalendarClock,
  Globe,
  Mail,
  MapPin,
  Palette,
  Phone,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";

import { CompanyCodeCard } from "@/components/company/company-code-card";
import { Badge } from "@/components/ui/badge";
import type { CompanyProfile } from "@/lib/company/types";
import { formatCompanyDate, formatCompanyDateInZone } from "@/lib/dates/company-date";

// ---------------------------------------------------------------------------------------------
// Formatting helpers: turn the stored codes (IN, INR, en-IN, 4, 09:00:00…) into what a person
// actually reads. Every helper falls back to the raw value rather than hiding it.
// ---------------------------------------------------------------------------------------------

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

const WEEK = [
  { code: "MON", short: "Mon", long: "Monday" },
  { code: "TUE", short: "Tue", long: "Tuesday" },
  { code: "WED", short: "Wed", long: "Wednesday" },
  { code: "THU", short: "Thu", long: "Thursday" },
  { code: "FRI", short: "Fri", long: "Friday" },
  { code: "SAT", short: "Sat", long: "Saturday" },
  { code: "SUN", short: "Sun", long: "Sunday" },
] as const;

type StatusVariant = "success" | "info" | "warning" | "danger" | "secondary";

const STATUS_DISPLAY: Record<string, { label: string; variant: StatusVariant }> = {
  ACTIVE: { label: "Active", variant: "success" },
  TRIAL: { label: "Trial", variant: "info" },
  PENDING_APPROVAL: { label: "Pending approval", variant: "warning" },
  SUSPENDED: { label: "Suspended", variant: "danger" },
};

function displayName(type: "region" | "language" | "currency", code: string): string | null {
  try {
    const name = new Intl.DisplayNames(["en"], { type }).of(code);
    return name && name !== code ? name : null;
  } catch {
    return null;
  }
}

function humanize(code: string): string {
  return code
    .toLowerCase()
    .split(/[_\s]+/)
    .filter(Boolean)
    .map((word) => word[0].toUpperCase() + word.slice(1))
    .join(" ");
}

function countryName(code: string | null | undefined): string | null {
  if (!code) return null;
  return displayName("region", code.toUpperCase()) ?? code;
}

function countryLabel(code: string | null | undefined): string | null {
  if (!code) return null;
  const name = displayName("region", code.toUpperCase());
  return name ? `${name} (${code.toUpperCase()})` : code;
}

function currencyLabel(code: string | null | undefined): string | null {
  if (!code) return null;
  const name = displayName("currency", code.toUpperCase());
  let symbol: string | null = null;
  try {
    symbol =
      new Intl.NumberFormat("en", { style: "currency", currency: code, currencyDisplay: "narrowSymbol" })
        .formatToParts(0)
        .find((part) => part.type === "currency")?.value ?? null;
  } catch {
    symbol = null;
  }
  const suffix = symbol && symbol !== code ? `${code} · ${symbol}` : code;
  return name ? `${name} (${suffix})` : code;
}

function languageLabel(code: string | null | undefined): string | null {
  if (!code) return null;
  return displayName("language", code) ?? code;
}

function timezoneLabel(tz: string | null | undefined): string | null {
  if (!tz) return null;
  try {
    const offset = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "longOffset" })
      .formatToParts(new Date())
      .find((part) => part.type === "timeZoneName")?.value;
    const city = tz.split("/").pop()?.replace(/_/g, " ");
    return offset ? `${city} (${offset.replace("GMT", "UTC")})` : tz;
  } catch {
    return tz;
  }
}

/** "09:00:00" → "9:00 am" */
function clockLabel(value: string): string {
  const match = /^(\d{1,2}):(\d{2})/.exec(value);
  if (!match) return value;
  const hours = Number(match[1]);
  const meridiem = hours >= 12 ? "pm" : "am";
  const hour12 = hours % 12 === 0 ? 12 : hours % 12;
  return `${hour12}:${match[2]} ${meridiem}`;
}

function minutesOf(value: string): number | null {
  const match = /^(\d{1,2}):(\d{2})/.exec(value);
  return match ? Number(match[1]) * 60 + Number(match[2]) : null;
}

function durationLabel(start: string, end: string): string | null {
  const from = minutesOf(start);
  const to = minutesOf(end);
  if (from == null || to == null) return null;
  let diff = to - from;
  if (diff <= 0) diff += 24 * 60;
  const hours = Math.floor(diff / 60);
  const minutes = diff % 60;
  return minutes ? `${hours}h ${minutes}m a day` : `${hours} hours a day`;
}

function fiscalYearLabel(startMonth: number | null | undefined): string | null {
  if (!startMonth || startMonth < 1 || startMonth > 12) return null;
  const endMonth = startMonth === 1 ? 12 : startMonth - 1;
  return `${MONTHS[startMonth - 1]} – ${MONTHS[endMonth - 1]}`;
}

function todayIso(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

function daysUntil(iso: string): number | null {
  const target = new Date(iso).getTime();
  if (Number.isNaN(target)) return null;
  return Math.ceil((target - Date.now()) / (24 * 60 * 60 * 1000));
}

function initials(name: string): string {
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((word) => word[0]?.toUpperCase())
      .join("") || "?"
  );
}

function websiteHref(url: string): string {
  return /^https?:\/\//i.test(url) ? url : `https://${url}`;
}

// ---------------------------------------------------------------------------------------------
// Building blocks
// ---------------------------------------------------------------------------------------------

const EMPTY = "Not configured";

function Empty() {
  return <span className="font-normal italic text-foreground-disabled">{EMPTY}</span>;
}

function Field({
  label,
  value,
  hint,
  mono = false,
  children,
}: {
  label: string;
  value?: string | null;
  hint?: string | null;
  mono?: boolean;
  children?: ReactNode;
}) {
  const hasValue = children != null || Boolean(value && value.trim());
  return (
    <div className="min-w-0">
      <dt className="text-xs font-medium text-foreground-muted">{label}</dt>
      <dd
        className={`mt-1 break-words text-sm font-medium text-foreground ${
          mono && value ? "font-mono" : ""
        }`}
      >
        {children ?? (hasValue ? value : <Empty />)}
      </dd>
      {hasValue && hint ? <p className="mt-0.5 text-xs text-foreground-muted">{hint}</p> : null}
    </div>
  );
}

function Section({
  icon: Icon,
  title,
  description,
  className = "",
  children,
}: {
  icon: LucideIcon;
  title: string;
  description: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section className={`rounded-lg border border-border bg-surface p-5 ${className}`}>
      <header className="mb-4 flex items-start gap-3">
        <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-primary-subtle text-primary">
          <Icon className="size-4" aria-hidden="true" />
        </span>
        <div>
          <h3 className="text-sm font-semibold text-foreground">{title}</h3>
          <p className="text-xs text-foreground-muted">{description}</p>
        </div>
      </header>
      {children}
    </section>
  );
}

function ContactLine({
  icon: Icon,
  label,
  value,
  href,
}: {
  icon: LucideIcon;
  label: string;
  value: string | null | undefined;
  href?: string;
}) {
  const external = href?.startsWith("http");
  return (
    <div className="flex items-start gap-3">
      <Icon className="mt-0.5 size-4 shrink-0 text-foreground-muted" aria-hidden="true" />
      <div className="min-w-0">
        <p className="text-xs font-medium text-foreground-muted">{label}</p>
        <p className="break-all text-sm font-medium text-foreground">
          {!value ? (
            <Empty />
          ) : href ? (
            <a
              href={href}
              target={external ? "_blank" : undefined}
              rel={external ? "noopener noreferrer" : undefined}
              className="text-primary hover:underline"
            >
              {value}
            </a>
          ) : (
            value
          )}
        </p>
      </div>
    </div>
  );
}

function CompanyAvatar({
  name,
  logoUrl,
  color,
}: {
  name: string;
  logoUrl?: string | null;
  color?: string | null;
}) {
  const [broken, setBroken] = useState(false);
  if (logoUrl && !broken) {
    return (
      // eslint-disable-next-line @next/next/no-img-element -- arbitrary customer-hosted logo URL
      <img
        src={logoUrl}
        alt={`${name} logo`}
        onError={() => setBroken(true)}
        className="size-16 shrink-0 rounded-lg border border-border bg-white object-contain p-1"
      />
    );
  }
  return (
    <span
      aria-hidden="true"
      className={`flex size-16 shrink-0 items-center justify-center rounded-lg text-xl font-semibold ${
        color ? "text-white" : "bg-primary-subtle text-primary"
      }`}
      style={color ? { backgroundColor: color } : undefined}
    >
      {initials(name)}
    </span>
  );
}

// ---------------------------------------------------------------------------------------------
// The view
// ---------------------------------------------------------------------------------------------

export function CompanyProfileView({ profile }: { profile: CompanyProfile }) {
  const dateFormat = profile.locale?.date_format;
  const status = STATUS_DISPLAY[profile.status] ?? {
    label: humanize(profile.status),
    variant: "secondary" as const,
  };
  const primaryColor = profile.branding?.theme?.primary_color ?? null;
  const logoUrl = profile.branding?.logo_url ?? null;
  const workingDays = new Set(profile.working_days.filter((d) => d.is_working).map((d) => d.day));
  const alternateDays = new Set(
    profile.working_days.filter((d) => !d.is_working && d.is_alternate).map((d) => d.day),
  );

  const trialDaysLeft =
    profile.status === "TRIAL" && profile.trial_ends_at ? daysUntil(profile.trial_ends_at) : null;
  const trialEnds = profile.trial_ends_at
    ? formatCompanyDateInZone(profile.trial_ends_at, profile.timezone, dateFormat)
    : null;
  const onboarded = profile.onboarded_at
    ? formatCompanyDateInZone(profile.onboarded_at, profile.timezone, dateFormat)
    : null;

  const address = profile.address;
  const addressLines = [
    address?.line1,
    address?.line2,
    [address?.city, address?.state, address?.postal_code].filter(Boolean).join(", "),
    countryName(address?.country_code),
  ].filter((line): line is string => Boolean(line && line.trim()));

  const hours = profile.business_hours;
  const hasHours = Boolean(hours?.start_time && hours?.end_time);

  const subtitleBits = [
    profile.industry_code ? humanize(profile.industry_code) : null,
    profile.company_size ? `${profile.company_size} employees` : null,
    countryName(profile.country_code),
  ].filter(Boolean);

  return (
    <div className="space-y-6">
      {/* Identity header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
        <CompanyAvatar name={profile.name} logoUrl={logoUrl} color={primaryColor} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-xl font-semibold text-foreground">{profile.name}</h2>
            <Badge variant={status.variant}>{status.label}</Badge>
          </div>
          {profile.legal_name && profile.legal_name !== profile.name ? (
            <p className="mt-0.5 text-sm text-foreground-secondary">{profile.legal_name}</p>
          ) : null}
          {subtitleBits.length > 0 ? (
            <p className="mt-1 text-sm text-foreground-muted">{subtitleBits.join(" · ")}</p>
          ) : null}
        </div>
      </div>

      {trialDaysLeft != null ? (
        <div
          className={`flex flex-wrap items-center gap-2 rounded-md border px-4 py-3 text-sm ${
            trialDaysLeft <= 7
              ? "border-warning-border bg-warning-subtle text-warning"
              : "border-info-border bg-info-subtle text-info"
          }`}
        >
          <CalendarClock className="size-4" aria-hidden="true" />
          {trialDaysLeft > 0 ? (
            <span>
              Your trial ends on <strong>{trialEnds}</strong> · {trialDaysLeft}{" "}
              {trialDaysLeft === 1 ? "day" : "days"} left
            </span>
          ) : (
            <span>
              Your trial ended on <strong>{trialEnds}</strong>
            </span>
          )}
        </div>
      ) : null}

      <CompanyCodeCard code={profile.login_code} />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Section icon={Building2} title="Business details" description="How your company is registered.">
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Company name" value={profile.name} />
            <Field label="Legal name" value={profile.legal_name} />
            <Field label="Registration number" value={profile.registration_number} mono />
            <Field
              label="Industry"
              value={profile.industry_code ? humanize(profile.industry_code) : null}
            />
            <Field
              label="Company size"
              value={profile.company_size ? `${profile.company_size} employees` : null}
            />
            <Field label="Country" value={countryLabel(profile.country_code)} />
            <Field label="Currency" value={currencyLabel(profile.currency)} />
            <Field label="Timezone" value={timezoneLabel(profile.timezone)} hint={profile.timezone} />
          </dl>
        </Section>

        <Section icon={Mail} title="Contact & address" description="Where people can reach you.">
          <div className="space-y-4">
            <ContactLine
              icon={Mail}
              label="Email"
              value={profile.contact?.email}
              href={profile.contact?.email ? `mailto:${profile.contact.email}` : undefined}
            />
            <ContactLine
              icon={Phone}
              label="Phone"
              value={profile.contact?.phone}
              href={
                profile.contact?.phone ? `tel:${profile.contact.phone.replace(/\s+/g, "")}` : undefined
              }
            />
            <ContactLine
              icon={Globe}
              label="Website"
              value={profile.contact?.website}
              href={profile.contact?.website ? websiteHref(profile.contact.website) : undefined}
            />
            <div className="flex items-start gap-3">
              <MapPin className="mt-0.5 size-4 shrink-0 text-foreground-muted" aria-hidden="true" />
              <div className="min-w-0">
                <p className="text-xs font-medium text-foreground-muted">Registered address</p>
                {addressLines.length > 0 ? (
                  <address className="text-sm font-medium not-italic leading-relaxed text-foreground">
                    {addressLines.map((line, index) => (
                      <span key={`${index}-${line}`} className="block">
                        {line}
                      </span>
                    ))}
                  </address>
                ) : (
                  <p className="text-sm">
                    <Empty />
                  </p>
                )}
              </div>
            </div>
          </div>
        </Section>

        <Section
          icon={CalendarClock}
          title="Work week & regional settings"
          description="Defaults used across attendance, leave and payroll."
        >
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <dt className="text-xs font-medium text-foreground-muted">Working days</dt>
              <dd className="mt-2 flex flex-wrap gap-1.5">
                {WEEK.map((day) => {
                  const working = workingDays.has(day.code);
                  const alternate = alternateDays.has(day.code);
                  const meaning = working ? "working day" : alternate ? "alternate working day" : "day off";
                  return (
                    <span
                      key={day.code}
                      title={`${day.long}: ${meaning}`}
                      aria-label={`${day.long}: ${meaning}`}
                      className={`inline-flex h-8 min-w-11 items-center justify-center rounded-md border px-2 text-xs font-medium ${
                        working
                          ? "border-primary-border bg-primary-subtle text-primary"
                          : alternate
                            ? "border-dashed border-primary-border text-primary"
                            : "border-border bg-muted text-foreground-disabled"
                      }`}
                    >
                      {day.short}
                    </span>
                  );
                })}
              </dd>
              <p className="mt-1.5 text-xs text-foreground-muted">
                {workingDays.size} working {workingDays.size === 1 ? "day" : "days"} a week
                {alternateDays.size > 0 ? ` · ${alternateDays.size} alternate` : ""}
              </p>
            </div>
            <Field
              label="Business hours"
              value={hasHours ? `${clockLabel(hours!.start_time)} – ${clockLabel(hours!.end_time)}` : null}
              hint={hasHours ? durationLabel(hours!.start_time, hours!.end_time) : null}
            />
            <Field label="Financial year" value={fiscalYearLabel(profile.fiscal_year?.start_month)} />
            <Field label="Language" value={languageLabel(profile.locale?.language_code)} />
            <Field
              label="Date format"
              value={dateFormat ?? null}
              hint={dateFormat ? `Today shows as ${formatCompanyDate(todayIso(), dateFormat)}` : null}
              mono
            />
          </dl>
        </Section>

        <Section icon={Palette} title="Branding" description="How your company appears in the app.">
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Logo">
              {logoUrl ? (
                <CompanyAvatar name={profile.name} logoUrl={logoUrl} color={primaryColor} />
              ) : (
                <Empty />
              )}
            </Field>
            <Field label="Brand colour">
              {primaryColor ? (
                <span className="flex items-center gap-2">
                  <span
                    aria-hidden="true"
                    className="size-6 rounded-md border border-border"
                    style={{ backgroundColor: primaryColor }}
                  />
                  <span className="font-mono uppercase">{primaryColor}</span>
                </span>
              ) : (
                <Empty />
              )}
            </Field>
          </dl>
        </Section>

        <Section
          icon={ShieldCheck}
          title="Account"
          description="Your subscription status and key dates."
          className="lg:col-span-2"
        >
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="Status">
              <Badge variant={status.variant}>{status.label}</Badge>
            </Field>
            <Field label="Member since" value={onboarded} />
            <Field label={profile.status === "TRIAL" ? "Trial ends" : "Trial ended"} value={trialEnds} />
            <Field label="Subdomain" value={profile.subdomain} mono />
          </dl>
        </Section>
      </div>
    </div>
  );
}
