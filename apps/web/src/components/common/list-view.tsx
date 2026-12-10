"use client";

import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * Shared pieces for settings list pages: a one-line counts summary above the table and a
 * "name cell" with an icon tile, the linked name and a muted second line.
 */

export function ListSummary({
  items,
  className,
}: {
  items: Array<{ label: string; value: number | string; tone?: "default" | "success" | "muted" }>;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-wrap gap-2", className)}>
      {items.map((item) => (
        <span
          key={item.label}
          className={cn(
            "inline-flex items-baseline gap-1.5 rounded-md border px-3 py-1.5 text-sm",
            item.tone === "success"
              ? "border-success-border bg-success-subtle text-success"
              : item.tone === "muted"
                ? "border-border bg-muted text-foreground-muted"
                : "border-border bg-surface text-foreground",
          )}
        >
          <span className="font-semibold tabular-nums">{item.value}</span>
          <span className={item.tone ? "" : "text-foreground-muted"}>{item.label}</span>
        </span>
      ))}
    </div>
  );
}

export function EntityCell({
  icon: Icon,
  href,
  name,
  secondary,
  inactive = false,
}: {
  icon: LucideIcon;
  href: string;
  name: string;
  secondary?: ReactNode;
  inactive?: boolean;
}) {
  return (
    <div className="flex items-center gap-3">
      <span
        aria-hidden="true"
        className={cn(
          "flex size-9 shrink-0 items-center justify-center rounded-md",
          inactive ? "bg-muted text-foreground-disabled" : "bg-primary-subtle text-primary",
        )}
      >
        <Icon className="size-4" />
      </span>
      <div className="min-w-0">
        <Link href={href} className="font-medium text-foreground hover:text-primary hover:underline">
          {name}
        </Link>
        {secondary ? <div className="mt-0.5 text-xs text-foreground-muted">{secondary}</div> : null}
      </div>
    </div>
  );
}

/** Muted em-dash for an empty table cell, with a screen-reader label. */
export function EmptyCell({ label = "Not set" }: { label?: string }) {
  return (
    <span className="text-foreground-disabled">
      <span aria-hidden="true">—</span>
      <span className="sr-only">{label}</span>
    </span>
  );
}
