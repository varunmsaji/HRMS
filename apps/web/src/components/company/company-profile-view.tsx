"use client";

import {
  Building2,
  CalendarClock,
  Globe,
  Mail,
  MapPin,
  Palette,
  Phone,
  ShieldCheck,
} from "lucide-react";

import { CompanyCodeCard } from "@/components/company/company-code-card";
import {
  AddressValue,
  DetailField,
  DetailGrid,
  DetailHero,
  DetailSection,
  EmptyValue,
  EntityAvatar,
  IconLine,
  LinkValue,
  StatusBadge,
  WeekDayChips,
} from "@/components/common/detail-view";
import { businessToday } from "@/lib/attendance/format";
import type { CompanyProfile } from "@/lib/company/types";
import { formatCompanyDate, formatCompanyDateInZone } from "@/lib/dates/company-date";
import {
  WEEK_DAYS,
  addressLines,
  countryLabel,
  countryName,
  currencyLabel,
  daysUntil,
  durationBetween,
  fiscalYearLabel,
  humanizeCode,
  languageLabel,
  timeRangeLabel,
  timezoneLabel,
  websiteHref,
} from "@/lib/display/format";

const STATUS_DISPLAY: Record<string, { label: string; tone: "success" | "info" | "warning" | "danger" }> = {
  ACTIVE: { label: "Active", tone: "success" },
  TRIAL: { label: "Trial", tone: "info" },
  PENDING_APPROVAL: { label: "Pending approval", tone: "warning" },
  SUSPENDED: { label: "Suspended", tone: "danger" },
};

