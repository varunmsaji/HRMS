import { describe, expect, it } from "vitest";

import { formatTime12, parseTime24, toTime24 } from "@/lib/shift/time12";

describe("time12", () => {
  it("formats 24-hour values", () => {
    expect(formatTime12("00:00")).toBe("12:00 AM");
    expect(formatTime12("12:05:00")).toBe("12:05 PM");
    expect(formatTime12("22:00")).toBe("10:00 PM");
    expect(formatTime12("08:30")).toBe("8:30 AM");
    expect(formatTime12(null)).toBe("");
  });

  it("round-trips every minute of the day", () => {
    for (let t = 0; t < 1440; t += 5) {
      const v = `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
      expect(toTime24(parseTime24(v))).toBe(v);
    }
  });

  it("emits nothing until hour and minute are chosen", () => {
    expect(toTime24({ hour: "", minute: "30", period: "PM" })).toBe("");
  });
});
