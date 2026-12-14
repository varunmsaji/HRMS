/** The full "Add employee" page: every detail the onboarding flow collects, entered by HR in one
 * go. The section shapes, validators and payload builders are the onboarding wizard's own
 * (`lib/onboarding/public-wizard.ts`), and the records written after the employee is created
 * follow `OnboardingCaseService.activate_case` (apps/api, onboarding/service.py) step for step,
 * so an employee added here ends up with the same records as one who came through onboarding.
 *
 * Everything except the first name is optional. A section left blank is skipped: it is neither
 * validated nor sent. */

import type { EmployeeDocumentType, PayBasis } from "@/lib/employee/types";
import {
  buildCreatePayload,
  isAddressBlank,
  isEmergencyBlank,
} from "@/lib/employee/validate-employee";
import {
  EMPTY_ADDRESS_INFO,
  EMPTY_BANK_INFO,
  EMPTY_EDUCATION_INFO,
  EMPTY_EMERGENCY_CONTACT,
  EMPTY_NOMINEE_INFO,
  EMPTY_PERSONAL_INFO,
  EMPTY_PREVIOUS_EMPLOYMENT_INFO,
  EMPTY_STATUTORY_INFO,
  bankInfoToPayload,
  educationToPayload,
  nomineeToPayload,
  previousEmploymentToPayload,
  statutoryInfoToPayload,
  validateAddressInfo,
  validateBankInfo,
  validateEducation,
  validateEmergencyContact,
  validateNominee,
  validatePersonalInfo,
  validatePreviousEmployment,
  validateStatutoryInfo,
  type AddressInfoFormValues,
  type BankInfoFormValues,
  type EducationFormValues,
  type EmergencyContactFormValues,
  type NomineeFormValues,
  type PersonalInfoFormValues,
  type PreviousEmploymentFormValues,
  type StatutoryInfoFormValues,
} from "@/lib/onboarding/public-wizard";

export interface NewEmployeeContactValues {
  personalEmail: string;
  personalMobile: string;
}

/** Employment (company, dates, pay basis) and the first assignment (branch, department,
 * designation) — what an onboarding case carries as HR-set fields. */
export interface NewEmployeeJobValues {
  legalEntityId: string;
  joiningDate: string;
  probationEndDate: string;
  payBasis: PayBasis;
  branchId: string;
  departmentId: string;
  designationId: string;
}

export interface NewEmployeePayValues {
  annualCtc: string;
  currency: string;
}

export interface NewEmployeeDocumentRow {
  /** Stable React key; never sent. */
  key: string;
  documentType: EmployeeDocumentType | "";
  file: File | null;
}

export interface NewEmployeeValues {
  personal: PersonalInfoFormValues;
  contact: NewEmployeeContactValues;
  address: AddressInfoFormValues;
  emergency: EmergencyContactFormValues;
  job: NewEmployeeJobValues;
  pay: NewEmployeePayValues;
  bank: BankInfoFormValues;
  statutory: StatutoryInfoFormValues;
  previousEmployment: PreviousEmploymentFormValues;
  education: EducationFormValues;
  nominee: NomineeFormValues;
  documents: NewEmployeeDocumentRow[];
}

export const EMPTY_NEW_EMPLOYEE_JOB: NewEmployeeJobValues = {
  legalEntityId: "",
  joiningDate: "",
  probationEndDate: "",
  payBasis: "MONTHLY",
  branchId: "",
  departmentId: "",
  designationId: "",
};

export const EMPTY_NEW_EMPLOYEE_PAY: NewEmployeePayValues = { annualCtc: "", currency: "INR" };

