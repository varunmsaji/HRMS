"use client";

import { Layers, Plus } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { GradeForm } from "@/components/grade/grade-form";
import { StatusBadge } from "@/components/common/detail-view";
import { EmptyState } from "@/components/common/empty-state";
import { ErrorState } from "@/components/common/error-state";
import { EmptyCell, EntityCell, ListSummary } from "@/components/common/list-view";
import { LoadingState } from "@/components/common/loading-state";
import { PageHeader } from "@/components/common/page-header";
import { useToast } from "@/components/common/toast";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeader,
  TableRow,
  TableRowAction,
} from "@/components/ui/table";
import { apiClient } from "@/lib/api/client";
import { ApiError, describeApiError, getFieldError } from "@/lib/api/errors";
import { compactRupees } from "@/lib/display/format";
import type { Grade } from "@/lib/grade/types";
import {
  EMPTY_GRADE_FORM_VALUES,
  buildCreatePayload,
  validateGradeForm,
  type GradeFormErrors,
  type GradeFormValues,
} from "@/lib/grade/validate-grade";

export default function GradesPage() {
  const { toast } = useToast();
  const [grades, setGrades] = useState<Grade[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [formValues, setFormValues] = useState<GradeFormValues>(EMPTY_GRADE_FORM_VALUES);
  const [formErrors, setFormErrors] = useState<GradeFormErrors>({});
  const [saving, setSaving] = useState(false);

  const loadGrades = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.get<Grade[]>("/grades");
      setGrades(data);
    } catch (err) {
      setGrades(null);
      setError(
        err instanceof ApiError
          ? err
          : new ApiError({ status: 0, code: "UNKNOWN_ERROR", message: "Something went wrong." }),
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadGrades();
  }, [loadGrades]);

  function openCreate() {
    setFormValues(EMPTY_GRADE_FORM_VALUES);
    setFormErrors({});
    setCreateOpen(true);
  }

  async function handleCreate() {
    const clientErrors = validateGradeForm(formValues);
    if (Object.keys(clientErrors).length > 0) {
      setFormErrors(clientErrors);
      return;
    }

    setSaving(true);
    setFormErrors({});
    try {
      await apiClient.post<Grade>("/grades", buildCreatePayload(formValues));
      setCreateOpen(false);
      toast({ title: "Grade added", variant: "success" });
      await loadGrades();
    } catch (err) {
      if (err instanceof ApiError && err.status === 422) {
        setFormErrors({
          name: getFieldError(err.details, "name"),
          maxCtc: getFieldError(err.details, "max_ctc"),
        });
        return;
      }
      if (err instanceof ApiError && err.status === 403) {
        setCreateOpen(false);
        toast({ title: "You don't have permission to add grades", variant: "danger" });
        return;
      }
      toast({
        title: "Could not add grade",
        description: describeApiError(err),
        variant: "danger",
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        backHref="/app/settings/organisation"
        backLabel="Company & structure"
        title="Grades"
        description="Compensation grades/bands your designations can reference."
        actions={
          grades && grades.length > 0 ? (
            <Button type="button" onClick={openCreate}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add Grade
            </Button>
          ) : null
        }
      />

      {!loading && !error && grades && grades.length > 0 ? (
        <ListSummary
          items={[
            { label: grades.length === 1 ? "grade" : "grades", value: grades.length },
            { label: "active", value: grades.filter((g) => g.is_active).length, tone: "success" },
            ...(grades.some((g) => !g.is_active)
              ? [{ label: "inactive", value: grades.filter((g) => !g.is_active).length, tone: "muted" as const }]
              : []),
            { label: "with a CTC band", value: grades.filter((g) => g.min_ctc != null || g.max_ctc != null).length },
          ]}
        />
      ) : null}

      <TableContainer>
        {loading ? <LoadingState label="Loading grades…" /> : null}

        {error && !loading ? (
          <div className="p-6">
            <ErrorState
              message={
                error.status === 403
                  ? "You do not have permission to view grades."
                  : describeApiError(error)
              }
              onRetry={() => void loadGrades()}
            />
          </div>
        ) : null}

        {!loading && !error && grades && grades.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={Layers}
              title="No grades have been configured yet."
              description="Add the compensation grades/bands your designations will reference."
              action={
                <Button type="button" onClick={openCreate}>
                  Add Grade
                </Button>
              }
            />
          </div>
        ) : null}

        {!loading && !error && grades && grades.length > 0 ? (
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Grade</TableHead>
                <TableHead>Level</TableHead>
                <TableHead>CTC band</TableHead>
                <TableHead>Notice / probation</TableHead>
                <TableHead>Status</TableHead>
                <TableHead align="right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {[...grades]
                .sort(
                  (a, b) =>
                    (a.level ?? Number.MAX_SAFE_INTEGER) - (b.level ?? Number.MAX_SAFE_INTEGER) ||
                    a.name.localeCompare(b.name),
                )
                .map((grade) => {
                  const band =
                    grade.min_ctc != null || grade.max_ctc != null
                      ? `${compactRupees(grade.min_ctc) ?? "—"} – ${compactRupees(grade.max_ctc) ?? "—"}`
                      : null;
                  const terms = [
                    grade.notice_period_days != null ? `${grade.notice_period_days}d notice` : null,
                    grade.probation_days != null ? `${grade.probation_days}d probation` : null,
                  ].filter(Boolean);
                  return (
                    <TableRow key={grade.id}>
                      <TableCell>
                        <EntityCell
                          icon={Layers}
                          href={`/app/grades/${grade.id}`}
                          name={grade.name}
                          inactive={!grade.is_active}
                          secondary={<span className="font-mono">{grade.code}</span>}
                        />
                      </TableCell>
                      <TableCell className="text-sm tabular-nums text-foreground-secondary">
                        {grade.level !== null ? (
                          `Level ${grade.level}`
                        ) : (
                          <span className="text-foreground-muted">No level set</span>
                        )}
                      </TableCell>
                      <TableCell className="text-sm tabular-nums text-foreground-secondary">
                        {band ?? <EmptyCell label="No band" />}
                      </TableCell>
                      <TableCell className="text-sm text-foreground-secondary">
                        {terms.length > 0 ? terms.join(" · ") : <EmptyCell label="No terms" />}
                      </TableCell>
                      <TableCell>
                        <StatusBadge active={grade.is_active} />
                      </TableCell>
                      <TableCell align="right">
                        <TableRowAction href={`/app/grades/${grade.id}`}>View</TableRowAction>
                      </TableCell>
                    </TableRow>
                  );
                })}
            </TableBody>
          </Table>
        ) : null}
      </TableContainer>

      <Dialog open={createOpen} onOpenChange={(open) => (!saving ? setCreateOpen(open) : null)}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Add Grade</DialogTitle>
          </DialogHeader>
          <div className="max-h-[60vh] overflow-y-auto pr-1">
            <GradeForm
              values={formValues}
              errors={formErrors}
              onChange={setFormValues}
              idPrefix="create-"
            />
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setCreateOpen(false)}
              disabled={saving}
            >
              Cancel
            </Button>
            <Button type="button" onClick={() => void handleCreate()} disabled={saving}>
              {saving ? "Adding…" : "Add grade"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
