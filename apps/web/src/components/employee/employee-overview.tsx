"use client";

import {
  ArrowRight,
  AlertTriangle,
  Banknote,
  Briefcase,
  Building2,
  CalendarCheck,
  CalendarClock,
  Clock3,
  Laptop,
  MapPin,
  Network,
  Pencil,
  ScrollText,
  UserRound,
} from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { computeInitials } from "@/components/employee/employee-identity";
import { tenureLabel } from "@/components/employee/employee-profile-hero";
import { EmployeeSideCards } from "@/components/employee/employee-side-cards";
import type { EmployeeSectionKey } from "@/components/employee/employee-section-nav";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/common/error-state";
import { LoadingState } from "@/components/common/loading-state";
import { formatCompanyDate } from "@/lib/dates/company-date";
import { useCompanyDatePattern } from "@/lib/dates/use-company-date";
import { ApiError, describeApiError } from "@/lib/api/errors";
import type { AssignmentChangeType, Employee } from "@/lib/employee/types";
import { PAY_BASIS_LABELS, type PayBasis } from "@/lib/employee/types";
import type { EmployeeWorkSummary } from "@/lib/employee/use-employee-work-summary";
import {
  GENDER_LABELS,
  INDIA_STATE_CODES,
  MARITAL_STATUS_LABELS,
  RELATIONSHIP_LABELS,
} from "@/lib/onboarding/public-wizard";

/** A stored code shown by its label; anything else (older free-text values) as it is. */
function labelOf(labels: Record<string, string>, value: string | null): string | null {
  return value ? (labels[value] ?? value) : null;
}

function formatAddress(parts: Array<string | null | undefined>, stateCode?: string | null, pincode?: string | null): string | null {
  const state = stateCode ? (INDIA_STATE_CODES[stateCode.toUpperCase()] ?? stateCode) : null;
  const place = [state, pincode].filter(Boolean).join(" ");
  const text = [...parts, place].map((part) => part?.trim()).filter(Boolean).join(", ");
  return text || null;
}

const WORK_LOCATION_LABELS: Record<string, string> = {
  OFFICE: "Office",
  WFH: "Work from home",
  HYBRID: "Hybrid",
  FIELD: "Field",
};

const NEEDS_EMPLOYMENT_HINT = "Add an employment record first: an assignment can only start from a joining date.";

/** What the Overview lets you change from where you are. Left out entirely on the employee's own
 * profile, which is read-only; each action is also hidden when the user may not do it. */
export interface OverviewActions {
  canEditDetails: boolean;
  canChangeWork: boolean;
  /** Opens the personal-details editor. */
  onEditDetails: () => void;
  /** Opens the assignment-change dialog, with a change type pre-selected where one fits. */
  onChangeWork: (changeType: AssignmentChangeType | "") => void;
  /** Jumps to a section that has its own editor. */
  onOpenSection: (section: EmployeeSectionKey) => void;
}

/** Sections with their own editors, offered on the Overview so everything editable is reachable
 * from here. The section itself shows what the user may do in it. */
const OTHER_EDITABLE_SECTIONS: ReadonlyArray<{ key: EmployeeSectionKey; label: string }> = [
  { key: "compensation", label: "Compensation" },
  { key: "salary", label: "Salary" },
  { key: "statutory", label: "Statutory" },
  { key: "banking", label: "Banking" },
  { key: "identity", label: "Identity" },
  { key: "experience", label: "Experience" },
  { key: "education", label: "Education" },
  { key: "dependents", label: "Dependents" },
  { key: "documents", label: "Documents" },
];

function Section({
  title,
  icon,
  description,
  action,
  children,
}: {
  title: string;
  icon: ReactNode;
  description?: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-label={title} className="rounded-2xl border border-border bg-surface shadow-elevation-1">
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-border-subtle px-5 py-4">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary-subtle text-primary">
            {icon}
          </span>
          <div>
            <h2 className="text-base font-semibold text-foreground">{title}</h2>
            {description ? <p className="text-xs text-foreground-muted">{description}</p> : null}
          </div>
        </div>
        {action ? <div className="flex flex-wrap items-center gap-2">{action}</div> : null}
      </header>
      <div className="px-5 py-2">{children}</div>
    </section>
  );
}