export const EMPTY_NEW_EMPLOYEE: NewEmployeeValues = {
  personal: EMPTY_PERSONAL_INFO,
  contact: { personalEmail: "", personalMobile: "" },
  address: EMPTY_ADDRESS_INFO,
  emergency: EMPTY_EMERGENCY_CONTACT,
  job: EMPTY_NEW_EMPLOYEE_JOB,
  pay: EMPTY_NEW_EMPLOYEE_PAY,
  bank: EMPTY_BANK_INFO,
  statutory: EMPTY_STATUTORY_INFO,
  previousEmployment: EMPTY_PREVIOUS_EMPLOYMENT_INFO,
  education: EMPTY_EDUCATION_INFO,
  nominee: EMPTY_NOMINEE_INFO,
  documents: [],
};

// --- Which sections were filled in ---------------------------------------------------------

function allBlank(values: object): boolean {
  return Object.values(values).every((value) =>
    typeof value === "string" ? value.trim() === "" : !value,
  );
}

export { isAddressBlank, isEmergencyBlank };
export const isBankBlank = (v: BankInfoFormValues) => allBlank(v);
export const isStatutoryBlank = (v: StatutoryInfoFormValues) => allBlank(v);
export const isPayBlank = (v: NewEmployeePayValues) => v.annualCtc.trim() === "";
export const hasPlacement = (v: NewEmployeeJobValues) =>
  Boolean(v.branchId || v.departmentId || v.designationId);
const isEmploymentBlank = (v: NewEmployeeJobValues) =>
  !v.legalEntityId && !v.joiningDate && !v.probationEndDate;

/** Bank, statutory and pay records start on the joining date, and an assignment needs an
 * employment to belong to, so any of them makes the employment details required. */
export function needsEmployment(values: NewEmployeeValues): boolean {
  return (
    !isEmploymentBlank(values.job) ||
    hasPlacement(values.job) ||
    !isPayBlank(values.pay) ||
    !isBankBlank(values.bank) ||
    !isStatutoryBlank(values.statutory)
  );
}

// --- Validation ----------------------------------------------------------------------------

type Errors<T> = Partial<Record<keyof T, string>>;

export interface NewEmployeeErrors {
  personal: Errors<PersonalInfoFormValues>;
  contact: Errors<NewEmployeeContactValues>;
  address: Errors<AddressInfoFormValues>;
  emergency: Errors<EmergencyContactFormValues>;
  job: Errors<NewEmployeeJobValues>;
  pay: Errors<NewEmployeePayValues>;
  bank: Errors<BankInfoFormValues>;
  statutory: Errors<StatutoryInfoFormValues>;
  previousEmployment: Partial<Record<"items", string>>;
  education: Partial<Record<"items", string>>;
  nominee: Partial<Record<"items", string>>;
  documents: Partial<Record<"items", string>>;
}

export type NewEmployeeSection = keyof NewEmployeeErrors;

export const NO_ERRORS: NewEmployeeErrors = {
  personal: {},
  contact: {},
  address: {},
  emergency: {},
  job: {},
  pay: {},
  bank: {},
  statutory: {},
  previousEmployment: {},
  education: {},
  nominee: {},
  documents: {},
};

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const CURRENCY_PATTERN = /^[A-Za-z]{3}$/;

