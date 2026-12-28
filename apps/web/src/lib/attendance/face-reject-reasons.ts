/** Why HR turned a face enrollment down (`FaceRejectReason` on the server): the label HR picks
 * from, and the tip the employee sees before enrolling again. Mirrors the mobile app's list. */
export type FaceRejectReasonCode = "BLURRY" | "POOR_LIGHT" | "FACE_COVERED" | "NOT_SAME_PERSON" | "OTHER";

export interface FaceRejectReason {
  code: FaceRejectReasonCode;
  label: string;
  tip: string | null;
}

export const FACE_REJECT_REASONS: FaceRejectReason[] = [
  {
    code: "BLURRY",
    label: "Photos were blurry",
    tip: "Hold the phone steady at arm’s length and wipe the camera lens before you start.",
  },
  {
    code: "POOR_LIGHT",
    label: "Too dark or backlit",
    tip: "Face a window or a lamp so light falls evenly on your face — not with a light behind you.",
  },
  {
    code: "FACE_COVERED",
    label: "Face partly covered",
    tip: "Remove sunglasses, a mask or a cap, and keep hair off your face.",
  },
  {
    code: "NOT_SAME_PERSON",
    label: "Not the employee",
    tip: "Make sure only you are in front of the camera for all three photos.",
  },
  { code: "OTHER", label: "Other", tip: null },
];

export function faceRejectReason(code: string | null | undefined): FaceRejectReason | null {
  return FACE_REJECT_REASONS.find((r) => r.code === code) ?? null;
}