/** The pencil that sits in the corner of a field; shown only when the user may change it. */
function EditPencil({ label, onEdit }: { label: string; onEdit: () => void }) {
  return (
    <button
      type="button"
      onClick={onEdit}
      aria-label={`Edit ${label.toLowerCase()}`}
      title={`Edit ${label.toLowerCase()}`}
      className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-foreground-muted transition-colors hover:bg-primary-subtle hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:opacity-0 sm:group-hover:opacity-100 sm:focus-visible:opacity-100"
    >
      <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
    </button>
  );
}

/** One labelled value as a small card: icon, label, value, and an edit pencil on hover. */
function Tile({
  label,
  icon,
  value,
  hint,
  mono = false,
  onEdit,
}: {
  label: string;
  icon: ReactNode;
  value: string | null | undefined;
  hint?: string | null;
  mono?: boolean;
  onEdit?: () => void;
}) {
  const hasValue = Boolean(value && value.trim());
  return (
    <div className="group flex min-w-0 items-start gap-3 rounded-xl border border-border-strong bg-surface px-3.5 py-3 shadow-elevation-1 transition-colors hover:border-primary-border hover:bg-primary-subtle/20">
      <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary-subtle text-primary ring-1 ring-primary-border">
        {icon}
      </span>
      <div className="min-w-0 flex-1">
        <dt className="text-xs text-foreground-muted">{label}</dt>
        <dd className="mt-0.5 text-sm">
          {hasValue ? (
            <span className={`break-words font-semibold text-foreground ${mono ? "font-mono" : ""}`}>{value}</span>
          ) : (
            <span className="text-foreground-disabled">Not set</span>
          )}
        </dd>
        {hasValue && hint ? <p className="mt-0.5 text-xs text-foreground-muted">{hint}</p> : null}
      </div>
      {onEdit ? <EditPencil label={label} onEdit={onEdit} /> : null}
    </div>
  );
}

/** The headline of the Work card: what they do, in which team, and who they answer to. */
function RoleBanner({
  designation,
  department,
  manager,
  onEditDesignation,
  onEditDepartment,
  onEditManager,
}: {
  designation: string | null;
  department: string | null;
  manager: { id: string; name: string } | null;
  onEditDesignation?: () => void;
  onEditDepartment?: () => void;
  onEditManager?: () => void;
}) {
  return (
    <div role="group" aria-label="Role" className="my-3 grid gap-px overflow-hidden rounded-xl border border-border-strong bg-border-strong shadow-elevation-1 md:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
      <div className="bg-gradient-to-br from-primary-subtle/70 to-surface px-4 py-4">
        <div className="group flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="text-2xs font-semibold uppercase tracking-wider text-foreground-muted">Designation</p>
            <div className="mt-1 break-words text-lg font-semibold leading-snug text-foreground">
              {designation ?? <span className="text-base font-normal text-foreground-disabled">Not set</span>}
            </div>
          </div>
          {onEditDesignation ? <EditPencil label="Designation" onEdit={onEditDesignation} /> : null}
        </div>
        <div className="group mt-3 flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2 text-sm">
            <Network className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
            <span className="sr-only">Department</span>
            <div className="min-w-0 break-words">
              {department ? (
                <span className="font-medium text-foreground">{department}</span>
              ) : (
                <span className="text-foreground-disabled">No department</span>
              )}
            </div>
          </div>
          {onEditDepartment ? <EditPencil label="Department" onEdit={onEditDepartment} /> : null}
        </div>
      </div>
      <div className="group flex items-center justify-between gap-3 bg-surface px-4 py-4">
        <div className="flex min-w-0 items-center gap-3">
          {manager ? (
            <span
              aria-hidden="true"
              className="flex h-10 w-10 shrink-0 select-none items-center justify-center rounded-full bg-info-subtle text-sm font-semibold text-info ring-1 ring-info-border"
            >
              {computeInitials(manager.name, "")}
            </span>
          ) : (
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-surface-secondary text-foreground-disabled ring-1 ring-border-subtle">
              <UserRound className="h-4 w-4" aria-hidden="true" />
            </span>
          )}
          <div className="min-w-0">
            <p className="text-2xs font-semibold uppercase tracking-wider text-foreground-muted">
              Reporting manager
            </p>
            <div className="mt-0.5 text-sm">
              {manager ? (
                <Link
                  href={`/app/employees/${manager.id}`}
                  className="break-words font-semibold text-foreground hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {manager.name}
                </Link>
              ) : (
                <span className="text-foreground-disabled">Not set</span>
              )}
            </div>
          </div>
        </div>
        {onEditManager ? <EditPencil label="Reporting manager" onEdit={onEditManager} /> : null}
      </div>
    </div>
  );
}