export function validateNewEmployee(values: NewEmployeeValues): NewEmployeeErrors {
  const errors: NewEmployeeErrors = {
    ...NO_ERRORS,
    personal: validatePersonalInfo(values.personal),
    previousEmployment: validatePreviousEmployment(values.previousEmployment),
    education: validateEducation(values.education),
    nominee: validateNominee(values.nominee),
  };

  const email = values.contact.personalEmail.trim();
  if (email && !EMAIL_PATTERN.test(email)) {
    errors.contact = { personalEmail: "Enter a valid email address." };
  }

  if (!isAddressBlank(values.address)) errors.address = validateAddressInfo(values.address);
  if (!isEmergencyBlank(values.emergency)) {
    errors.emergency = validateEmergencyContact(values.emergency);
  }
  if (!isBankBlank(values.bank)) errors.bank = validateBankInfo(values.bank);
  if (!isStatutoryBlank(values.statutory)) {
    errors.statutory = validateStatutoryInfo(values.statutory);
  }

  if (needsEmployment(values)) {
    const job: Errors<NewEmployeeJobValues> = {};
    if (!values.job.legalEntityId) job.legalEntityId = "Select a company.";
    if (!values.job.joiningDate) job.joiningDate = "Joining date is required.";
    if (
      values.job.joiningDate &&
      values.job.probationEndDate &&
      values.job.probationEndDate < values.job.joiningDate
    ) {
      job.probationEndDate = "Probation cannot end before the joining date.";
    }
    errors.job = job;
  }

  if (!isPayBlank(values.pay)) {
    const pay: Errors<NewEmployeePayValues> = {};
    const amount = Number(values.pay.annualCtc.trim());
    if (Number.isNaN(amount) || amount <= 0) pay.annualCtc = "Enter an annual CTC above zero.";
    if (!CURRENCY_PATTERN.test(values.pay.currency.trim())) {
      pay.currency = "Enter a 3-letter currency code (e.g. INR).";
    }
    errors.pay = pay;
  }

  if (values.documents.some((row) => !row.documentType || !row.file)) {
    errors.documents = { items: "Each document needs a type and a file." };
  }

  return errors;
}

export function errorSections(errors: NewEmployeeErrors): NewEmployeeSection[] {
  return (Object.keys(errors) as NewEmployeeSection[]).filter(
    (section) => Object.values(errors[section]).some(Boolean),
  );
}

// --- Payloads ------------------------------------------------------------------------------

/** `POST /employees` — the employee row itself, with address and emergency contact folded in
 * the way activation does. PAN/Aadhaar are not `EmployeeCreate` fields; they go through the
 * identity PATCH. */
export function buildNewEmployeePayload(values: NewEmployeeValues): Record<string, unknown> {
  const p = values.personal;
  return buildCreatePayload({
    firstName: p.firstName,
    middleName: p.middleName,
    lastName: p.lastName,
    dateOfBirth: p.dateOfBirth,
    gender: p.gender,
    bloodGroup: p.bloodGroup,
    maritalStatus: p.maritalStatus,
    nationality: p.nationality,
    fatherOrHusbandName: p.fatherOrHusbandName,
    personalEmail: values.contact.personalEmail,
    personalMobile: values.contact.personalMobile,
    address: values.address,
    emergency: values.emergency,
  });
}

/** `PATCH /employees/{id}/identity` body, or null when there is nothing to send. UAN comes from
 * the statutory section, as it does at activation. */
export function buildIdentityPatch(values: NewEmployeeValues): Record<string, string> | null {
  const patch: Record<string, string> = {};
  const pan = values.personal.panNumber.trim().toUpperCase();
  const aadhaar = values.personal.aadhaarNumber.trim().replace(/\s+/g, "");
  const uan = values.statutory.uanNumber.trim();
  if (pan) patch.pan_number = pan;
  if (aadhaar) patch.aadhaar_number = aadhaar;
  if (uan) patch.uan_number = uan;
  return Object.keys(patch).length > 0 ? patch : null;
}

/** One request to make after `POST /employees` succeeds. `permission` is what the endpoint
 * checks; the page hides a section the user cannot save, so a step should only be planned when
 * its permission is held. */
export interface FollowUpRequest {
  label: string;
  permission: string;
  method: "post" | "patch";
  path: string;
  body: Record<string, unknown> | FormData;
  /** Send the employee's version as If-Match (identity only). */
  ifMatchEmployeeVersion?: boolean;
}

export const SENSITIVE = "EMPLOYEE.UPDATE_SENSITIVE";
export const TRANSFER = "EMPLOYEE.TRANSFER";
export const COMPENSATION = "EMPLOYEE.UPDATE_COMPENSATION";
export const CREATE = "EMPLOYEE.CREATE";

