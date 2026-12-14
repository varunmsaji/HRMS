import { FormField } from "@/components/common/form-field";
import { AddressInfoStep } from "@/components/onboarding/wizard/address-info-step";
import { EmergencyContactStep } from "@/components/onboarding/wizard/emergency-contact-step";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import {
  BLOOD_GROUP_OPTIONS,
  type EmployeeFormErrors,
  type EmployeeFormValues,
} from "@/lib/employee/validate-employee";
import { DateInput } from "@/components/ui/date-input";
import {
  GENDER_LABELS,
  GENDER_VALUES,
  MARITAL_STATUS_LABELS,
  MARITAL_STATUS_VALUES,
} from "@/lib/onboarding/public-wizard";

/** The same stored values onboarding uses (payroll matches gender against `FEMALE`/`MALE`). A
 * value saved before that, such as "Female", is still offered so it shows and is kept unless
 * changed. */
function choiceOptions(values: readonly string[], labels: Record<string, string>, current: string) {
  const options = values.map((value) => ({ value, label: labels[value] ?? value }));
  if (current && !values.includes(current)) options.push({ value: current, label: current });
  return options;
}

interface EmployeeFormProps {
  values: EmployeeFormValues;
  errors: EmployeeFormErrors;
  onChange: (values: EmployeeFormValues) => void;
  idPrefix?: string;
}

export function EmployeeForm({ values, errors, onChange, idPrefix = "" }: EmployeeFormProps) {
  function update<K extends keyof EmployeeFormValues>(key: K, value: EmployeeFormValues[K]) {
    onChange({ ...values, [key]: value });
  }

  const id = (name: string) => `${idPrefix}${name}`;

  return (
    <div className="space-y-6">
      <section>
        <h3 className="text-sm font-medium text-foreground">Name</h3>
        <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <FormField id={id("firstName")} label="First name" required error={errors.firstName}>
            <Input value={values.firstName} onChange={(e) => update("firstName", e.target.value)} />
          </FormField>
          <FormField id={id("middleName")} label="Middle name" error={errors.middleName}>
            <Input value={values.middleName} onChange={(e) => update("middleName", e.target.value)} />
          </FormField>
          <FormField id={id("lastName")} label="Last name" error={errors.lastName}>
            <Input value={values.lastName} onChange={(e) => update("lastName", e.target.value)} />
          </FormField>
        </div>
      </section>

      <section>
        <h3 className="text-sm font-medium text-foreground">Personal details</h3>
        <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <FormField id={id("dateOfBirth")} label="Date of birth" error={errors.dateOfBirth}>
            <DateInput
              value={values.dateOfBirth}
              onChange={(e) => update("dateOfBirth", e.target.value)}
            />
          </FormField>
          <FormField id={id("gender")} label="Gender" error={errors.gender}>
            <NativeSelect value={values.gender} onChange={(e) => update("gender", e.target.value)}>
              <option value="">Not specified</option>
              {choiceOptions(GENDER_VALUES, GENDER_LABELS, values.gender).map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField id={id("maritalStatus")} label="Marital status" error={errors.maritalStatus}>
            <NativeSelect value={values.maritalStatus} onChange={(e) => update("maritalStatus", e.target.value)}>
              <option value="">Not specified</option>
              {choiceOptions(MARITAL_STATUS_VALUES, MARITAL_STATUS_LABELS, values.maritalStatus).map(
                (option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ),
              )}
            </NativeSelect>
          </FormField>
          <FormField id={id("bloodGroup")} label="Blood group" error={errors.bloodGroup}>
            <NativeSelect value={values.bloodGroup} onChange={(e) => update("bloodGroup", e.target.value)}>
              <option value="">Not specified</option>
              {BLOOD_GROUP_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </NativeSelect>
          </FormField>
          <FormField id={id("nationality")} label="Nationality" error={errors.nationality}>
            <Input value={values.nationality} onChange={(e) => update("nationality", e.target.value)} />
          </FormField>
          <FormField
            id={id("fatherOrHusbandName")}
            label="Father's / husband's name"
            error={errors.fatherOrHusbandName}
          >
            <Input
              value={values.fatherOrHusbandName}
              onChange={(e) => update("fatherOrHusbandName", e.target.value)}
            />
          </FormField>
        </div>
      </section>

      <section>
        <h3 className="text-sm font-medium text-foreground">Personal contact</h3>
        <p className="mt-1 text-xs text-foreground-muted">
          Used for personal correspondence only — work email/mobile are assigned separately once
          employment begins.
        </p>
        <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <FormField id={id("personalEmail")} label="Personal email" error={errors.personalEmail}>
            <Input
              type="email"
              value={values.personalEmail}
              onChange={(e) => update("personalEmail", e.target.value)}
            />
          </FormField>
          <FormField id={id("personalMobile")} label="Personal mobile" error={errors.personalMobile}>
            <Input value={values.personalMobile} onChange={(e) => update("personalMobile", e.target.value)} />
          </FormField>
        </div>
      </section>

      <section>
        <h3 className="text-sm font-medium text-foreground">Address</h3>
        <div className="mt-3">
          <AddressInfoStep
            values={values.address}
            errors={errors.address ?? {}}
            onChange={(next) => update("address", next)}
          />
        </div>
      </section>

      <section>
        <h3 className="text-sm font-medium text-foreground">Emergency contact</h3>
        <p className="mt-1 text-xs text-foreground-muted">
          Optional. If you add one, a name and a phone number are needed.
        </p>
        <div className="mt-3">
          <EmergencyContactStep
            values={values.emergency}
            errors={errors.emergency ?? {}}
            onChange={(next) => update("emergency", next)}
          />
        </div>
      </section>
    </div>
  );
}
