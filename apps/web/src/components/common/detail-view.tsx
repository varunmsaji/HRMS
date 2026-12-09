"use client";

import { ExternalLink, History, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/lib/auth/auth-context";
import { formatCompanyDateInZone } from "@/lib/dates/company-date";
import { useCompanyDatePattern } from "@/lib/dates/use-company-date";
import { initials } from "@/lib/display/format";
import { cn } from "@/lib/utils";

/**
 * Shared read-only building blocks for settings/detail pages, so every "view" screen reads the
 * same way: an identity header, sections as cards with an icon, label-over-value fields, and a
 * consistent "Not configured" for blanks.
 */

export const EMPTY_LABEL = "Not configured";

export function EmptyValue({ children = EMPTY_LABEL }: { children?: ReactNode }) {
  return <span className="font-normal italic text-foreground-disabled">{children}</span>;
}

type StatusTone = "success" | "info" | "warning" | "danger" | "secondary" | "outline";

/** Active/Inactive (or any other state) as a coloured chip. */
export function StatusBadge({
  active,
  label,
  tone,
}: {
  active?: boolean;
  label?: string;
  tone?: StatusTone;
}) {
  const resolvedTone: StatusTone = tone ?? (active === false ? "outline" : "success");
  const resolvedLabel = label ?? (active === false ? "Inactive" : "Active");
  return (
    <Badge variant={resolvedTone}>
      <span
        aria-hidden="true"
        className={cn(
          "size-1.5 rounded-full",
          resolvedTone === "outline" || resolvedTone === "secondary" ? "bg-foreground-disabled" : "bg-current",
        )}
      />
      {resolvedLabel}
    </Badge>
  );
}

/** Logo image with an initials fallback (also used when the image fails to load). */
export function EntityAvatar({
  name,
  imageUrl,
  color,
  icon: Icon,
  size = "lg",
}: {
  name: string;
  imageUrl?: string | null;
  color?: string | null;
  icon?: LucideIcon;
  size?: "md" | "lg";
}) {
  const [broken, setBroken] = useState(false);
  const box = size === "lg" ? "size-14 text-lg" : "size-10 text-sm";
  if (imageUrl && !broken) {
    return (
      // eslint-disable-next-line @next/next/no-img-element -- arbitrary customer-hosted image URL
      <img
        src={imageUrl}
        alt={`${name} logo`}
        onError={() => setBroken(true)}
        className={cn(box, "shrink-0 rounded-lg border border-border bg-white object-contain p-1")}
      />
    );
  }
  return (
    <span
      aria-hidden="true"
      className={cn(
        box,
        "flex shrink-0 items-center justify-center rounded-lg font-semibold",
        color ? "text-white" : "bg-primary-subtle text-primary",
      )}
      style={color ? { backgroundColor: color } : undefined}
    >
      {Icon ? <Icon className={size === "lg" ? "size-6" : "size-5"} /> : initials(name)}
    </span>
  );
}

/** Identity strip at the top of a detail view: avatar, name, status chip, subtitle, meta line. */
export function DetailHero({
  name,
  avatar,
  status,
  subtitle,
  meta,
  aside,
}: {
  name: string;
  avatar?: ReactNode;
  status?: ReactNode;
  subtitle?: ReactNode;
  meta?: Array<ReactNode | null | undefined | false>;
  aside?: ReactNode;
}) {
  const metaItems = (meta ?? []).filter(Boolean);
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
      {avatar}
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-xl font-semibold text-foreground">{name}</h2>
          {status}
        </div>
        {subtitle ? <p className="mt-0.5 text-sm text-foreground-secondary">{subtitle}</p> : null}
        {metaItems.length > 0 ? (
          <p className="mt-1 flex flex-wrap items-center gap-x-2 text-sm text-foreground-muted">
            {metaItems.map((item, index) => (
              <span key={index} className="inline-flex items-center gap-2">
                {index > 0 ? <span aria-hidden="true">·</span> : null}
                {item}
              </span>
            ))}
          </p>
        ) : null}
      </div>
      {aside}
    </div>
  );
}

/** A titled card holding one group of details. */
export function DetailSection({
  icon: Icon,
  title,
  description,
  className,
  children,
}: {
  icon?: LucideIcon;
  title: string;
  description?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section className={cn("rounded-lg border border-border bg-surface p-5", className)}>
      <header className="mb-4 flex items-start gap-3">
        {Icon ? (
          <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-primary-subtle text-primary">
            <Icon className="size-4" aria-hidden="true" />
          </span>
        ) : null}
        <div>
          <h3 className="text-sm font-semibold text-foreground">{title}</h3>
          {description ? <p className="text-xs text-foreground-muted">{description}</p> : null}
        </div>
      </header>
      {children}
    </section>
  );
}

/** Responsive grid of DetailFields. */
export function DetailGrid({
  columns = 2,
  className,
  children,
}: {
  columns?: 1 | 2 | 3 | 4;
  className?: string;
  children: ReactNode;
}) {
  const cols = {
    1: "grid-cols-1",
    2: "grid-cols-1 sm:grid-cols-2",
    3: "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3",
    4: "grid-cols-1 sm:grid-cols-2 lg:grid-cols-4",
  }[columns];
  return <dl className={cn("grid gap-4", cols, className)}>{children}</dl>;
}