export function CompanyProfileView({ profile }: { profile: CompanyProfile }) {
  const dateFormat = profile.locale?.date_format;
  const statusInfo = STATUS_DISPLAY[profile.status];
  const status = (
    <StatusBadge
      label={statusInfo?.label ?? humanizeCode(profile.status) ?? profile.status}
      tone={statusInfo?.tone ?? "secondary"}
    />
  );
  const primaryColor = profile.branding?.theme?.primary_color ?? null;
  const logoUrl = profile.branding?.logo_url ?? null;

  const working = new Set(profile.working_days.filter((d) => d.is_working).map((d) => d.day));
  const alternate = new Set(
    profile.working_days.filter((d) => !d.is_working && d.is_alternate).map((d) => d.day),
  );
  const weekDays = WEEK_DAYS.map((day) => ({
    ...day,
    state: working.has(day.code)
      ? ("working" as const)
      : alternate.has(day.code)
        ? ("alternate" as const)
        : ("off" as const),
  }));

  const trialDaysLeft = profile.status === "TRIAL" ? daysUntil(profile.trial_ends_at) : null;
  const trialEnds = profile.trial_ends_at
    ? formatCompanyDateInZone(profile.trial_ends_at, profile.timezone, dateFormat)
    : null;
  const onboarded = profile.onboarded_at
    ? formatCompanyDateInZone(profile.onboarded_at, profile.timezone, dateFormat)
    : null;

  const address = profile.address;
  const hours = profile.business_hours;
  const industry = humanizeCode(profile.industry_code);
  const size = profile.company_size ? `${profile.company_size} employees` : null;

  return (
    <div className="space-y-6">
      <DetailHero
        name={profile.name}
        avatar={<EntityAvatar name={profile.name} imageUrl={logoUrl} color={primaryColor} />}
        status={status}
        subtitle={profile.legal_name && profile.legal_name !== profile.name ? profile.legal_name : null}
        meta={[industry, size, countryName(profile.country_code)]}
      />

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
        <DetailSection icon={Building2} title="Business details" description="How your company is registered.">
          <DetailGrid>
            <DetailField label="Company name" value={profile.name} />
            <DetailField label="Legal name" value={profile.legal_name} />
            <DetailField label="Registration number" value={profile.registration_number} mono />
            <DetailField label="Industry" value={industry} />
            <DetailField label="Company size" value={size} />
            <DetailField label="Country" value={countryLabel(profile.country_code)} />
            <DetailField label="Currency" value={currencyLabel(profile.currency)} />
            <DetailField label="Timezone" value={timezoneLabel(profile.timezone)} hint={profile.timezone} />
          </DetailGrid>
        </DetailSection>

        <DetailSection icon={Mail} title="Contact & address" description="Where people can reach you.">
          <div className="space-y-4">
            <IconLine icon={Mail} label="Email">
              {profile.contact?.email ? (
                <LinkValue href={`mailto:${profile.contact.email}`}>{profile.contact.email}</LinkValue>
              ) : (
                <EmptyValue />
              )}
            </IconLine>
            <IconLine icon={Phone} label="Phone">
              {profile.contact?.phone ? (
                <LinkValue href={`tel:${profile.contact.phone.replace(/\s+/g, "")}`}>
                  {profile.contact.phone}
                </LinkValue>
              ) : (
                <EmptyValue />
              )}
            </IconLine>
            <IconLine icon={Globe} label="Website">
              {profile.contact?.website ? (
                <LinkValue href={websiteHref(profile.contact.website)}>{profile.contact.website}</LinkValue>
              ) : (
                <EmptyValue />
              )}
            </IconLine>
            <IconLine icon={MapPin} label="Registered address">
              <AddressValue
                lines={addressLines({
                  line1: address?.line1,
                  line2: address?.line2,
                  city: address?.city,
                  state: address?.state,
                  postalCode: address?.postal_code,
                  country: countryName(address?.country_code),
                })}
              />
            </IconLine>
          </div>
        </DetailSection>

        <DetailSection
          icon={CalendarClock}
          title="Work week & regional settings"
          description="Defaults used across attendance, leave and payroll."
        >
          <DetailGrid>
            <DetailField
              label="Working days"
              className="sm:col-span-2"
              hint={`${working.size} working ${working.size === 1 ? "day" : "days"} a week${
                alternate.size > 0 ? ` · ${alternate.size} alternate` : ""
              }`}
            >
              <WeekDayChips days={weekDays} />
            </DetailField>
            <DetailField
              label="Business hours"
              value={timeRangeLabel(hours?.start_time, hours?.end_time)}
              hint={(() => {
                const span = durationBetween(hours?.start_time, hours?.end_time);
                return span ? `${span} a day` : null;
              })()}
            />
            <DetailField label="Financial year" value={fiscalYearLabel(profile.fiscal_year?.start_month)} />
            <DetailField label="Language" value={languageLabel(profile.locale?.language_code)} />
            <DetailField
              label="Date format"
              value={dateFormat ?? null}
              hint={
                dateFormat
                  ? `Today shows as ${formatCompanyDate(businessToday(profile.timezone), dateFormat)}`
                  : null
              }
              mono
            />
          </DetailGrid>
        </DetailSection>

        <DetailSection icon={Palette} title="Branding" description="How your company appears in the app.">
          <DetailGrid>
            <DetailField label="Logo">
              {logoUrl ? (
                <EntityAvatar name={profile.name} imageUrl={logoUrl} color={primaryColor} />
              ) : (
                <EmptyValue />
              )}
            </DetailField>
            <DetailField label="Brand colour">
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
                <EmptyValue />
              )}
            </DetailField>
          </DetailGrid>
        </DetailSection>

        <DetailSection
          icon={ShieldCheck}
          title="Account"
          description="Your subscription status and key dates."
          className="lg:col-span-2"
        >
          <DetailGrid columns={4}>
            <DetailField label="Status">{status}</DetailField>
            <DetailField label="Member since" value={onboarded} />
            <DetailField label={profile.status === "TRIAL" ? "Trial ends" : "Trial ended"} value={trialEnds} />
            <DetailField label="Subdomain" value={profile.subdomain} mono />
          </DetailGrid>
        </DetailSection>
      </div>
    </div>
  );
}
