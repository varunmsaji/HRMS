import type { FaceScan, FaceScanPhoto } from "@/lib/attendance/types";

export const FACE_SCANS_PATH = "/attendance/face-scans";

interface ResultText {
  label: string;
  /** What it means, or what HR can do about it. */
  help: string;
}

/** Every `result` the server records (`face_verification_attempt.decision`). */
const RESULTS: Record<string, ResultText> = {
  MATCHED: { label: "Passed", help: "The face matched and the punch was recorded." },
  NO_MATCH: {
    label: "Face did not match",
    help: "If this is the right person, poor light or an old enrollment is the usual cause. Enrolling again can help.",
  },
  IDENTITY_INCONSISTENT: {
    label: "One photo did not match",
    help: "At least one photo matched and another did not. Movement or poor light can cause this.",
  },
  AMBIGUOUS_FACE: { label: "More than one face", help: "Someone else was in view. Only the employee should be in front of the camera." },
  NO_FACE: { label: "No face found", help: "The face was missing or unclear in at least one photo. Better light and holding still help." },
  SPOOF_SUSPECTED: {
    label: "Looked like a photo or screen",
    help: "The check was not convinced a real person was there. Glare or poor light can cause it too, so ask before assuming misuse.",
  },
  LIVENESS_INCONCLUSIVE: {
    label: "Photos not clear enough",
    help: "The check could not tell whether a real person was there. Moving closer and better light help.",
  },
  NOT_ENROLLED: { label: "No usable face enrollment", help: "The employee needs to enroll their face again." },
  CHALLENGE_REJECTED: { label: "Face check expired or already used", help: "The employee only needs to start the face punch again." },
  CAPTURE_REPLAYED: { label: "Old photos sent again", help: "These photos were already used in an earlier scan. The app always takes new ones, so ask about it." },
  LIVENESS_ERROR: { label: "Our face check was not working", help: "Not the employee's fault. It does not count as a failed try." },
  PROVIDER_ERROR: { label: "Face service problem", help: "Not the employee's fault. It does not count as a failed try." },
};

export function faceScanResult(scan: Pick<FaceScan, "result" | "provider_down">): ResultText {
  const text = RESULTS[scan.result] ?? { label: "Refused", help: "The reason is not known." };
  return scan.result === "PROVIDER_ERROR" && scan.provider_down ? { ...text, label: "Face service was down" } : text;
}

/** One decimal, rounded down: 89.96% must not read as the 90% it missed. */
export function percent(score: string | null): string | null {
  const value = score === null ? NaN : Number(score);
  return Number.isFinite(value) ? `${(Math.floor(value * 1000 + 1e-6) / 10).toFixed(1)}%` : null;
}

const LIVE_PROBLEMS: Record<string, string> = {
  NO_FACE: "no face found",
  MULTIPLE_FACES: "more than one face",
  FACE_TOO_SMALL: "face too far away",
  LOW_CONFIDENCE: "not clear enough",
};

const MATCH_PROBLEMS: Record<string, string> = {
  NO_MATCH: "did not match",
  NO_FACE: "the face service found no face",
  MULTIPLE_FACES: "the face service found more than one face",
};

/** e.g. "Photo 2: real person 95.0%, did not match (86.0%)". */
export function describeScanPhoto(photo: FaceScanPhoto): string {
  const live = percent(photo.live_score);
  const withScore = (text: string, score: string | null) => (score ? `${text} (${score})` : text);
  const parts: string[] = [];
  if (photo.live_result === "LIVE") parts.push(live ? `real person ${live}` : "real person");
  else if (photo.live_result === "SPOOF_SUSPECTED") parts.push(withScore("looked like a photo or screen", live && `real person ${live}`));
  else parts.push(withScore(LIVE_PROBLEMS[photo.live_problem ?? ""] ?? "could not be checked", live && `real person ${live}`));

  const match = percent(photo.similarity);
  if (photo.match_result === "MATCHED") parts.push(match ? `matched ${match}` : "matched");
  else if (photo.match_result) parts.push(withScore(MATCH_PROBLEMS[photo.match_result] ?? "did not match", match));
  else if (photo.live_result === "LIVE") parts.push("match not checked");
  return `Photo ${photo.number}: ${parts.join(", ")}`;
}

/** Whether this photo is one that made the scan fail. */
export function photoFailed(photo: FaceScanPhoto): boolean {
  return photo.live_result !== "LIVE" || (photo.match_result !== null && photo.match_result !== "MATCHED");
}
