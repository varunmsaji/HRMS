import { describe, expect, it } from "vitest";

import { EMPTY_ADDRESS_INFO, validateAddressInfo } from "@/lib/onboarding/public-wizard";

const present = (pincode: string, countryCode: string) =>
  validateAddressInfo({ ...EMPTY_ADDRESS_INFO, pincode, countryCode }).pincode;
const permanent = (permanentPincode: string, permanentCountryCode: string) =>
  validateAddressInfo({
    ...EMPTY_ADDRESS_INFO,
    permanentSameAsPresent: false,
    permanentPincode,
    permanentCountryCode,
  }).permanentPincode;

describe.each([
  ["present address", present],
  ["permanent address", permanent],
])("postcode in the %s", (_name, check) => {
  it("needs a six-digit PIN code in India", () => {
    expect(check("560001", "IN")).toBeUndefined();
    expect(check("SW1A 1AA", "in")).toBe("Enter a valid 6-digit PIN code.");
  });

  it("accepts other countries' postcodes, and any postcode when the country is blank", () => {
    expect(check("SW1A 1AA", "GB")).toBeUndefined();
    expect(check("10001-1234", "US")).toBeUndefined();
    expect(check("SW1A 1AA", "")).toBeUndefined();
  });

  it("still refuses what the API would refuse, and allows a blank", () => {
    expect(check("!!", "GB")).toBe("Enter a valid postcode.");
    expect(check("", "IN")).toBeUndefined();
  });
});
