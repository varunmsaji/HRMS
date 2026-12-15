import type { Employee } from "@/lib/employee/types";
import {
  EMPTY_ADDRESS_INFO,
  EMPTY_EMERGENCY_CONTACT,
  validateAddressInfo,
  validateEmergencyContact,
  type AddressInfoFormValues,
  type EmergencyContactFormValues,
} from "@/lib/onboarding/public-wizard";

export interface EmployeeFormValues {
  firstName: string;
  middleName: string;
  lastName: string;
  dateOfBirth: string;
  gender: string;
  bloodGroup: string;
  maritalStatus: string;
  nationality: string;
  fatherOrHusbandName: string;
  personalEmail: string;
  personalMobile: string;
  address: AddressInfoFormValues;
  emergency: EmergencyContactFormValues;
}

type FlatKey = Exclude<keyof EmployeeFormValues, "address" | "emergency">;

export type EmployeeFormErrors = Partial<Record<FlatKey, string>> & {
  address?: Partial<Record<keyof AddressInfoFormValues, string>>;
  emergency?: Partial<Record<keyof EmergencyContactFormValues, string>>;
};

export const EMPTY_EMPLOYEE_FORM_VALUES: EmployeeFormValues = {
  firstName: "",
  middleName: "",
  lastName: "",
  dateOfBirth: "",
  gender: "",
  bloodGroup: "",
  maritalStatus: "",
  nationality: "",
  fatherOrHusbandName: "",
  personalEmail: "",
  personalMobile: "",
  address: EMPTY_ADDRESS_INFO,
  emergency: EMPTY_EMERGENCY_CONTACT,
};

// Free-text on the backend (max-length only, no enum), so these are picker conveniences, not a
// schema. The employee's own gender and marital status use the onboarding values instead
// (`GENDER_VALUES`/`MARITAL_STATUS_VALUES` in lib/onboarding/public-wizard), which payroll
// matches against; GENDER_OPTIONS remains for the dependents form.
export const GENDER_OPTIONS = ["Male", "Female", "Other", "Prefer not to say"];
export const BLOOD_GROUP_OPTIONS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function isBlank(values: object, ignore: string[] = []): boolean {
  return Object.entries(values).every(([key, value]) =>
    ignore.includes(key) ? true : typeof value === "string" ? value.trim() === "" : !value,
  );
}

export const isAddressBlank = (values: AddressInfoFormValues) =>
  isBlank(values, ["permanentSameAsPresent"]);
export const isEmergencyBlank = (values: EmergencyContactFormValues) => isBlank(values);

/** The address section as `Employee` columns: the present address goes to `present_*`, the
 * same mapping onboarding activation uses (`_address_info_to_employee_fields`). The permanent
 * address is cleared when it is the same as the present one. */
export function addressToEmployeeFields(values: AddressInfoFormValues): Record<string, unknown> {
  const text = (value: string) => value.trim() || null;
  const separate = !values.permanentSameAsPresent;
  return {
    present_address_line1: text(values.addressLine1),
    present_address_line2: text(values.addressLine2),
    present_city: text(values.city),
    present_state_code: text(values.stateCode),
    present_pincode: text(values.pincode),
    present_country_code: text(values.countryCode),
    permanent_same_as_present: values.permanentSameAsPresent,
    permanent_address_line1: separate ? text(values.permanentAddressLine1) : null,
    permanent_address_line2: separate ? text(values.permanentAddressLine2) : null,
    permanent_city: separate ? text(values.permanentCity) : null,
    permanent_state_code: separate ? text(values.permanentStateCode) : null,
    permanent_pincode: separate ? text(values.permanentPincode) : null,
    permanent_country_code: separate ? text(values.permanentCountryCode) : null,
  };
}

/** `_emergency_contact_to_employee_fields`, the other way round from the form. */
export function emergencyToEmployeeFields(values: EmergencyContactFormValues): Record<string, unknown> {
  return {
    emergency_contact_name: values.contactName.trim() || null,
    emergency_contact_relationship: values.relationship.trim() || null,
    emergency_contact_phone: values.phone.trim() || null,
  };
}

export function employeeToFormValues(employee: Employee): EmployeeFormValues {
  return {
    firstName: employee.first_name,
    middleName: employee.middle_name ?? "",
    lastName: employee.last_name ?? "",
    dateOfBirth: employee.date_of_birth ?? "",
    gender: employee.gender ?? "",
    bloodGroup: employee.blood_group ?? "",
    maritalStatus: employee.marital_status ?? "",
    nationality: employee.nationality ?? "",
    fatherOrHusbandName: employee.father_or_husband_name ?? "",
    personalEmail: employee.personal_email ?? "",
    personalMobile: employee.personal_mobile ?? "",
    address: {
      addressLine1: employee.present_address_line1 ?? "",
      addressLine2: employee.present_address_line2 ?? "",
      city: employee.present_city ?? "",
      stateCode: employee.present_state_code ?? "",
      pincode: employee.present_pincode ?? "",
      countryCode: employee.present_country_code ?? "",
      permanentSameAsPresent: employee.permanent_same_as_present ?? true,
      permanentAddressLine1: employee.permanent_address_line1 ?? "",
      permanentAddressLine2: employee.permanent_address_line2 ?? "",
      permanentCity: employee.permanent_city ?? "",
      permanentStateCode: employee.permanent_state_code ?? "",
      permanentPincode: employee.permanent_pincode ?? "",
      permanentCountryCode: employee.permanent_country_code ?? "",
    },
    emergency: {
      contactName: employee.emergency_contact_name ?? "",
      relationship: employee.emergency_contact_relationship ?? "",
      phone: employee.emergency_contact_phone ?? "",
    },
  };
}

