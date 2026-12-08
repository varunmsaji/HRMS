import { describe, expect, it } from "vitest";

import { buildFields, initialValues, sameValues, toPayload, validateValues } from "@/lib/automation/params";
import type { ParamSchema } from "@/lib/automation/types";

/** What the API serves for the missing-punch automation (`model_json_schema()`). */
const SCHEMA: ParamSchema = {
  properties: {
    notify_employee: { type: "boolean", default: true },
    lookback_days: { type: "integer", default: 3, minimum: 1, maximum: 14 },
    local_time: { type: "string", default: "10:30", pattern: "^([01]\\d|2[0-3]):[0-5]\\d$" },
    notify_manager: { type: "boolean", default: true },
    future_list: { type: "array" },
  },
};

describe("buildFields", () => {
  const fields = buildFields(SCHEMA);

  it("puts the run time first and gives every known setting a readable label", () => {
    expect(fields.map((f) => f.name)).toEqual(["local_time", "notify_employee", "lookback_days", "notify_manager"]);
    expect(fields[0]).toMatchObject({ kind: "time", label: "Run after" });
    expect(fields.find((f) => f.name === "lookback_days")).toMatchObject({ kind: "integer", min: 1, max: 14 });
  });

  it("skips a kind of setting it cannot edit instead of guessing", () => {
    expect(fields.some((f) => f.name === "future_list")).toBe(false);
  });

  it("falls back to a readable name for a setting it has no wording for", () => {
    const [field] = buildFields({ properties: { brand_new_flag: { type: "boolean" } } });
    expect(field.label).toBe("Brand new flag");
  });
});

describe("values", () => {
  const fields = buildFields(SCHEMA);

  it("starts from the saved rule over the defaults", () => {
    expect(initialValues({ a: 1, b: 2 }, { b: 5 })).toEqual({ a: 1, b: 5 });
    expect(initialValues({ a: 1 }, null)).toEqual({ a: 1 });
  });

  it("rejects out-of-range and non-whole numbers and a missing time", () => {
    expect(validateValues(fields, { local_time: "10:30", lookback_days: 3 })).toEqual({});
    expect(validateValues(fields, { local_time: "10:30", lookback_days: 0 }).lookback_days).toMatch(/at least 1/);
    expect(validateValues(fields, { local_time: "10:30", lookback_days: 15 }).lookback_days).toMatch(/at most 14/);
    expect(validateValues(fields, { local_time: "10:30", lookback_days: 2.5 }).lookback_days).toMatch(/whole number/);
    expect(validateValues(fields, { local_time: "10:30", lookback_days: "" }).lookback_days).toMatch(/whole number/);
    expect(validateValues(fields, { local_time: "", lookback_days: 3 }).local_time).toMatch(/time/);
  });

  it("sends numbers as numbers and keeps settings it does not show", () => {
    expect(toPayload(fields, { local_time: "09:00", lookback_days: "4" as unknown as number, notify_manager: false })).toEqual({
      local_time: "09:00",
      lookback_days: 4,
      notify_manager: false,
    });
  });

  it("compares saved and edited values", () => {
    expect(sameValues({ a: 1, b: true }, { a: 1, b: true })).toBe(true);
    expect(sameValues({ a: 1 }, { a: 2 })).toBe(false);
  });
});
