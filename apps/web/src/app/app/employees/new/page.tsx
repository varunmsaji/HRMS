"use client";

import { Paperclip, Trash2, UserPlus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { ReferenceListNotice } from "@/components/common/reference-list-notice";
import { EmptyState } from "@/components/common/empty-state";
import { ErrorState } from "@/components/common/error-state";
import { FormField } from "@/components/common/form-field";
import { PageHeader } from "@/components/common/page-header";
import { useToast } from "@/components/common/toast";
import { AddressInfoStep } from "@/components/onboarding/wizard/address-info-step";
import { BankInfoStep } from "@/components/onboarding/wizard/bank-info-step";
import { EducationInfoStep } from "@/components/onboarding/wizard/education-info-step";
import { EmergencyContactStep } from "@/components/onboarding/wizard/emergency-contact-step";
import { NomineeInfoStep } from "@/components/onboarding/wizard/nominee-info-step";
import { PersonalInfoStep } from "@/components/onboarding/wizard/personal-info-step";
import { PreviousEmploymentStep } from "@/components/onboarding/wizard/previous-employment-step";
import { StatutoryInfoStep } from "@/components/onboarding/wizard/statutory-info-step";
import { ChosenIdDialog } from "@/components/employee/chosen-id-dialog";
import { Button } from "@/components/ui/button";
import { DateInput } from "@/components/ui/date-input";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { apiClient } from "@/lib/api/client";
import { referenceLists } from "@/lib/api/reference-lists";
import { ApiError, describeApiError, getFieldError } from "@/lib/api/errors";
import { usePermissions } from "@/lib/auth/use-permissions";
import type { Branch } from "@/lib/branch/types";
import type { Department } from "@/lib/department/types";
import type { Designation } from "@/lib/designation/types";
import {
  COMPENSATION,
  CREATE,
  EMPTY_NEW_EMPLOYEE,
  NO_ERRORS,
  SENSITIVE,
  TRANSFER,
  buildNewEmployeePayload,
  errorSections,
  planFollowUps,
  validateNewEmployee,
  type NewEmployeeErrors,
  type NewEmployeeSection,
  type NewEmployeeValues,
} from "@/lib/employee/new-employee";
import {
  EMPLOYEE_ID_MAX_LENGTH,
  INVALID_EMPLOYEE_ID_MESSAGE,
  employeeIdTakenMessage,
  isValidEmployeeId,
  type EmployeeIdCheck,
  type EmployeeIdSequence,
} from "@/lib/employee/id-sequence";
import {
  EMPLOYEE_DOCUMENT_TYPES,
  EMPLOYEE_DOCUMENT_TYPE_LABELS,
  PAY_BASIS_LABELS,
  PAY_BASIS_VALUES,
  type Employee,
  type EmployeeDocumentType,
} from "@/lib/employee/types";
import type { LegalEntity } from "@/lib/legal-entity/types";

/** Which form section each `POST /employees` field belongs to, for a 422 from the server. */
const CREATE_FIELD_SECTIONS: Array<[string, NewEmployeeSection, string]> = [
  ["first_name", "personal", "firstName"],
  ["middle_name", "personal", "middleName"],
  ["last_name", "personal", "lastName"],
  ["date_of_birth", "personal", "dateOfBirth"],
  ["gender", "personal", "gender"],
  ["blood_group", "personal", "bloodGroup"],
  ["marital_status", "personal", "maritalStatus"],
  ["nationality", "personal", "nationality"],
  ["father_or_husband_name", "personal", "fatherOrHusbandName"],
  ["personal_email", "contact", "personalEmail"],
  ["personal_mobile", "contact", "personalMobile"],
  ["present_address_line1", "address", "addressLine1"],
  ["present_address_line2", "address", "addressLine2"],
  ["present_city", "address", "city"],
  ["present_state_code", "address", "stateCode"],
  ["present_pincode", "address", "pincode"],
  ["present_country_code", "address", "countryCode"],
  ["permanent_address_line1", "address", "permanentAddressLine1"],
  ["permanent_address_line2", "address", "permanentAddressLine2"],
  ["permanent_city", "address", "permanentCity"],
  ["permanent_state_code", "address", "permanentStateCode"],
  ["permanent_pincode", "address", "permanentPincode"],
  ["permanent_country_code", "address", "permanentCountryCode"],
  ["emergency_contact_name", "emergency", "contactName"],
  ["emergency_contact_relationship", "emergency", "relationship"],
  ["emergency_contact_phone", "emergency", "phone"],
];

const EMPLOYEE_ID_ANCHOR = "section-employee-id";

const SECTION_ANCHORS: Record<NewEmployeeSection, string> = {
  personal: "section-personal",
  contact: "section-contact",
  address: "section-address",
  emergency: "section-emergency",
  job: "section-job",
  pay: "section-pay",
  bank: "section-bank",
  statutory: "section-statutory",
  previousEmployment: "section-experience",
  education: "section-education",
  nominee: "section-nominees",
  documents: "section-documents",
};

function FormSection({
  id,
  title,
  description,
  hasError,
  children,
}: {
  id: string;
  title: string;
  description?: string;
  hasError?: boolean;
  children: ReactNode;
}) {
  return (
    <section
      id={id}
      aria-labelledby={`${id}-title`}
      className={`scroll-mt-6 rounded-2xl border bg-surface px-5 py-5 shadow-elevation-1 ${
        hasError ? "border-danger-border" : "border-border"
      }`}
    >
      <h2 id={`${id}-title`} className="text-base font-semibold text-foreground">
        {title}
      </h2>
      {description ? <p className="mt-0.5 text-sm text-foreground-muted">{description}</p> : null}
      <div className="mt-4">{children}</div>
    </section>
  );
}

let documentRowCounter = 0;

export default function NewEmployeePage() {
  const router = useRouter();
  const { toast } = useToast();
  const { can, branchRestricted } = usePermissions();
  // The API refuses this form to anyone limited to their branches; onboarding records the branch.
  const canCreate = can(CREATE) && !branchRestricted;
  const canSensitive = can(SENSITIVE);
  const canPlace = can(TRANSFER);
  const canPay = can(COMPENSATION);

  const [values, setValues] = useState<NewEmployeeValues>(EMPTY_NEW_EMPLOYEE);
  const [errors, setErrors] = useState<NewEmployeeErrors>(NO_ERRORS);
  const [saving, setSaving] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);

  /** The next ID in the sequence; null until it loads, or if it can't be loaded. */
  const [suggestedId, setSuggestedId] = useState<string | null>(null);
  const [suggestionFailed, setSuggestionFailed] = useState(false);
  /** What was typed in its place; null while the suggestion is untouched. */
  const [typedId, setTypedId] = useState<string | null>(null);
  const [idError, setIdError] = useState<string>();
  const [idToConfirm, setIdToConfirm] = useState<EmployeeIdCheck | null>(null);

  const [failedLists, setFailedLists] = useState<string[]>([]);
  const [legalEntities, setLegalEntities] = useState<LegalEntity[]>([]);
  const [branches, setBranches] = useState<Branch[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [designations, setDesignations] = useState<Designation[]>([]);

  useEffect(() => {
    if (!canCreate) return;
    let cancelled = false;
    const lists = referenceLists();
    void Promise.all([
      lists.load<LegalEntity>("/legal-entities", "companies"),
      lists.load<Branch>("/branches", "branches"),
      lists.load<Department>("/departments", "departments"),
      lists.load<Designation>("/designations", "designations"),
    ]).then(([entities, branchList, departmentList, designationList]) => {
      if (cancelled) return;
      setFailedLists(lists.failed);
      const activeEntities = entities.filter((entity) => entity.is_active);
      setLegalEntities(activeEntities);
      setBranches(branchList.filter((item) => item.is_active));
      setDepartments(departmentList.filter((item) => item.is_active));
      setDesignations(designationList.filter((item) => item.is_active));
      // With a single company there is nothing to choose.
      if (activeEntities.length === 1) {
        setValues((current) =>
          current.job.legalEntityId
            ? current
            : { ...current, job: { ...current.job, legalEntityId: activeEntities[0].id } },
        );
      }
    });
    return () => {
      cancelled = true;
    };
  }, [canCreate]);

  useEffect(() => {
    if (!canCreate) return;
    let cancelled = false;
    apiClient
      .get<EmployeeIdSequence>("/employees/id-sequence")
      .then((sequence) => {
        if (!cancelled) setSuggestedId(sequence.next_codes[0]);
      })
      .catch(() => {
        // The form still works: left empty, the ID is assigned when the employee is saved.
        if (!cancelled) setSuggestionFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, [canCreate]);

  function set<K extends keyof NewEmployeeValues>(key: K, value: NewEmployeeValues[K]) {
    setValues((current) => ({ ...current, [key]: value }));
  }

  function setJob(key: keyof NewEmployeeValues["job"], value: string) {
    setValues((current) => ({ ...current, job: { ...current.job, [key]: value } }));
  }

  function setPay(key: keyof NewEmployeeValues["pay"], value: string) {
    setValues((current) => ({ ...current, pay: { ...current.pay, [key]: value } }));
  }

  function addDocument() {
    documentRowCounter += 1;
    set("documents", [
      ...values.documents,
      { key: `doc-${documentRowCounter}`, documentType: "", file: null },
    ]);
  }

  function updateDocument(key: string, patch: Partial<NewEmployeeValues["documents"][number]>) {
    set(
      "documents",
      values.documents.map((row) => (row.key === key ? { ...row, ...patch } : row)),
    );
  }

  function removeDocument(key: string) {
    set(
      "documents",
      values.documents.filter((row) => row.key !== key),
    );
  }

  function showFirstError(sections: NewEmployeeSection[]) {
    const first = sections[0];
    if (!first) return;
    document.getElementById(SECTION_ANCHORS[first])?.scrollIntoView({ behavior: "smooth" });
  }

  function showIdError(message: string) {
    setIdError(message);
    toast({ title: "Check the employee ID", description: message, variant: "danger" });
    document.getElementById(EMPLOYEE_ID_ANCHOR)?.scrollIntoView({ behavior: "smooth" });
  }

  async function handleSubmit() {
    const clientErrors = validateNewEmployee(values);
    const bad = errorSections(clientErrors);
    setErrors(clientErrors);
    if (bad.length > 0) {
      toast({ title: "Fix the highlighted fields", variant: "danger" });
      showFirstError(bad);
      return;
    }

    // An untouched suggestion is not sent: if someone else is added first, this employee simply
    // gets the next ID instead of an error.
    const chosenId = typedId?.trim() ?? "";
    if (!chosenId || chosenId === suggestedId) {
      await createEmployee({});
      return;
    }
    if (!isValidEmployeeId(chosenId)) {
      showIdError(INVALID_EMPLOYEE_ID_MESSAGE);
      return;
    }
    setSaving(true);
    try {
      const check = await apiClient.get<EmployeeIdCheck>(
        `/employees/id-sequence/check?employee_code=${encodeURIComponent(chosenId)}`,
      );
      if (check.in_use) showIdError(employeeIdTakenMessage(chosenId));
      else setIdToConfirm(check);
    } catch (err) {
      showIdError(describeApiError(err));
    } finally {
      setSaving(false);
    }
  }

  async function createEmployee(chosen: { employee_code?: string; continue_from_employee_code?: boolean }) {
    setSaving(true);
    setProgress("Creating the employee…");

    let created: Employee;
    try {
      created = await apiClient.post<Employee>("/employees", {
        ...buildNewEmployeePayload(values),
        ...chosen,
      });
    } catch (err) {
      setSaving(false);
      setProgress(null);
      if (err instanceof ApiError && err.code === "DUPLICATE_EMPLOYEE_CODE") {
        showIdError(employeeIdTakenMessage(chosen.employee_code ?? "This ID"));
        return;
      }
      if (err instanceof ApiError && err.status === 422) {
        const idMessage = getFieldError(err.details, "employee_code");
        if (idMessage) {
          showIdError(idMessage);
          return;
        }
        const serverErrors: NewEmployeeErrors = structuredClone(NO_ERRORS);
        for (const [field, section, key] of CREATE_FIELD_SECTIONS) {
          const message = getFieldError(err.details, field);
          if (message) (serverErrors[section] as Record<string, string>)[key] = message;
        }
        setErrors(serverErrors);
        const sections = errorSections(serverErrors);
        toast({
          title: "Could not add employee",
          description: sections.length > 0 ? "Fix the highlighted fields." : describeApiError(err),
          variant: "danger",
        });
        showFirstError(sections);
        return;
      }
      if (err instanceof ApiError && err.status === 409 && err.code === "EMPLOYEE_SEAT_LIMIT_EXCEEDED") {
        toast({
          title: "Could not add employee",
          description: "Your plan's employee seat limit has been reached.",
          variant: "danger",
        });
        return;
      }
      if (err instanceof ApiError && err.status === 403) {
        toast({ title: "You don't have permission to add employees", variant: "danger" });
        return;
      }
      toast({ title: "Could not add employee", description: describeApiError(err), variant: "danger" });
      return;
    }

    // The employee exists from here on. Whatever happens next, go to their page rather than stay
    // on this form, where a second submit would create a duplicate.
    const failed: string[] = [];
    for (const step of planFollowUps(created.id, values)) {
      if (!can(step.permission)) {
        failed.push(`${step.label} (no permission)`);
        continue;
      }
      setProgress(`Saving ${step.label.toLowerCase()}…`);
      try {
        const options = step.ifMatchEmployeeVersion ? { ifMatch: String(created.version) } : undefined;
        if (step.method === "patch") {
          await apiClient.patch(step.path, step.body, options);
        } else {
          await apiClient.post(step.path, step.body, options);
        }
      } catch (err) {
        failed.push(`${step.label} (${describeApiError(err)})`);
      }
    }

    if (failed.length === 0) {
      toast({
        title: "Employee added",
        description: `Their employee ID is ${created.employee_code}.`,
        variant: "success",
      });
    } else {
      toast({
        title: `Employee ${created.employee_code} added, but some details were not saved`,
        description: `Add these from the employee's page: ${failed.join("; ")}.`,
        variant: "warning",
      });
    }
    router.push(`/app/employees/${created.id}`);
  }

  if (!canCreate) {
    return (
      <div className="space-y-6">
        <PageHeader title="Add employee" backHref="/app/employees" backLabel="Employees" />
        {branchRestricted ? (
          <EmptyState
            icon={UserPlus}
            title="Add people through onboarding"
            description="You look after specific branches, so new people are added with an onboarding case for one of them."
            action={
              <Button asChild>
                <Link href="/app/onboarding">Go to onboarding</Link>
              </Button>
            }
          />
        ) : (
          <ErrorState message="You do not have permission to add employees." />
        )}
      </div>
    );
  }

  const sectionsWithErrors = new Set(errorSections(errors));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Add employee"
        description="Everything the onboarding flow collects, entered directly. Only the first name is required; anything you leave blank can be added later from the employee's page."
        backHref="/app/employees"
        backLabel="Employees"
      />

      <ReferenceListNotice failed={failedLists} />

      <fieldset disabled={saving} className="space-y-6">
        <FormSection id={EMPLOYEE_ID_ANCHOR} title="Employee ID" hasError={Boolean(idError)}>
          <FormField
            id="employeeId"
            label="Employee ID"
            error={idError}
            description={
              suggestedId
                ? `${suggestedId} is the next ID in your sequence. Change it only to use a different one.`
                : suggestionFailed
                  ? "The next ID could not be loaded. Leave this empty and it will be assigned when you save."
                  : "Leave this empty to use the next ID in your sequence."
            }
            className="sm:max-w-xs"
          >
            <Input
              value={typedId ?? suggestedId ?? ""}
              maxLength={EMPLOYEE_ID_MAX_LENGTH}
              autoComplete="off"
              onChange={(e) => {
                setTypedId(e.target.value);
                setIdError(undefined);
              }}
            />
          </FormField>
          {can("ORG.COMPANY.MANAGE") ? (
            <Link
              href="/app/employee-ids"
              className="mt-2 inline-block text-xs font-medium text-primary hover:underline"
            >
              Change how employee IDs are numbered
            </Link>
          ) : null}
        </FormSection>

        <FormSection
          id={SECTION_ANCHORS.personal}
          title="Personal details"
          hasError={sectionsWithErrors.has("personal")}
        >
          <PersonalInfoStep
            values={values.personal}
            errors={errors.personal}
            onChange={(next) => set("personal", next)}
            showIdentityNumbers={canSensitive}
          />
        </FormSection>

        <FormSection
          id={SECTION_ANCHORS.contact}
          title="Personal contact"
          description="Used for personal correspondence. Work email and mobile are assigned separately."
          hasError={sectionsWithErrors.has("contact")}
        >
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <FormField id="personalEmail" label="Personal email" error={errors.contact.personalEmail}>
              <Input
                type="email"
                value={values.contact.personalEmail}
                onChange={(e) => set("contact", { ...values.contact, personalEmail: e.target.value })}
              />
            </FormField>
            <FormField id="personalMobile" label="Personal mobile" error={errors.contact.personalMobile}>
              <Input
                value={values.contact.personalMobile}
                onChange={(e) => set("contact", { ...values.contact, personalMobile: e.target.value })}
              />
            </FormField>
          </div>
        </FormSection>

        <FormSection id={SECTION_ANCHORS.address} title="Address" hasError={sectionsWithErrors.has("address")}>
          <AddressInfoStep
            values={values.address}
            errors={errors.address}
            onChange={(next) => set("address", next)}
          />
        </FormSection>

        <FormSection
          id={SECTION_ANCHORS.emergency}
          title="Emergency contact"
          description="Optional. If you add one, a name and a phone number are needed."
          hasError={sectionsWithErrors.has("emergency")}
        >
          <EmergencyContactStep
            values={values.emergency}
            errors={errors.emergency}
            onChange={(next) => set("emergency", next)}
          />
        </FormSection>

        <FormSection
          id={SECTION_ANCHORS.job}
          title="Job"
          description="Company and joining date create the employment record. They are needed if you fill in placement, pay, bank or statutory details, which all start on the joining date."
          hasError={sectionsWithErrors.has("job")}
        >
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <FormField id="legalEntityId" label="Company" error={errors.job.legalEntityId}>
              <NativeSelect value={values.job.legalEntityId} onChange={(e) => setJob("legalEntityId", e.target.value)}>
                <option value="">Select a company</option>
                {legalEntities.map((entity) => (
                  <option key={entity.id} value={entity.id}>
                    {entity.name}
                  </option>
                ))}
              </NativeSelect>
            </FormField>
            <FormField id="joiningDate" label="Joining date" error={errors.job.joiningDate}>
              <DateInput value={values.job.joiningDate} onChange={(e) => setJob("joiningDate", e.target.value)} />
            </FormField>
            <FormField
              id="probationEndDate"
              label="Probation ends"
              error={errors.job.probationEndDate}
              description="The last day of probation, if there is one."
            >
              <DateInput
                value={values.job.probationEndDate}
                onChange={(e) => setJob("probationEndDate", e.target.value)}
              />
            </FormField>
            <FormField id="payBasis" label="Pay basis" error={errors.job.payBasis}>
              <NativeSelect value={values.job.payBasis} onChange={(e) => setJob("payBasis", e.target.value)}>
                {PAY_BASIS_VALUES.map((value) => (
                  <option key={value} value={value}>
                    {PAY_BASIS_LABELS[value]}
                  </option>
                ))}
              </NativeSelect>
            </FormField>
            {canPlace ? (
              <>
                <FormField id="branchId" label="Branch" error={errors.job.branchId}>
                  <NativeSelect value={values.job.branchId} onChange={(e) => setJob("branchId", e.target.value)}>
                    <option value="">Not set</option>
                    {branches.map((branch) => (
                      <option key={branch.id} value={branch.id}>
                        {branch.name}
                      </option>
                    ))}
                  </NativeSelect>
                </FormField>
                <FormField id="departmentId" label="Department" error={errors.job.departmentId}>
                  <NativeSelect
                    value={values.job.departmentId}
                    onChange={(e) => setJob("departmentId", e.target.value)}
                  >
                    <option value="">Not set</option>
                    {departments.map((department) => (
                      <option key={department.id} value={department.id}>
                        {department.name}
                      </option>
                    ))}
                  </NativeSelect>
                </FormField>
                <FormField id="designationId" label="Designation" error={errors.job.designationId}>
                  <NativeSelect
                    value={values.job.designationId}
                    onChange={(e) => setJob("designationId", e.target.value)}
                  >
                    <option value="">Not set</option>
                    {designations.map((designation) => (
                      <option key={designation.id} value={designation.id}>
                        {designation.title}
                      </option>
                    ))}
                  </NativeSelect>
                </FormField>
              </>
            ) : null}
          </div>
          {legalEntities.length === 0 ? (
            <p className="mt-3 text-xs text-foreground-muted">
              No companies are set up yet.{" "}
              <Link href="/app/legal-entities" className="font-medium text-primary hover:underline">
                Add one
              </Link>{" "}
              to record employment.
            </p>
          ) : null}
        </FormSection>

        {canPay ? (
          <FormSection
            id={SECTION_ANCHORS.pay}
            title="Compensation"
            description="The joining CTC, effective from the joining date."
            hasError={sectionsWithErrors.has("pay")}
          >
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <FormField id="annualCtc" label="Annual CTC" error={errors.pay.annualCtc}>
                <Input
                  type="number"
                  min="0"
                  step="0.01"
                  value={values.pay.annualCtc}
                  onChange={(e) => setPay("annualCtc", e.target.value)}
                />
              </FormField>
              <FormField id="currency" label="Currency" error={errors.pay.currency}>
                <Input
                  value={values.pay.currency}
                  maxLength={3}
                  onChange={(e) => setPay("currency", e.target.value.toUpperCase())}
                />
              </FormField>
            </div>
          </FormSection>
        ) : null}

        {canSensitive ? (
          <>
            <FormSection
              id={SECTION_ANCHORS.bank}
              title="Bank details"
              hasError={sectionsWithErrors.has("bank")}
            >
              <BankInfoStep values={values.bank} errors={errors.bank} onChange={(next) => set("bank", next)} />
            </FormSection>

            <FormSection
              id={SECTION_ANCHORS.statutory}
              title="Statutory details"
              description="PF, ESI, professional tax and tax regime. If you fill this in, a tax regime is needed."
              hasError={sectionsWithErrors.has("statutory")}
            >
              <StatutoryInfoStep
                values={values.statutory}
                errors={errors.statutory}
                onChange={(next) => set("statutory", next)}
              />
            </FormSection>

            <FormSection
              id={SECTION_ANCHORS.previousEmployment}
              title="Previous employment"
              hasError={sectionsWithErrors.has("previousEmployment")}
            >
              <PreviousEmploymentStep
                values={values.previousEmployment}
                errors={errors.previousEmployment}
                onChange={(next) => set("previousEmployment", next)}
                audience="hr"
              />
            </FormSection>

            <FormSection
              id={SECTION_ANCHORS.education}
              title="Education"
              hasError={sectionsWithErrors.has("education")}
            >
              <EducationInfoStep
                values={values.education}
                errors={errors.education}
                onChange={(next) => set("education", next)}
                audience="hr"
              />
            </FormSection>

            <FormSection
              id={SECTION_ANCHORS.nominee}
              title="Nominees and family"
              hasError={sectionsWithErrors.has("nominee")}
            >
              <NomineeInfoStep
                values={values.nominee}
                errors={errors.nominee}
                onChange={(next) => set("nominee", next)}
                audience="hr"
              />
            </FormSection>

            <FormSection
              id={SECTION_ANCHORS.documents}
              title="Documents"
              description="Uploaded once the employee is created, and listed for verification on their page."
              hasError={sectionsWithErrors.has("documents")}
            >
              <div className="space-y-3">
                {errors.documents.items ? <p className="text-sm text-danger">{errors.documents.items}</p> : null}
                {values.documents.length === 0 ? (
                  <p className="text-sm text-foreground-muted">No documents added.</p>
                ) : null}
                {values.documents.map((row, index) => (
                  <div
                    key={row.key}
                    className="grid grid-cols-1 items-end gap-3 rounded-xl border border-border-subtle p-3 sm:grid-cols-[14rem_minmax(0,1fr)_auto]"
                  >
                    <FormField id={`${row.key}-type`} label={`Document ${index + 1} type`}>
                      <NativeSelect
                        value={row.documentType}
                        onChange={(e) =>
                          updateDocument(row.key, { documentType: e.target.value as EmployeeDocumentType | "" })
                        }
                      >
                        <option value="">Select a type</option>
                        {EMPLOYEE_DOCUMENT_TYPES.map((type) => (
                          <option key={type} value={type}>
                            {EMPLOYEE_DOCUMENT_TYPE_LABELS[type]}
                          </option>
                        ))}
                      </NativeSelect>
                    </FormField>
                    <FormField id={`${row.key}-file`} label="File">
                      <Input
                        type="file"
                        onChange={(e) => updateDocument(row.key, { file: e.target.files?.[0] ?? null })}
                      />
                    </FormField>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => removeDocument(row.key)}
                      aria-label={`Remove document ${index + 1}`}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </div>
                ))}
                <Button type="button" variant="outline" size="sm" onClick={addDocument}>
                  <Paperclip className="mr-1.5 h-4 w-4" aria-hidden="true" />
                  Add document
                </Button>
              </div>
            </FormSection>
          </>
        ) : null}
      </fieldset>

      <ChosenIdDialog
        check={idToConfirm}
        onCancel={() => setIdToConfirm(null)}
        onConfirm={(continueFromIt) => {
          const code = idToConfirm?.employee_code;
          setIdToConfirm(null);
          void createEmployee({ employee_code: code, continue_from_employee_code: continueFromIt });
        }}
      />

      <div className="sticky bottom-0 z-10 -mx-1 flex flex-wrap items-center justify-end gap-3 border-t border-border bg-background/95 px-1 py-3 backdrop-blur">
        {progress ? (
          <p className="mr-auto text-sm text-foreground-secondary" role="status">
            {progress}
          </p>
        ) : null}
        <Button type="button" variant="outline" onClick={() => router.push("/app/employees")} disabled={saving}>
          Cancel
        </Button>
        <Button type="button" onClick={() => void handleSubmit()} disabled={saving}>
          {saving ? "Adding…" : "Add employee"}
        </Button>
      </div>
    </div>
  );
}
