import { describe, expect, it } from "vitest";

import {
  addressLines,
  clockLabel,
  compactRupees,
  countryLabel,
  countryName,
  currencyLabel,
  daysApproxHint,
  daysLabel,
  daysUntil,
  distanceLabel,
  durationBetween,
  fiscalYearLabel,
  humanizeCode,
  initials,
  languageLabel,
  mapHref,
  minutesLabel,
  rupeesLabel,
  timeRangeLabel,
  timezoneLabel,
  websiteHref,
} from "@/lib/display/format";

describe("display formatters", () => {
  it("returns null for blank input so callers can show an empty state", () => {
    expect(humanizeCode(null)).toBeNull();
    expect(countryLabel("")).toBeNull();
    expect(currencyLabel(undefined)).toBeNull();
    expect(languageLabel("  ")).toBeNull();
    expect(timezoneLabel(null)).toBeNull();
    expect(clockLabel(null)).toBeNull();
    expect(fiscalYearLabel(null)).toBeNull();
  });

  it("names countries, currencies and languages", () => {
    expect(countryName("IN")).toBe("India");
    expect(countryLabel("in")).toBe("India (IN)");
    expect(currencyLabel("INR")).toBe("Indian Rupee (INR · ₹)");
    expect(languageLabel("en-IN")).toBe("English (India)");
  });

  it("falls back to the raw code when it cannot name it", () => {
    expect(countryLabel("ZZZ")).toBe("ZZZ");
    expect(timezoneLabel("Not/AZone")).toBe("Not/AZone");
  });

  it("shows a timezone with its UTC offset", () => {
    expect(timezoneLabel("Asia/Kolkata")).toBe("Kolkata (UTC+05:30)");
    expect(timezoneLabel("UTC")).toBe("UTC (UTC+00:00)");
  });

  it("formats clock times and ranges", () => {
    expect(clockLabel("09:00:00")).toBe("9:00 am");
    expect(clockLabel("00:15")).toBe("12:15 am");
    expect(clockLabel("12:00")).toBe("12:00 pm");
    expect(clockLabel("18:30")).toBe("6:30 pm");
    expect(clockLabel("later")).toBe("later");
    expect(timeRangeLabel("09:00", "18:00")).toBe("9:00 am – 6:00 pm");
  });

  it("measures durations, wrapping overnight", () => {
    expect(durationBetween("09:00", "18:00")).toBe("9 hours");
    expect(durationBetween("22:00", "06:00")).toBe("8 hours");
    expect(durationBetween("09:00", "10:30")).toBe("1h 30m");
    expect(minutesLabel(45)).toBe("45 min");
    expect(minutesLabel(60)).toBe("1 hour");
  });

  it("describes the fiscal year as a month range", () => {
    expect(fiscalYearLabel(4)).toBe("April – March");
    expect(fiscalYearLabel(1)).toBe("January – December");
    expect(fiscalYearLabel(13)).toBeNull();
  });

  it("counts days until an instant", () => {
    const now = new Date("2026-12-08T00:00:00Z");
    expect(daysUntil("2026-12-18T00:00:00Z", now)).toBe(10);
    expect(daysUntil("2026-12-01T00:00:00Z", now)).toBe(-7);
    expect(daysUntil("nope", now)).toBeNull();
  });

  it("builds helper strings", () => {
    expect(humanizeCode("NIGHT_SHIFT")).toBe("Night Shift");
    expect(initials("Acme Manufacturing Ltd")).toBe("AM");
    expect(initials("")).toBe("?");
    expect(websiteHref("acme.com")).toBe("https://acme.com");
    expect(websiteHref("http://acme.com")).toBe("http://acme.com");
    expect(mapHref("12.97", "77.59")).toBe("https://www.google.com/maps?q=12.97,77.59");
    expect(mapHref(null, "77.59")).toBeNull();
    expect(distanceLabel(200)).toBe("200 m");
    expect(distanceLabel(1500)).toBe("1.5 km");
  });

  it("composes address lines, skipping blanks", () => {
    expect(
      addressLines({
        line1: "12 MG Road",
        line2: null,
        city: "Bengaluru",
        state: "Karnataka",
        postalCode: "560001",
        country: "India",
      }),
    ).toEqual(["12 MG Road", "Bengaluru, Karnataka 560001", "India"]);
    expect(addressLines({})).toEqual([]);
  });
});

describe("money and day formatters", () => {
  it("formats rupees from paise", () => {
    expect(rupeesLabel(100000000)).toBe("₹10,00,000");
    expect(rupeesLabel(150)).toBe("₹1.50");
    expect(rupeesLabel(null)).toBeNull();
  });

  it("compacts rupees for tight spaces", () => {
    expect(compactRupees(100000000)).toBe("₹10L");
    expect(compactRupees(1500000000)).toBe("₹1.5Cr");
    expect(compactRupees(5000000)).toBe("₹50K");
    expect(compactRupees(50000)).toBe("₹500");
  });

  it("describes day counts", () => {
    expect(daysLabel(1)).toBe("1 day");
    expect(daysLabel(90)).toBe("90 days");
    expect(daysApproxHint(90)).toBe("about 3 months");
    expect(daysApproxHint(14)).toBe("2 weeks");
    expect(daysApproxHint(10)).toBe("about 1 week");
    expect(daysApproxHint(3)).toBeNull();
  });
});
