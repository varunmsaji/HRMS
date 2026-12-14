import { describe, expect, it } from "vitest";

import {
  EMPTY_NEW_EMPLOYEE,
  buildNewEmployeePayload,
  errorSections,
  planFollowUps,
  validateNewEmployee,
  type NewEmployeeValues,
} from "@/lib/employee/new-employee";
import { buildUpdatePatch, employeeToFormValues } from "@/lib/employee/validate-employee";
import type { Employee } from "@/lib/employee/types";

function withValues(patch: Partial<NewEmployeeValues>): NewEmployeeValues {
  return {
    ...EMPTY_NEW_EMPLOYEE,
    personal: { ...EMPTY_NEW_EMPLOYEE.personal, firstName: "Asha" },
    ...patch,
  };
}

describe("validateNewEmployee", () => {
  it("needs only a first name", () => {
    expect(errorSections(validateNewEmployee(withValues({})))).toEqual([]);
    expect(errorSections(validateNewEmployee(EMPTY_NEW_EMPLOYEE))).toEqual(["personal"]);
  });

  it("skips blank optional sections but checks ones that were started", () => {
    const values = withValues({
      emergency: { contactName: "Ravi", relationship: "", phone: "" },
    });
    const errors = validateNewEmployee(values);
    expect(errors.emergency.phone).toBeTruthy();
    expect(errors.bank).toEqual({});
    expect(errors.statutory).toEqual({});
  });

  it("asks for company and joining date once bank details are entered", () => {
    const values = withValues({
      bank: { ...EMPTY_NEW_EMPLOYEE.bank, paymentMode: "CASH" },
    });
    const errors = validateNewEmployee(values);
    expect(errors.job.legalEntityId).toBeTruthy();
    expect(errors.job.joiningDate).toBeTruthy();
  });

  it("needs a type and a file for each document row", () => {
    const values = withValues({ documents: [{ key: "d1", documentType: "PAN", file: null }] });
    expect(validateNewEmployee(values).documents.items).toBeTruthy();
  });
});

describe("buildNewEmployeePayload", () => {
  it("maps the present address and emergency contact onto employee columns", () => {
    const payload = buildNewEmployeePayload(
      withValues({
        address: {
          ...EMPTY_NEW_EMPLOYEE.address,
          addressLine1: "12 MG Road",
          city: "Pune",
          stateCode: "MH",
          pincode: "411001",
          permanentAddressLine1: "ignored while same as present",
        },
        emergency: { contactName: "Ravi", relationship: "FATHER", phone: "9876543210" },
      }),
    );
    expect(payload).toMatchObject({
      first_name: "Asha",
      present_address_line1: "12 MG Road",
      present_city: "Pune",
      present_state_code: "MH",
      permanent_same_as_present: true,
      permanent_address_line1: null,
      emergency_contact_name: "Ravi",
      emergency_contact_relationship: "FATHER",
      emergency_contact_phone: "9876543210",
    });
    expect(payload).not.toHaveProperty("pan_number");
  });
});

describe("planFollowUps", () => {
  it("plans nothing for a first-name-only employee", () => {
    expect(planFollowUps("e1", withValues({}))).toEqual([]);
  });

  it("follows activation's order and puts UAN on identity, not statutory", () => {
    const values = withValues({
      personal: { ...EMPTY_NEW_EMPLOYEE.personal, firstName: "Asha", panNumber: "abcde1234f" },
      job: {
        ...EMPTY_NEW_EMPLOYEE.job,
        legalEntityId: "le1",
        joiningDate: "2027-01-04",
        designationId: "d1",
      },
      pay: { annualCtc: "600000", currency: "INR" },
      bank: { ...EMPTY_NEW_EMPLOYEE.bank, paymentMode: "CASH" },
      statutory: { ...EMPTY_NEW_EMPLOYEE.statutory, uanNumber: "123456789012", taxRegime: "NEW" },
      education: { items: [{ qualification: "BACHELORS", institutionName: "", yearOfPassing: "" }] },
    });
    const steps = planFollowUps("e1", values);
    expect(steps.map((s) => s.path)).toEqual([
      "/employees/e1/identity",
      "/employees/e1/employments",
      "/employees/e1/assignments",
      "/employees/e1/compensation",
      "/employees/e1/bank",
      "/employees/e1/statutory",
      "/employees/e1/education",
    ]);
    expect(steps[0].body).toEqual({ pan_number: "ABCDE1234F", uan_number: "123456789012" });
    expect(steps[0].ifMatchEmployeeVersion).toBe(true);
    expect(steps[2].body).toMatchObject({ change_type: "INITIAL", designation_id: "d1" });
    expect(steps[3].body).toMatchObject({
      annual_ctc_minor: 60000000,
      revision_type: "JOINING",
      effective_from: "2027-01-04",
    });
    expect(steps[5].body).not.toHaveProperty("uan_number");
    expect(steps[5].body).toMatchObject({ tax_regime: "NEW", effective_from: "2027-01-04" });
  });
});

describe("profile edit patch", () => {
  const employee = {
    first_name: "Asha",
    middle_name: null,
    last_name: null,
    date_of_birth: null,
    gender: null,
    blood_group: null,
    marital_status: null,
    nationality: null,
    personal_email: null,
    personal_mobile: null,
    present_city: "Pune",
    permanent_same_as_present: true,
  } as unknown as Employee;

  it("sends nothing when nothing changed", () => {
    expect(buildUpdatePatch(employeeToFormValues(employee), employee)).toEqual({});
  });

  it("sends only the changed address and emergency fields", () => {
    const values = employeeToFormValues(employee);
    values.address = { ...values.address, city: "Mumbai" };
    values.emergency = { contactName: "Ravi", relationship: "", phone: "9876543210" };
    expect(buildUpdatePatch(values, employee)).toEqual({
      present_city: "Mumbai",
      emergency_contact_name: "Ravi",
      emergency_contact_phone: "9876543210",
    });
  });
});