/** Full payload for `POST /employees` — every field the form collects. */
export function buildCreatePayload(values: EmployeeFormValues): Record<string, unknown> {
  return {
    first_name: values.firstName.trim(),
    middle_name: values.middleName.trim() || null,
    last_name: values.lastName.trim() || null,
    date_of_birth: values.dateOfBirth || null,
    gender: values.gender.trim() || null,
    blood_group: values.bloodGroup.trim() || null,
    marital_status: values.maritalStatus.trim() || null,
    nationality: values.nationality.trim() || null,
    father_or_husband_name: values.fatherOrHusbandName.trim() || null,
    personal_email: values.personalEmail.trim() || null,
    personal_mobile: values.personalMobile.trim() || null,
    ...addressToEmployeeFields(values.address),
    ...emergencyToEmployeeFields(values.emergency),
  };
}

/** Diff-only payload for `PATCH /employees/{id}`. */
export function buildUpdatePatch(values: EmployeeFormValues, employee: Employee): Record<string, unknown> {
  const patch: Record<string, unknown> = {};

  if (values.firstName.trim() !== employee.first_name) patch.first_name = values.firstName.trim();

  const desired: Record<string, unknown> = { ...buildCreatePayload(values) };
  delete desired.first_name;

  for (const [key, next] of Object.entries(desired)) {
    const current = (employee as unknown as Record<string, unknown>)[key];
    if (typeof next === "boolean") {
      if (next !== (current ?? true)) patch[key] = next;
      continue;
    }
    if ((next ?? null) !== ((current as string | null | undefined) || null)) patch[key] = next;
  }

  return patch;
}

export function validateEmployeeForm(values: EmployeeFormValues): EmployeeFormErrors {
  const errors: EmployeeFormErrors = {};

  if (!values.firstName.trim()) {
    errors.firstName = "First name is required.";
  }

  if (values.personalEmail.trim() && !EMAIL_PATTERN.test(values.personalEmail.trim())) {
    errors.personalEmail = "Enter a valid email address.";
  }

  if (!isAddressBlank(values.address)) {
    const address = validateAddressInfo(values.address);
    if (Object.keys(address).length > 0) errors.address = address;
  }
  if (!isEmergencyBlank(values.emergency)) {
    const emergency = validateEmergencyContact(values.emergency);
    if (Object.keys(emergency).length > 0) errors.emergency = emergency;
  }

  return errors;
}

/** Map a 422 from `POST`/`PATCH /employees` onto the form's fields. */
export function employeeFormErrorsFromApi(
  fieldError: (field: string) => string | undefined,
): EmployeeFormErrors {
  const flat: Array<[FlatKey, string]> = [
    ["firstName", "first_name"],
    ["middleName", "middle_name"],
    ["lastName", "last_name"],
    ["dateOfBirth", "date_of_birth"],
    ["gender", "gender"],
    ["bloodGroup", "blood_group"],
    ["maritalStatus", "marital_status"],
    ["nationality", "nationality"],
    ["fatherOrHusbandName", "father_or_husband_name"],
    ["personalEmail", "personal_email"],
    ["personalMobile", "personal_mobile"],
  ];
  const address: Array<[keyof AddressInfoFormValues, string]> = [
    ["addressLine1", "present_address_line1"],
    ["addressLine2", "present_address_line2"],
    ["city", "present_city"],
    ["stateCode", "present_state_code"],
    ["pincode", "present_pincode"],
    ["countryCode", "present_country_code"],
    ["permanentAddressLine1", "permanent_address_line1"],
    ["permanentAddressLine2", "permanent_address_line2"],
    ["permanentCity", "permanent_city"],
    ["permanentStateCode", "permanent_state_code"],
    ["permanentPincode", "permanent_pincode"],
    ["permanentCountryCode", "permanent_country_code"],
  ];
  const emergency: Array<[keyof EmergencyContactFormValues, string]> = [
    ["contactName", "emergency_contact_name"],
    ["relationship", "emergency_contact_relationship"],
    ["phone", "emergency_contact_phone"],
  ];

  const errors: EmployeeFormErrors = {};
  for (const [key, field] of flat) {
    const message = fieldError(field);
    if (message) errors[key] = message;
  }
  for (const [key, field] of address) {
    const message = fieldError(field);
    if (message) errors.address = { ...errors.address, [key]: message };
  }
  for (const [key, field] of emergency) {
    const message = fieldError(field);
    if (message) errors.emergency = { ...errors.emergency, [key]: message };
  }
  return errors;
}