/** Everything to save after the employee exists, in `activate_case`'s order: identity,
 * employment, first assignment, compensation, bank, statutory, experience, education,
 * dependents, documents. */
export function planFollowUps(employeeId: string, values: NewEmployeeValues): FollowUpRequest[] {
  const base = `/employees/${employeeId}`;
  const startsOn = values.job.joiningDate;
  const steps: FollowUpRequest[] = [];

  const identity = buildIdentityPatch(values);
  if (identity) {
    steps.push({
      label: "Identity (PAN, Aadhaar, UAN)",
      permission: SENSITIVE,
      method: "patch",
      path: `${base}/identity`,
      body: identity,
      ifMatchEmployeeVersion: true,
    });
  }

  if (values.job.legalEntityId && startsOn) {
    steps.push({
      label: "Employment",
      permission: CREATE,
      method: "post",
      path: `${base}/employments`,
      body: {
        legal_entity_id: values.job.legalEntityId,
        joining_date: startsOn,
        probation_end_date: values.job.probationEndDate || null,
        pay_basis: values.job.payBasis,
      },
    });
  }

  if (hasPlacement(values.job) && startsOn) {
    steps.push({
      label: "Branch, department and designation",
      permission: TRANSFER,
      method: "post",
      path: `${base}/assignments`,
      body: {
        effective_from: startsOn,
        change_type: "INITIAL",
        branch_id: values.job.branchId || null,
        department_id: values.job.departmentId || null,
        designation_id: values.job.designationId || null,
      },
    });
  }

  if (!isPayBlank(values.pay) && startsOn) {
    steps.push({
      label: "Compensation",
      permission: COMPENSATION,
      method: "post",
      path: `${base}/compensation`,
      body: {
        effective_from: startsOn,
        annual_ctc_minor: Math.round(Number(values.pay.annualCtc.trim()) * 100),
        currency: values.pay.currency.trim().toUpperCase(),
        revision_type: "JOINING",
        revision_reason: "Joining CTC",
      },
    });
  }

  if (!isBankBlank(values.bank) && startsOn) {
    steps.push({
      label: "Bank details",
      permission: SENSITIVE,
      method: "post",
      path: `${base}/bank`,
      body: {
        effective_from: startsOn,
        ...bankInfoToPayload({ ...values.bank, ifsc: values.bank.ifsc.trim().toUpperCase() }),
      },
    });
  }

  if (!isStatutoryBlank(values.statutory) && startsOn) {
    // UAN lives on the employee (sent with identity above), never on the statutory record.
    const statutory = statutoryInfoToPayload(values.statutory);
    delete statutory.uan_number;
    steps.push({
      label: "Statutory details",
      permission: SENSITIVE,
      method: "post",
      path: `${base}/statutory`,
      body: {
        effective_from: startsOn,
        revision_reason: "Initial statutory profile",
        ...statutory,
      },
    });
  }

  const listSteps: Array<[string, string, unknown[]]> = [
    ["Previous employment", "experience", previousEmploymentToPayload(values.previousEmployment).items as unknown[]],
    ["Education", "education", educationToPayload(values.education).items as unknown[]],
    ["Nominees and family", "dependents", nomineeToPayload(values.nominee).items as unknown[]],
  ];
  for (const [label, path, items] of listSteps) {
    items.forEach((item, index) => {
      steps.push({
        label: items.length > 1 ? `${label} (entry ${index + 1})` : label,
        permission: SENSITIVE,
        method: "post",
        path: `${base}/${path}`,
        body: item as Record<string, unknown>,
      });
    });
  }

  for (const row of values.documents) {
    if (!row.documentType || !row.file) continue;
    const form = new FormData();
    form.set("document_type", row.documentType);
    form.set("file", row.file);
    steps.push({
      label: `Document: ${row.file.name}`,
      permission: SENSITIVE,
      method: "post",
      path: `${base}/documents`,
      body: form,
    });
  }

  return steps;
}
