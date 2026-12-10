"use client";

import { CalendarClock, Layers, ShieldCheck, Wallet } from "lucide-react";

import {
  CodeChip,
  DetailField,
  DetailGrid,
  DetailSection,
  DetailStrip,
  RecordDatesSection,
  StatusBadge,
} from "@/components/common/detail-view";
import { compactRupees, daysApproxHint, daysLabel, rupeesLabel } from "@/lib/display/format";
import type { Grade } from "@/lib/grade/types";

export function GradeDetailView({ grade }: { grade: Grade }) {
  const hasBand = grade.min_ctc != null && grade.max_ctc != null && grade.max_ctc > 0;
  const spread =
    hasBand && grade.min_ctc! > 0
      ? `Max is ${(grade.max_ctc! / grade.min_ctc!).toFixed(1).replace(/\.0$/, "")}× the minimum`
      : null;

  return (
    <div className="space-y-6">
      <DetailStrip>
        <StatusBadge active={grade.is_active} />
        <CodeChip>{grade.code}</CodeChip>
        {grade.level != null ? (
          <span className="inline-flex items-center gap-1.5">
            <Layers className="size-4 text-foreground-muted" aria-hidden="true" />
            Seniority level {grade.level}
          </span>
        ) : null}
      </DetailStrip>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <DetailSection icon={Layers} title="Identity" description="How this grade is named and ranked.">
          <DetailGrid>
            <DetailField label="Grade name" value={grade.name} />
            <DetailField label="Grade code" value={grade.code} mono />
            <DetailField
              label="Level"
              value={grade.level == null ? null : String(grade.level)}
              empty="No level set"
              hint="Higher levels are more senior"
            />
          </DetailGrid>
        </DetailSection>

        <DetailSection
          icon={Wallet}
          title="Compensation band"
          description="Annual cost-to-company range for roles in this grade."
        >
          <DetailGrid>
            <DetailField label="Min CTC" value={rupeesLabel(grade.min_ctc)} />
            <DetailField label="Max CTC" value={rupeesLabel(grade.max_ctc)} />
            {hasBand ? (
              <div className="sm:col-span-2">
                <div
                  className="relative h-2 rounded-full bg-muted"
                  role="img"
                  aria-label={`Band from ${compactRupees(grade.min_ctc)} to ${compactRupees(grade.max_ctc)}`}
                >
                  <div
                    className="absolute inset-y-0 rounded-full bg-primary"
                    style={{
                      left: `${Math.min(100, Math.max(0, (grade.min_ctc! / grade.max_ctc!) * 100))}%`,
                      right: 0,
                    }}
                  />
                </div>
                <div className="mt-1 flex justify-between text-xs text-foreground-muted">
                  <span>₹0</span>
                  <span>{spread}</span>
                </div>
              </div>
            ) : null}
          </DetailGrid>
        </DetailSection>

        <DetailSection
          icon={CalendarClock}
          title="Employment terms"
          description="Notice and probation for people in this grade."
        >
          <DetailGrid>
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
        </DetailSection>

        <DetailSection
          icon={ShieldCheck}
          title="Approval authority"
          description="How much someone in this grade can approve."
        >
          <DetailGrid>
            <DetailField
              label="Approval limit"
              value={rupeesLabel(grade.approval_limit)}
              empty="No approval limit set"
            />
          </DetailGrid>
        </DetailSection>

        <RecordDatesSection
          noun="grade"
          createdAt={grade.created_at}
          updatedAt={grade.updated_at}
          className="lg:col-span-2"
        />
      </div>
    </div>
  );
}
