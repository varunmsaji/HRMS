"use client";

import { MapPin } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import {
  AssignWorkplacesForm,
  WorkplaceDatesDialog,
  WorkplacePeriod,
  WorkplaceStatusBadge,
  type DatedWorkplace,
} from "@/components/attendance/workplace-assignment";
import { useToast } from "@/components/common/toast";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { apiClient } from "@/lib/api/client";
import { describeApiError } from "@/lib/api/errors";
import {
  describeBulkResult,
  isUsableGeofence,
  type EmployeeWorkplace,
  type EmployeeWorkplaces,
  type GeofenceWorkplace,
} from "@/lib/geofence/types";

const MODE_NOTES: Record<string, string> = {
  DISABLED: "Location is not checked for this employee, so they can punch from anywhere.",
  OPTIONAL: "Location is recorded for this employee but never blocks a punch.",
  REQUIRED: "This employee can only punch in or out at the workplaces below.",
};

/** Where one employee may sign in and out: their own branch plus extra workplaces. Rendered only
 * for holders of `ATTENDANCE.WORKPLACE_ASSIGN`; the API enforces the same permission. */
export function EmployeeWorkplacesCard({
  employeeId,
  employeeLabel,
}: {
  employeeId: string;
  employeeLabel: string;
}) {
  const { toast } = useToast();
  const [data, setData] = useState<EmployeeWorkplaces | null>(null);
  const [places, setPlaces] = useState<GeofenceWorkplace[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<DatedWorkplace | null>(null);
  const [removing, setRemoving] = useState<EmployeeWorkplace | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [mine, all] = await Promise.all([
        apiClient.get<EmployeeWorkplaces>(`/attendance/employees/${employeeId}/workplaces`),
        apiClient.getList<GeofenceWorkplace>("/attendance/geofences"),
      ]);
      setData(mine);
      setPlaces(all.data);
      setError(null);
    } catch (err) {
      setError(describeApiError(err));
    }
  }, [employeeId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function remove(workplace: EmployeeWorkplace) {
    setBusy(true);
    try {
      await apiClient.delete(`/attendance/workplace-authorizations/${workplace.authorization_id}`);
      toast({ title: `${workplace.name} removed`, variant: "success" });
      setRemoving(null);
      await load();
    } catch (err) {
      toast({ title: "Could not remove", description: describeApiError(err), variant: "danger" });
    } finally {
      setBusy(false);
    }
  }

  // An ended workplace can be assigned again; one that is current or upcoming cannot.
  const held = new Set(
    (data?.workplaces ?? []).filter((w) => w.status !== "EXPIRED").map((w) => w.branch_id),
  );
  const addable = places
    .filter((p) => isUsableGeofence(p) && !held.has(p.branch_id))
    .map((p) => ({ id: p.branch_id, label: p.name }));

  return (
    <section
      aria-labelledby="employee-workplaces-heading"
      className="space-y-3 rounded-md border border-border p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <MapPin aria-hidden className="mt-0.5 h-5 w-5 text-foreground-muted" />
          <div className="space-y-1">
            <h3 id="employee-workplaces-heading" className="text-sm font-semibold text-foreground">
              Workplaces
            </h3>
            <p className="text-sm text-foreground-secondary">
              {data
                ? (MODE_NOTES[data.mode] ?? "")
                : error
                  ? "Workplaces could not be loaded."
                  : "Loading…"}
            </p>
          </div>
        </div>
        {data ? (
          <Button type="button" variant="outline" onClick={() => setAdding(true)}>
            Add workplaces
          </Button>
        ) : null}
      </div>

      {error ? (
        <p role="alert" className="text-sm text-danger">
          {error}{" "}
          <Button type="button" variant="ghost" size="xs" onClick={() => void load()}>
            Retry
          </Button>
        </p>
      ) : null}

      {data && data.workplaces.length === 0 ? (
        <p className="text-sm text-foreground-muted">No workplace is assigned.</p>
      ) : data ? (
        <ul className="divide-y divide-border">
          {data.workplaces.map((w) => (
            <li key={w.branch_id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <div className="space-y-0.5">
                <div className="flex flex-wrap items-center gap-2 text-sm font-medium text-foreground">
                  {w.name}
                  {w.is_assigned_branch ? (
                    <Badge variant="outline">Own branch</Badge>
                  ) : (
                    <WorkplaceStatusBadge status={w.status} />
                  )}
                  {!w.usable ? <Badge variant="warning">Cannot be used yet</Badge> : null}
                </div>
                <p className="text-xs text-foreground-secondary">
                  {!w.usable ? (
                    "This branch is inactive or has no coordinates and radius."
                  ) : w.is_assigned_branch ? (
                    "Always allowed. Change it in the employee's assignment."
                  ) : (
                    <WorkplacePeriod from={w.effective_from} to={w.effective_to} />
                  )}
                </p>
              </div>
              {!w.is_assigned_branch && w.authorization_id ? (
                <div className="flex gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    aria-label={`Change dates for ${w.name}`}
                    onClick={() =>
                      setEditing({
                        authorizationId: w.authorization_id as string,
                        title: `${employeeLabel} at ${w.name}`,
                        from: w.effective_from,
                        to: w.effective_to,
                      })
                    }
                  >
                    Change dates
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    aria-label={`Remove ${w.name}`}
                    onClick={() => setRemoving(w)}
                  >
                    Remove
                  </Button>
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}

      <Dialog open={adding} onOpenChange={setAdding}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Add workplaces</DialogTitle>
            <DialogDescription>
              {employeeLabel} will be able to sign in at one workplace and sign out at another.
            </DialogDescription>
          </DialogHeader>
          <AssignWorkplacesForm
            employeeIds={[employeeId]}
            workplaces={addable}
            onSaved={(result) => {
              setAdding(false);
              toast({ title: describeBulkResult(result), variant: "success" });
              void load();
            }}
          />
        </DialogContent>
      </Dialog>

      {editing ? (
        <WorkplaceDatesDialog
          key={editing.authorizationId}
          workplace={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            toast({ title: "Dates saved", variant: "success" });
            void load();
          }}
        />
      ) : null}

      <Dialog open={removing !== null} onOpenChange={(open) => (!open && !busy ? setRemoving(null) : null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Remove {removing?.name}?</DialogTitle>
            <DialogDescription>
              {employeeLabel} will no longer be able to punch there. Past punches are not changed.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button type="button" variant="outline" disabled={busy} onClick={() => setRemoving(null)}>
              Cancel
            </Button>
            <Button
              type="button"
              disabled={busy}
              onClick={() => (removing ? void remove(removing) : undefined)}
            >
              {busy ? "Removing…" : "Remove workplace"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
