"use client";

import { ChevronRight, Crown, GitFork, Network, Workflow } from "lucide-react";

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
import type { Branch } from "@/lib/branch/types";
import type { Department } from "@/lib/department/types";
import { initials } from "@/lib/display/format";

/** Walks parent links up to the top, guarding against cycles. */
function ancestorsOf(department: Department, all: Department[]): Department[] {
  const byId = new Map(all.map((d) => [d.id, d]));
  const chain: Department[] = [];
  const seen = new Set<string>([department.id]);
  let parentId = department.parent_id;
  while (parentId && !seen.has(parentId)) {
    const parent = byId.get(parentId);
    if (!parent) break;
    chain.unshift(parent);
    seen.add(parent.id);
    parentId = parent.parent_id;
  }
  return chain;
}

export function DepartmentDetailView({
  department,
  departments,
  branches,
  headName,
}: {
  department: Department;
  departments: Department[];
  branches: Branch[];
  headName: string | null;
}) {
  const branch = department.branch_id ? branches.find((b) => b.id === department.branch_id) : null;
  const parent = department.parent_id ? departments.find((d) => d.id === department.parent_id) : null;
  const ancestors = ancestorsOf(department, departments);
  const children = departments
    .filter((d) => d.parent_id === department.id)
    .sort((a, b) => a.name.localeCompare(b.name));

  return (
    <div className="space-y-6">
      <DetailStrip>
        <StatusBadge active={department.is_active} />
        {department.code ? <CodeChip>{department.code}</CodeChip> : null}
        <nav aria-label="Department path" className="flex flex-wrap items-center gap-1 text-foreground-muted">
          <span>{ancestors.length === 0 ? "Top-level department" : "Under"}</span>
          {ancestors.map((a) => (
            <span key={a.id} className="inline-flex items-center gap-1">
              <ChevronRight className="size-3.5" aria-hidden="true" />
              <RecordLink href={`/app/departments/${a.id}`}>{a.name}</RecordLink>
            </span>
          ))}
        </nav>
      </DetailStrip>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <DetailSection icon={Network} title="Identity" description="How this department is named.">
          <DetailGrid>
            <DetailField label="Department name" value={department.name} />
            <DetailField label="Department code" value={department.code} mono />
          </DetailGrid>
        </DetailSection>

        <DetailSection
          icon={Workflow}
          title="Hierarchy"
          description="Where this department sits in your organisation."
        >
          <DetailGrid>
            <DetailField label="Branch" empty="All branches">
              {department.branch_id ? (
                branch ? (
                  <RecordLink href={`/app/branches/${branch.id}`}>{branch.name}</RecordLink>
                ) : (
                  "Unknown branch"
                )
              ) : undefined}
            </DetailField>
            <DetailField label="Parent department" empty="None — top-level">
              {department.parent_id ? (
                parent ? (
                  <RecordLink href={`/app/departments/${parent.id}`}>{parent.name}</RecordLink>
                ) : (
                  "Unknown department"
                )
              ) : undefined}
            </DetailField>
          </DetailGrid>
        </DetailSection>

        <DetailSection
          icon={Crown}
          title="Leadership"
          description="The head approves leave as the Head of Department stage."
        >
          {headName ? (
            <div className="flex items-center gap-3">
              <span
                aria-hidden="true"
                className="flex size-10 shrink-0 items-center justify-center rounded-full bg-primary-subtle text-sm font-semibold text-primary"
              >
                {initials(headName)}
              </span>
              <div>
                <p className="text-xs font-medium text-foreground-muted">Department head</p>
                <p className="text-sm font-medium text-foreground">{headName}</p>
              </div>
            </div>
          ) : (
            <DetailGrid>
              <DetailField label="Department head" empty="No head assigned" />
            </DetailGrid>
          )}
        </DetailSection>

        <DetailSection
          icon={GitFork}
          title="Sub-departments"
          description="Departments that report into this one."
        >
          {children.length > 0 ? (
            <ul className="divide-y divide-border rounded-md border border-border">
              {children.map((child) => (
                <li key={child.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                  <RecordLink href={`/app/departments/${child.id}`}>{child.name}</RecordLink>
                  <StatusBadge active={child.is_active} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm">
              <EmptyValue>No sub-departments</EmptyValue>
            </p>
          )}
        </DetailSection>

        <RecordDatesSection
          noun="department"
          createdAt={department.created_at}
          updatedAt={department.updated_at}
          className="lg:col-span-2"
        />
      </div>
    </div>
  );
}
