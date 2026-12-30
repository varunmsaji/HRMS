"use client";

import { ScanFace } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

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
import { ApiError, describeApiError } from "@/lib/api/errors";
import { FACE_REJECT_REASONS, faceRejectReason } from "@/lib/attendance/face-reject-reasons";
import { formatDateTime } from "@/lib/attendance/format";
import type { FaceEnrollmentStatus, FaceEnrollmentWindow, FaceProfile } from "@/lib/attendance/types";
import { reportHandledError } from "@/lib/observability/report-client-error";
import { useAuth } from "@/lib/auth/auth-context";

interface FaceEnrollmentCardProps {
  employeeId: string;
  employeeLabel: string;
}

/** The captures HR reviews, in the order they are taken. Only enrollments submitted when five
 * photos were taken have the last two; for the rest the API answers 404 and they are skipped. */
const REVIEW_ANGLES = [
  { angle: "front", label: "Straight on" },
  { angle: "left", label: "Turned left" },
  { angle: "right", label: "Turned right" },
  { angle: "up", label: "Looking up" },
  { angle: "down", label: "Looking down" },
] as const;

type ReviewPhotos = { angle: string; label: string; url: string }[];

function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

/** HR side of face enrollment: open a one-time self-enrollment window (the employee captures
 * their face in the mobile app), then approve or reject what they submitted. Rendered only for
 * callers holding `ATTENDANCE.FACE_ENROLLMENT_MANAGE`; the server still enforces scope. */
