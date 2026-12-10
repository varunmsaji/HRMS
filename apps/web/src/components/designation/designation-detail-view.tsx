"use client";

import { Briefcase, Layers, Network, Wallet } from "lucide-react";

import {
  CodeChip,
  DetailField,
  DetailGrid,
  DetailSection,
  DetailStrip,
  EmptyValue,
  RecordDatesSection,
  RecordLink,
  StatusBadge,
} from "@/components/common/detail-view";
import type { Department } from "@/lib/department/types";
import type { Designation } from "@/lib/designation/types";
import { daysApproxHint, daysLabel, rupeesLabel } from "@/lib/display/format";
import type { Grade } from "@/lib/grade/types";

export function DesignationDetailView({
  designation,
  departments,
  grades,
}: {
  designation: Designation;
  departments: Department[];
  grades: Grade[];
}) {
  const department = designation.department_id
    ? departments.find((d) => d.id === designation.department_id)
    : null;
  const grade = designation.grade_id ? grades.find((g) => g.id === designation.grade_id) : null;
  const band =
    grade && (grade.min_ctc != null || grade.max_ctc != null)
      ? `${rupeesLabel(grade.min_ctc) ?? "—"} – ${rupeesLabel(grade.max_ctc) ?? "—"}`
      : null;

  return (
    <div className="space-y-6">
      <DetailStrip>
        <StatusBadge active={designation.is_active} />
        {designation.code ? <CodeChip>{designation.code}</CodeChip> : null}
        {grade?.level != null ? (
          <span className="inline-flex items-center gap-1.5">
            <Layers className="size-4 text-foreground-muted" aria-hidden="true" />
            Level {grade.level}
          </span>
        ) : null}
      </DetailStrip>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <DetailSection icon={Briefcase} title="Role" description="The job title people hold.">
          <DetailGrid>
            <DetailField label="Designation title" value={designation.title} />
            <DetailField label="Designation code" value={designation.code} mono />
          </DetailGrid>
        </DetailSection>

        <DetailSection
          icon={Network}
          title="Department & grade"
          description="Where this role sits and how senior it is."
        >
          <DetailGrid>
            <DetailField label="Department" empty="Any department">
              {designation.department_id ? (
                department ? (
                  <RecordLink href={`/app/departments/${department.id}`}>{department.name}</RecordLink>
                ) : (
                  "Unknown department"
                )
              ) : undefined}
            </DetailField>
            <DetailField
              label="Grade"
              empty="No grade"
              hint={grade?.level != null ? `Level ${grade.level}` : null}
            >
              {designation.grade_id ? (
                grade ? (
                  <RecordLink href={`/app/grades/${grade.id}`}>{grade.name}</RecordLink>
                ) : (
                  "Unknown grade"
                )
              ) : undefined}
            </DetailField>
          </DetailGrid>
        </DetailSection>

        <DetailSection
          icon={Wallet}
          title="From the grade"
          description="Pay band and terms this role inherits from its grade."
        >
          {grade ? (
            <DetailGrid>
              <DetailField label="CTC band" value={band} className="sm:col-span-2" />
              <DetailField
                label="Notice period"
                value={daysLabel(grade.notice_period_days)}
                hint={daysApproxHint(grade.notice_period_days)}
              />
              <DetailField
                label="Probation"
                value={daysLabel(grade.probation_days)}
                hint={daysApproxHint(grade.probation_days)}
              />
            </DetailGrid>
          ) : (
            <p className="text-sm">
              <EmptyValue>Link a grade to give this role a pay band and notice terms.</EmptyValue>
            </p>
          )}
        </DetailSection>

        <RecordDatesSection
          noun="designation"
          createdAt={designation.created_at}
          updatedAt={designation.updated_at}
        />
      </div>
    </div>
  );
}
