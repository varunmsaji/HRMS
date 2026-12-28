/// Why HR turned a face enrollment down (`FaceRejectReason` on the server), with the label HR picks
/// from and the tip the employee sees before enrolling again.
class FaceRejectReason {
  const FaceRejectReason(this.code, this.label, this.tip);
  final String code;
  final String label;
  final String? tip;
}

const faceRejectReasons = <FaceRejectReason>[
  FaceRejectReason('BLURRY', 'Photos were blurry', 'Hold the phone steady at arm’s length and wipe the camera lens before you start.'),
  FaceRejectReason('POOR_LIGHT', 'Too dark or backlit', 'Face a window or a lamp so light falls evenly on your face — not with a light behind you.'),
  FaceRejectReason('FACE_COVERED', 'Face partly covered', 'Remove sunglasses, a mask or a cap, and keep hair off your face.'),
  FaceRejectReason('NOT_SAME_PERSON', 'Not the employee', 'Make sure only you are in front of the camera for all three photos.'),
  FaceRejectReason('OTHER', 'Other', null),
];

FaceRejectReason? faceRejectReasonFor(String? code) {
  for (final r in faceRejectReasons) {
    if (r.code == code) return r;
  }
  return null;
}

/// The employee-facing tip for [code], or null for none / unknown / OTHER.
String? faceRejectTip(String? code) => faceRejectReasonFor(code)?.tip;