export function FaceEnrollmentCard({ employeeId, employeeLabel }: FaceEnrollmentCardProps) {
  const { user } = useAuth();
  const { toast } = useToast();
  const tz = user?.company_timezone ?? "Asia/Kolkata";
  const base = `/attendance/face-profiles/${employeeId}`;

  const [status, setStatus] = useState<FaceEnrollmentStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reviewPhotos, setReviewPhotos] = useState<ReviewPhotos | null>(null);
  const [photoError, setPhotoError] = useState<string | null>(null);
  const [referencePhoto, setReferencePhoto] = useState<string | null>(null);
  const [revokeOpen, setRevokeOpen] = useState(false);
  const [initiateOpen, setInitiateOpen] = useState(false);
  const [rejectOpen, setRejectOpen] = useState(false);
  const [rejectNote, setRejectNote] = useState("");
  const [rejectReason, setRejectReason] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      setStatus(await apiClient.get<FaceEnrollmentStatus>(`${base}/enrollment`));
    } catch (err) {
      setLoadError(describeApiError(err));
    } finally {
      setLoading(false);
    }
  }, [base]);

  useEffect(() => {
    void load();
  }, [load]);

  const profile = status?.profile ?? null;
  // A window with no tries left is no use to the employee; HR opens a new one in its place.
  const outOfTries = status?.open_window != null && status.attempts_remaining === 0;
  const openWindowRow = outOfTries ? null : (status?.open_window ?? null);
  const pending = profile?.status === "PENDING_APPROVAL";

  useEffect(() => {
    setReviewPhotos(null);
    setPhotoError(null);
    if (!pending || !profile?.has_review_photo) return;
    let cancelled = false;
    // Fetched through the API (auth + no-store) and shown as data: URLs — the CSP allows
    // `img-src 'self' data:` only, and the photos are never given a URL of their own. Only a turned
    // angle the server says does not exist is skipped (older enrollments kept fewer); any other
    // failure hides a photo HR has to see, so approving stays off until all of them load.
    void Promise.all(
      REVIEW_ANGLES.map(async ({ angle, label }) => {
        const path = angle === "front" ? `${base}/review-photo` : `${base}/review-photo?angle=${angle}`;
        try {
          const file = await apiClient.download(path);
          return [{ angle, label, url: await blobToDataUrl(file.blob) }];
        } catch (err) {
          if (angle !== "front" && err instanceof ApiError && err.status === 404) return [];
          throw err;
        }
      }),
    ).then(
      (photos) => {
        if (!cancelled) setReviewPhotos(photos.flat());
      },
      (err: unknown) => {
        if (!cancelled) setPhotoError(describeApiError(err));
      },
    );
    return () => {
      cancelled = true;
    };
    // `profile` is a new object on every read, so a new submission is always fetched afresh.
  }, [base, pending, profile]);

  useEffect(() => {
    setReferencePhoto(null);
    if (!pending) return;
    let cancelled = false;
    // Only a help: nothing on the record, or no permission to see documents, shows nothing.
    apiClient
      .download(`/employees/${employeeId}/documents/photo`)
      .then((file) => blobToDataUrl(file.blob))
      .then((url) => {
        if (!cancelled) setReferencePhoto(url);
      })
      .catch(reportHandledError);
    return () => {
      cancelled = true;
    };
  }, [employeeId, pending]);

  async function act(
    run: () => Promise<unknown>,
    success: string,
    failure: string,
    describeSuccess?: (result: unknown) => string | undefined,
  ) {
    setBusy(true);
    try {
      const result = await run();
      toast({ title: success, description: describeSuccess?.(result), variant: "success" });
      await load();
      return true;
    } catch (err) {
      toast({ title: failure, description: describeApiError(err), variant: "danger" });
      // 409 (already open / pending / enrolled), 404 (window gone) and expiry all mean the screen
      // is stale: re-read the canonical state instead of trusting what was last rendered.
      await load();
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function initiate() {
    if (busy) return;
    const ok = await act(
      () => apiClient.post<FaceEnrollmentWindow>(`${base}/enrollment-window`),
      "Enrollment initiated",
      "Could not initiate face enrollment",
      (result) => {
        // Say only what is true: the window exists; the email is merely queued, never "sent".
        switch ((result as FaceEnrollmentWindow | undefined)?.notification_status) {
          case "QUEUED":
            return `A notification email has been queued for ${employeeLabel}.`;
          default:
            return `${employeeLabel} can complete enrollment from their HRMS dashboard. A notification could not be sent.`;
        }
      },
    );
    setInitiateOpen(false);
    return ok;
  }
  const cancelWindow = () =>
    act(() => apiClient.delete(`${base}/enrollment-window`), "Face enrollment cancelled", "Could not cancel");
  const approve = () =>
    act(() => apiClient.post<FaceProfile>(`${base}/approve`), "Face profile approved", "Could not approve");
  async function reject() {
    const ok = await act(
      () =>
        apiClient.post<FaceProfile>(`${base}/reject`, {
          note: rejectNote.trim() || null,
          ...(rejectReason ? { reason_code: rejectReason } : {}),
        }),
      "Face profile rejected",
      "Could not reject",
    );
    if (ok) {
      setRejectOpen(false);
      setRejectNote("");
      setRejectReason("");
    }
  }
  async function revoke() {
    const ok = await act(() => apiClient.delete<FaceProfile>(base), "Face profile revoked", "Could not revoke");
    if (ok) setRevokeOpen(false);
  }

  let badge: React.ReactNode = null;
  let description = "";
  let actions: React.ReactNode = null;

  if (profile?.status === "ENROLLED") {
    badge = <Badge variant="success">Enrolled</Badge>;
    description = `Approved ${formatDateTime(profile.reviewed_at ?? profile.enrolled_at, tz)}`;
    actions = (
      <Button type="button" variant="outline" disabled={busy} onClick={() => setRevokeOpen(true)}>
        Revoke
      </Button>
    );
  } else if (pending && profile) {
    badge = <Badge variant="warning">Awaiting approval</Badge>;
    description = `Submitted ${formatDateTime(profile.enrolled_at, tz)} from the mobile app. Check that this is ${employeeLabel} before approving.`;
    actions = (
      <>
        <Button type="button" variant="outline" disabled={busy} onClick={() => setRejectOpen(true)}>
          Reject
        </Button>
        <Button type="button" disabled={busy || !reviewPhotos?.length} onClick={() => void approve()}>
          Approve
        </Button>
      </>
    );
  } else if (openWindowRow) {
    badge = <Badge variant="info">Enrollment open</Badge>;
    const initiated = !openWindowRow.opened_by_user_id
      ? "Opened automatically"
      : openWindowRow.opened_by_user_id === user?.id
        ? "Initiated by you"
        : "Initiated by HR";
    description = `Enrollment is currently available for ${employeeLabel} in the mobile app. ${initiated} ${formatDateTime(openWindowRow.opened_at, tz)} · expires ${formatDateTime(openWindowRow.expires_at, tz)}. It closes once they finish.`;
    actions = (
      <Button type="button" variant="outline" disabled={busy} onClick={() => void cancelWindow()}>
        Cancel enrollment
      </Button>
    );
  } else {
    if (outOfTries) {
      badge = <Badge variant="warning">No tries left</Badge>;
      description = `${employeeLabel} has used every try for this enrollment. Initiate enrollment again to give them more.`;
    } else if (profile?.status === "REJECTED") {
      badge = <Badge variant="danger">Rejected</Badge>;
      const reasonLabel = faceRejectReason(profile.review_reason_code)?.label;
      const note = profile.review_note ? ` ${reasonLabel ? "Note" : "Reason"}: ${profile.review_note}` : "";
      description = `Rejected ${formatDateTime(profile.reviewed_at, tz)}. Initiate enrollment again to let them retry.${reasonLabel ? ` Reason: ${reasonLabel}.` : ""}${note}`;
    } else if (profile?.status === "REVOKED") {
      badge = <Badge variant="warning">Revoked</Badge>;
      description = `Revoked ${formatDateTime(profile.revoked_at, tz)}. The face record was deleted from the verification service.`;
    } else {
      badge = <Badge variant="outline">Not enrolled</Badge>;
      description = `Face attendance has not been set up. Initiate enrollment so ${employeeLabel} can register their face from the mobile app.`;
    }
    actions = (
      <Button type="button" disabled={busy} onClick={() => setInitiateOpen(true)}>
        Initiate face enrollment
      </Button>
    );
  }

  return (
    <section aria-labelledby="face-enrollment-heading" className="space-y-3 rounded-md border border-border p-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <ScanFace aria-hidden className="mt-0.5 h-5 w-5 text-foreground-muted" />
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <h3 id="face-enrollment-heading" className="text-sm font-semibold text-foreground">
                Face attendance
              </h3>
              {!loading && !loadError ? badge : null}
            </div>
            <p className="text-sm text-foreground-secondary">
              {loading ? "Loading…" : loadError ? loadError : description}
            </p>
          </div>
        </div>
        {!loading && !loadError ? <div className="flex items-center gap-2">{actions}</div> : null}
      </div>

      {pending ? (
        !profile?.has_review_photo ? (
          <p className="text-sm text-foreground-muted">
            There are no photos to check, so this cannot be approved. Reject it and ask {employeeLabel} to enroll again.
          </p>
        ) : photoError ? (
          <div role="alert" className="flex flex-wrap items-center gap-3 text-sm text-foreground-secondary">
            <span>The submitted photos could not be loaded, so this cannot be approved yet. {photoError}</span>
            <Button type="button" variant="outline" size="sm" disabled={busy} onClick={() => void load()}>
              Try again
            </Button>
          </div>
        ) : reviewPhotos === null ? (
          <p className="text-sm text-foreground-muted">Loading submitted photos…</p>
        ) : (
          <ul aria-label="Submitted face photos" className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {referencePhoto ? (
              <li>
                <figure className="space-y-1">
                  {/* eslint-disable-next-line @next/next/no-img-element -- data URL from the employee's documents */}
                  <img
                    src={referencePhoto}
                    alt={`Photo on ${employeeLabel}'s record`}
                    className="aspect-[3/4] w-full rounded-md border-2 border-primary bg-surface-secondary object-cover"
                  />
                  <figcaption className="text-center text-xs font-medium text-foreground">
                    On their record (compare)
                  </figcaption>
                </figure>
              </li>
            ) : null}
            {reviewPhotos.map(({ angle, label, url }) => (
              <li key={angle}>
                <figure className="space-y-1">
                  {/* eslint-disable-next-line @next/next/no-img-element -- data URL of a photo under review */}
                  <img
                    src={url}
                    alt={`Face submitted for ${employeeLabel}, ${label.toLowerCase()}`}
                    className="aspect-[3/4] w-full rounded-md border border-border bg-surface-secondary object-cover"
                  />
                  <figcaption className="text-center text-xs text-foreground-secondary">{label}</figcaption>
                </figure>
              </li>
            ))}
          </ul>
        )
      ) : null}

      <Dialog open={initiateOpen} onOpenChange={(next) => (!busy ? setInitiateOpen(next) : null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Initiate face enrollment?</DialogTitle>
            <DialogDescription>
              This will allow {employeeLabel} to securely enroll their face for face attendance.
              They will need to give consent and complete the face capture, and the enrollment is
              reviewed by HR before it takes effect. Access expires after the configured time
              period.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button type="button" variant="outline" disabled={busy} onClick={() => setInitiateOpen(false)}>
              Cancel
            </Button>
            <Button type="button" disabled={busy} onClick={() => void initiate()}>
              {busy ? "Initiating…" : "Initiate enrollment"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={rejectOpen} onOpenChange={(next) => (!busy ? setRejectOpen(next) : null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Reject face enrollment?</DialogTitle>
            <DialogDescription>
              The submitted face is deleted from the verification service. You can open enrollment
              again for {employeeLabel} afterwards.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-1 text-sm">
            <label htmlFor="face-reject-reason" className="text-foreground-secondary">
              What was wrong? (optional — the employee gets a matching tip)
            </label>
            <select
              id="face-reject-reason"
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground focus-visible:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/20"
            >
              <option value="">Not specified</option>
              {FACE_REJECT_REASONS.map((r) => (
                <option key={r.code} value={r.code}>
                  {r.label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1 text-sm">
            <label htmlFor="face-reject-note" className="text-foreground-secondary">
              Note (shown to the employee, optional)
            </label>
            <textarea
              id="face-reject-note"
              value={rejectNote}
              onChange={(e) => setRejectNote(e.target.value)}
              maxLength={500}
              rows={3}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground focus-visible:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/20"
            />
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" disabled={busy} onClick={() => setRejectOpen(false)}>
              Cancel
            </Button>
            <Button type="button" variant="destructive" disabled={busy} onClick={() => void reject()}>
              {busy ? "Rejecting…" : "Reject"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={revokeOpen} onOpenChange={(next) => (!busy ? setRevokeOpen(next) : null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Revoke face profile?</DialogTitle>
            <DialogDescription>
              {employeeLabel}&apos;s face record will be deleted from the verification service and
              they will no longer be able to punch in with their face. You can open enrollment
              again later.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button type="button" variant="outline" disabled={busy} onClick={() => setRevokeOpen(false)}>
              Cancel
            </Button>
            <Button type="button" variant="destructive" disabled={busy} onClick={() => void revoke()}>
              {busy ? "Revoking…" : "Revoke"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