/**
 * Label over value. Pass `value` for plain text (blank → "Not configured"), or `children` for
 * custom content. `hint` is a muted line under a present value.
 */
export function DetailField({
  label,
  value,
  hint,
  mono = false,
  empty,
  className,
  children,
}: {
  label: string;
  value?: string | number | null;
  hint?: ReactNode;
  mono?: boolean;
  empty?: ReactNode;
  className?: string;
  children?: ReactNode;
}) {
  const text = value == null ? "" : String(value);
  const hasValue = children != null || text.trim() !== "";
  return (
    <div className={cn("min-w-0", className)}>
      <dt className="text-xs font-medium text-foreground-muted">{label}</dt>
      <dd className={cn("mt-1 break-words text-sm font-medium text-foreground", mono && text && "font-mono")}>
        {children ?? (hasValue ? text : <EmptyValue>{empty ?? EMPTY_LABEL}</EmptyValue>)}
      </dd>
      {hasValue && hint ? <p className="mt-0.5 text-xs text-foreground-muted">{hint}</p> : null}
    </div>
  );
}

/** An address composed into lines, or the empty state. */
export function AddressValue({ lines }: { lines: string[] }) {
  if (lines.length === 0) return <EmptyValue />;
  return (
    <address className="not-italic leading-relaxed">
      {lines.map((line, index) => (
        <span key={`${index}-${line}`} className="block">
          {line}
        </span>
      ))}
    </address>
  );
}

/** A link inside a value; external links open in a new tab with an icon. */
export function LinkValue({ href, children }: { href: string; children: ReactNode }) {
  const external = /^https?:\/\//i.test(href);
  return (
    <a
      href={href}
      target={external ? "_blank" : undefined}
      rel={external ? "noopener noreferrer" : undefined}
      className="inline-flex items-center gap-1 break-all text-primary hover:underline"
    >
      {children}
      {external ? <ExternalLink className="size-3 shrink-0" aria-hidden="true" /> : null}
    </a>
  );
}

/** Icon + label + value row, for contact-style lists. */
export function IconLine({
  icon: Icon,
  label,
  children,
}: {
  icon: LucideIcon;
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="flex items-start gap-3">
      <Icon className="mt-0.5 size-4 shrink-0 text-foreground-muted" aria-hidden="true" />
      <div className="min-w-0">
        <p className="text-xs font-medium text-foreground-muted">{label}</p>
        <div className="text-sm font-medium text-foreground">{children}</div>
      </div>
    </div>
  );
}

/** Seven day chips: working, alternate (dashed) or off (muted). */
export function WeekDayChips({
  days,
}: {
  days: Array<{ code: string; short: string; long: string; state: "working" | "alternate" | "off" }>;
}) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {days.map((day) => {
        const meaning =
          day.state === "working" ? "working day" : day.state === "alternate" ? "alternate working day" : "day off";
        return (
          <span
            key={day.code}
            title={`${day.long}: ${meaning}`}
            aria-label={`${day.long}: ${meaning}`}
            className={cn(
              "inline-flex h-8 min-w-11 items-center justify-center rounded-md border px-2 text-xs font-medium",
              day.state === "working" && "border-primary-border bg-primary-subtle text-primary",
              day.state === "alternate" && "border-dashed border-primary-border text-primary",
              day.state === "off" && "border-border bg-muted text-foreground-disabled",
            )}
          >
            {day.short}
          </span>
        );
      })}
    </div>
  );
}

/** A link to another settings record (department, grade…), styled like a value. */
export function RecordLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="text-primary hover:underline">
      {children}
    </Link>
  );
}

/** "Added on" / "Last updated" card, dates in the company format and timezone. */
export function RecordDatesSection({
  noun,
  createdAt,
  updatedAt,
  className,
}: {
  noun: string;
  createdAt: string | null | undefined;
  updatedAt: string | null | undefined;
  className?: string;
}) {
  const { user } = useAuth();
  const tz = user?.company_timezone ?? "Asia/Kolkata";
  const pattern = useCompanyDatePattern();
  const created = createdAt ? formatCompanyDateInZone(createdAt, tz, pattern) : null;
  const updated = updatedAt ? formatCompanyDateInZone(updatedAt, tz, pattern) : null;
  return (
    <DetailSection
      icon={History}
      title="Record"
      description={`When this ${noun} was added and last changed.`}
      className={className}
    >
      <DetailGrid>
        <DetailField label="Added on" value={created} />
        <DetailField label="Last updated" value={updated} />
      </DetailGrid>
    </DetailSection>
  );
}

/** Small mono code chip, e.g. a branch or grade code. */
export function CodeChip({ children }: { children: ReactNode }) {
  return (
    <span className="rounded-sm border border-border bg-muted px-1.5 py-0.5 font-mono text-xs text-foreground-secondary">
      {children}
    </span>
  );
}

/** The status/code strip shown under a detail page's title. */
export function DetailStrip({ children }: { children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm text-foreground-secondary">
      {children}
    </div>
  );
}