function SubHeading({ children }: { children: ReactNode }) {
  return (
    <h3 className="pb-1 pt-4 text-2xs font-semibold uppercase tracking-wider text-foreground-muted first:pt-2">
      {children}
    </h3>
  );
}

/** A filled-in fact in the personal grid. Empty facts are not shown here; they are listed once,
 * below, so the card is not a column of "Not provided". */
function Fact({ label, value, hint }: { label: string; value: string; hint?: string | null }) {
  return (
    <div className="min-w-0 rounded-xl bg-surface-secondary/60 px-3.5 py-2.5">
      <dt className="text-xs text-foreground-muted">{label}</dt>
      <dd className="mt-0.5 break-words text-sm font-medium text-foreground">
        {value}
        {hint ? <span className="ml-1.5 font-normal text-foreground-muted">{hint}</span> : null}
      </dd>
    </div>
  );
}

function ageOn(dateOfBirth: string, today = new Date()): number | null {
  const [y, m, d] = dateOfBirth.split("-").map(Number);
  if (!y || !m || !d) return null;
  let age = today.getFullYear() - y;
  if (today.getMonth() + 1 < m || (today.getMonth() + 1 === m && today.getDate() < d)) age -= 1;
  return age >= 0 ? age : null;
}

export function EmployeeOverview({
  employee,
  work,
  workLoading,
  workError,
  actions,
}: {
  employee: Employee;
  work: EmployeeWorkSummary | null;
  workLoading: boolean;
  workError: ApiError | null;
  actions?: OverviewActions;
}) {
  const datePattern = useCompanyDatePattern();
  const age = employee.date_of_birth ? ageOn(employee.date_of_birth) : null;
  const legalName = [employee.first_name, employee.middle_name, employee.last_name].filter(Boolean).join(" ");

  const editDetails = actions?.canEditDetails ? actions.onEditDetails : undefined;
  // An assignment can only sit inside an employment period, so none can be recorded before one exists.
  const needsEmployment = !workLoading && !workError && work !== null && work.employment === null;
  const changeWork = (type: AssignmentChangeType | "") =>
    actions?.canChangeWork && !needsEmployment ? () => actions.onChangeWork(type) : undefined;
  const openEmployment = actions ? () => actions.onOpenSection("employment") : undefined;

  const personal: Array<{ label: string; value: string | null | undefined; hint?: string | null }> = [
    { label: "Legal name", value: legalName },
    ...(employee.display_name?.trim() && employee.display_name.trim() !== legalName
      ? [{ label: "Display name", value: employee.display_name }]
      : []),
    {
      label: "Date of birth",
      value: employee.date_of_birth ? formatCompanyDate(employee.date_of_birth, datePattern) : null,
      hint: age !== null ? `${age} yrs` : null,
    },
    { label: "Gender", value: labelOf(GENDER_LABELS, employee.gender) },
    { label: "Marital status", value: labelOf(MARITAL_STATUS_LABELS, employee.marital_status) },
    { label: "Blood group", value: employee.blood_group },
    { label: "Nationality", value: employee.nationality },
    { label: "Father's / husband's name", value: employee.father_or_husband_name },
  ];
  const contact: Array<{ label: string; value: string | null | undefined }> = [
    { label: "Personal email", value: employee.personal_email },
    { label: "Personal mobile", value: employee.personal_mobile },
  ];
  const presentAddress = formatAddress(
    [employee.present_address_line1, employee.present_address_line2, employee.present_city],
    employee.present_state_code,
    employee.present_pincode,
  );
  const permanentAddress =
    employee.permanent_same_as_present === false
      ? formatAddress(
          [employee.permanent_address_line1, employee.permanent_address_line2, employee.permanent_city],
          employee.permanent_state_code,
          employee.permanent_pincode,
        )
      : null;
  const address: Array<{ label: string; value: string | null | undefined }> = [
    {
      label: "Present address",
      value: presentAddress,
    },
    ...(employee.permanent_same_as_present === false
      ? [{ label: "Permanent address", value: permanentAddress }]
      : []),
  ];
  const relationship = labelOf(RELATIONSHIP_LABELS, employee.emergency_contact_relationship ?? null);
  const emergency: Array<{ label: string; value: string | null | undefined }> = [
    {
      label: "Emergency contact",
      value: employee.emergency_contact_name
        ? [employee.emergency_contact_name, relationship ? `(${relationship})` : null].filter(Boolean).join(" ")
        : null,
    },
    { label: "Emergency phone", value: employee.emergency_contact_phone },
  ];
  const filled = <T extends { value: string | null | undefined }>(list: T[]) =>
    list.filter((f): f is T & { value: string } => Boolean(f.value && f.value.trim()));
  const missing = [...personal, ...contact, ...address, ...emergency].filter((f) => !(f.value && f.value.trim())).map((f) => f.label);

  const editButton = (label: string) =>
    editDetails ? (
      <Button type="button" variant="outline" size="sm" onClick={editDetails} aria-label={label}>
        <Pencil className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
        Edit
      </Button>
    ) : null;

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
      <div className="grid min-w-0 content-start gap-6">
        <Section
          title="Work and role"
          icon={<Briefcase className="h-4 w-4" aria-hidden="true" />}
          description="Where they sit, who they report to and when they work."
          action={
            actions?.canChangeWork ? (
              <>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={needsEmployment}
                  title={needsEmployment ? NEEDS_EMPLOYMENT_HINT : undefined}
                  onClick={() => actions.onChangeWork("SHIFT_CHANGE")}
                >
                  Change shift
                </Button>
                <Button
                  type="button"
                  size="sm"
                  disabled={needsEmployment}
                  title={needsEmployment ? NEEDS_EMPLOYMENT_HINT : undefined}
                  onClick={() => actions.onChangeWork("")}
                >
                  Change assignment
                </Button>
              </>
            ) : null
          }
        >
          {workLoading ? <LoadingState label="Loading work information…" /> : null}
          {workError && !workLoading ? (
            <ErrorState
              message={
                workError.status === 403
                  ? "You do not have permission to view this employee's work information."
                  : describeApiError(workError)
              }
            />
          ) : null}

          {!workLoading && !workError && work ? (
            <>
              {needsEmployment ? (
                <div
                  role="alert"
                  className="my-3 flex flex-wrap items-start gap-3 rounded-xl border border-warning-border bg-warning-subtle px-4 py-3"
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
                  <div className="min-w-0 flex-1 text-sm">
                    <p className="font-semibold text-foreground">No employment record yet</p>
                    <p className="mt-0.5 text-foreground-secondary">
                      Shift, branch, department, designation and manager can&apos;t be assigned until this
                      employee has an employment record (company and joining date). Add it first, then assign.
                    </p>
                  </div>
                  {openEmployment ? (
                    <Button type="button" size="sm" variant="outline" onClick={openEmployment}>
                      Add employment
                    </Button>
                  ) : null}
                </div>
              ) : null}
              <RoleBanner
                  designation={work.designation}
                  department={work.department}
                  manager={work.manager}
                  onEditDesignation={changeWork("PROMOTION")}
                  onEditDepartment={changeWork("TRANSFER")}
                  onEditManager={changeWork("MANAGER_CHANGE")}
                />

              <SubHeading>Place and time</SubHeading>
              <dl className="grid gap-2.5 pb-3 sm:grid-cols-2 2xl:grid-cols-3">
                <Tile
                  label="Branch"
                  icon={<MapPin className="h-4 w-4" aria-hidden="true" />}
                  value={work.branch}
                  onEdit={changeWork("TRANSFER")}
                />
                <Tile
                  label="Work location"
                  icon={<Laptop className="h-4 w-4" aria-hidden="true" />}
                  value={
                    work.assignment?.work_location_type
                      ? (WORK_LOCATION_LABELS[work.assignment.work_location_type] ??
                        work.assignment.work_location_type)
                      : null
                  }
                  onEdit={changeWork("TRANSFER")}
                />
                <Tile
                  label="Shift"
                  icon={<Clock3 className="h-4 w-4" aria-hidden="true" />}
                  value={work.shift}
                  onEdit={changeWork("SHIFT_CHANGE")}
                />
              </dl>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle">
                <SubHeading>Employment</SubHeading>
                {openEmployment ? (
                  <Button type="button" variant="ghost" size="sm" className="mt-2" onClick={openEmployment}>
                    <ScrollText className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                    Edit employment
                  </Button>
                ) : null}
              </div>
              <dl className="grid gap-2.5 pb-3 sm:grid-cols-2">
                <Tile
                  label="Company"
                  icon={<Building2 className="h-4 w-4" aria-hidden="true" />}
                  value={work.company}
                />
                <Tile
                  label="Joining date"
                  icon={<CalendarCheck className="h-4 w-4" aria-hidden="true" />}
                  value={work.employment ? formatCompanyDate(work.employment.joining_date, datePattern) : null}
                  hint={
                    work.employment
                      ? (() => {
                          const tenure = tenureLabel(work.employment.joining_date);
                          return tenure ? `${tenure} with the company` : null;
                        })()
                      : null
                  }
                  onEdit={openEmployment}
                />
                <Tile
                  label="Probation ends"
                  icon={<CalendarClock className="h-4 w-4" aria-hidden="true" />}
                  value={
                    work.employment?.probation_end_date
                      ? formatCompanyDate(work.employment.probation_end_date, datePattern)
                      : null
                  }
                  onEdit={openEmployment}
                />
                <Tile
                  label="Pay basis"
                  icon={<Banknote className="h-4 w-4" aria-hidden="true" />}
                  value={
                    work.employment
                      ? (PAY_BASIS_LABELS[work.employment.pay_basis as PayBasis] ?? work.employment.pay_basis)
                      : null
                  }
                  onEdit={openEmployment}
                />
              </dl>

            </>
          ) : null}
        </Section>

        <Section
          title="Personal details"
          icon={<UserRound className="h-4 w-4" aria-hidden="true" />}
          description="Identity, contact, address and emergency contact."
          action={editButton("Edit personal details")}
        >
          <dl className="grid grid-cols-1 gap-2 py-3 sm:grid-cols-2 2xl:grid-cols-3">
            {filled(personal).map((f) => (
              <Fact key={f.label} label={f.label} value={f.value} hint={f.hint} />
            ))}
          </dl>
          {filled(contact).length > 0 ? (
            <section aria-label="Contact">
              <SubHeading>Contact</SubHeading>
              {/* The email gets the room it needs; a mobile number is short. */}
              <dl className="grid grid-cols-1 gap-2 pb-3 lg:grid-cols-[minmax(0,1fr)_auto]">
                {filled(contact).map((f) => (
                  <Fact key={f.label} label={f.label} value={f.value} />
                ))}
              </dl>
            </section>
          ) : null}
          {filled(address).length > 0 ? (
            <section aria-label="Address">
              <SubHeading>Address</SubHeading>
              <dl className="grid grid-cols-1 gap-2 pb-3 lg:grid-cols-2">
                {filled(address).map((f) => (
                  <Fact key={f.label} label={f.label} value={f.value} />
                ))}
              </dl>
            </section>
          ) : null}
          {filled(emergency).length > 0 ? (
            <section aria-label="Emergency contact">
              <SubHeading>Emergency contact</SubHeading>
              <dl className="grid grid-cols-1 gap-2 pb-3 lg:grid-cols-[minmax(0,1fr)_auto]">
                {filled(emergency).map((f) => (
                  <Fact key={f.label} label={f.label} value={f.value} />
                ))}
              </dl>
            </section>
          ) : null}
          {missing.length > 0 ? (
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-dashed border-border px-3.5 py-2.5">
              <p className="text-xs text-foreground-secondary">
                <span className="font-medium text-foreground">Not added yet:</span> {missing.join(", ")}
              </p>
              {editDetails ? (
                <button
                  type="button"
                  onClick={editDetails}
                  className="text-xs font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  Add details
                </button>
              ) : null}
            </div>
          ) : null}
        </Section>

        {actions ? (
          <section
            aria-label="More to edit"
            className="rounded-2xl border border-border bg-surface px-5 py-4 shadow-elevation-1"
          >
            <h2 className="text-sm font-semibold text-foreground">More to edit</h2>
            <p className="mt-0.5 text-xs text-foreground-muted">
              Each opens its own section. What you can change there depends on your access.
            </p>
            <ul className="mt-3 flex flex-wrap gap-2">
              {OTHER_EDITABLE_SECTIONS.map((section) => (
                <li key={section.key}>
                  <button
                    type="button"
                    onClick={() => actions.onOpenSection(section.key)}
                    className="group inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-3 py-1.5 text-sm font-medium text-foreground-secondary transition-colors hover:border-primary-border hover:bg-primary-subtle hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    {section.label}
                    <ArrowRight
                      className="h-3.5 w-3.5 text-foreground-muted transition-transform group-hover:translate-x-0.5 group-hover:text-primary"
                      aria-hidden="true"
                    />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ) : null}
      </div>
      <EmployeeSideCards employeeId={employee.id} />
    </div>
  );
}
