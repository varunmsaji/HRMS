/// Guides the five-angle self-enrollment from live face-detection readings.
///
/// Turn and tilt directions are checked by *opposite sign* rather than by absolute sign: whether
/// a positive head yaw means "left" depends on camera mirroring and platform, so the second turn
/// just has to go the other way from the first (likewise for the two tilts). The angle names sent
/// to the server ("left", "right", "up", "down") are therefore capture-order labels; the server
/// only verifies that every capture is the same person as the front one.
library;

class FacePoseReading {
  const FacePoseReading({required this.faceCount, this.yaw, this.pitch});

  final int faceCount;

  /// Degrees; ML Kit `headEulerAngleY`.
  final double? yaw;

  /// Degrees; ML Kit `headEulerAngleX`.
  final double? pitch;
}

class FacePoseStep {
  const FacePoseStep(this.angle, this.instruction, this.label);

  /// Form field name the capture is submitted under.
  final String angle;
  final String instruction;

  /// Short name under the step's thumbnail ("Front", "Side 1"...).
  final String label;
}

const facePoseSteps = [
  FacePoseStep('front', 'Look straight at the camera', 'Front'),
  FacePoseStep('left', 'Slowly turn your head a little to one side', 'Side 1'),
  FacePoseStep('right', 'Now turn a little to the other side', 'Side 2'),
  FacePoseStep('up', 'Tilt your head up a little', 'Up'),
  FacePoseStep('down', 'Now tilt your head down a little', 'Down'),
];

/// The two turns go opposite ways, and so do the two tilts.
const _partner = {'left': 'right', 'right': 'left', 'up': 'down', 'down': 'up'};

bool _isTurn(String angle) => angle == 'left' || angle == 'right';
bool _isTilt(String angle) => angle == 'up' || angle == 'down';

/// How far the head has moved toward the current step's target, for the progress arc.
class FacePoseProgress {
  const FacePoseProgress({required this.fraction, required this.inBand});

  /// 0..1: how far toward the smallest angle that counts (1 = reached).
  final double fraction;

  /// True while the reading would count for this step.
  final bool inBand;
}

class FacePoseTracker {
  FacePoseTracker({this.requiredStableReadings = 3})
      : _steps = facePoseSteps,
        retakeAngle = null;

  /// Re-runs one step on its own (the person retakes one photo on the review page).
  ///
  /// [recordedSigns] are the directions the first full run captured (see [recordedSigns]). A turn
  /// or tilt must still go the opposite way from its partner photo: retaking "right" after "left"
  /// was turned one way needs the other way, and retaking "left" needs the opposite of "right".
  FacePoseTracker.forRetake(String angle, {Map<String, double> recordedSigns = const {}, this.requiredStableReadings = 3})
      : _steps = [facePoseSteps.firstWhere((s) => s.angle == angle)],
        retakeAngle = angle {
    _signs
      ..addAll(recordedSigns)
      ..remove(angle);
  }

  /// Consecutive qualifying readings needed before a step is captured, so a passing glance
  /// doesn't trigger the shutter.
  final int requiredStableReadings;

  /// The one step being retaken, or null for the full five-step run.
  final String? retakeAngle;

  static const _frontMax = 10.0;
  static const _turnMin = 15.0;
  static const _turnMax = 30.0;
  static const _tiltMin = 10.0;
  static const _tiltMax = 25.0;

  final List<FacePoseStep> _steps;
  final Map<String, double> _signs = {};
  int _index = 0;
  int _stable = 0;
  double? _pendingSign;

  bool get isDone => _index >= _steps.length;
  FacePoseStep get current => _steps[_index];
  int get completedSteps => _index;

  /// The direction (+1 / -1) each captured turn or tilt went, keyed by angle. Pass it to
  /// [FacePoseTracker.forRetake] so a retaken photo still pairs up with its partner.
  Map<String, double> get recordedSigns => Map.unmodifiable(_signs);

  /// The sign the current step must have (+1 / -1), or null when either direction will do.
  /// ML Kit: positive yaw = the face turns toward the right of the (unmirrored) camera image;
  /// positive pitch = the face looks up.
  double? get requiredSign {
    if (isDone) return null;
    final avoid = _avoidSign(current.angle);
    return avoid == null ? null : -avoid;
  }

  double? _avoidSign(String angle) {
    final partner = _partner[angle];
    return partner == null ? null : _signs[partner];
  }

  /// Hint for the user when the current reading doesn't qualify, or null when it does.
  String? hintFor(FacePoseReading reading) {
    if (reading.faceCount == 0) return 'Move your face into the frame';
    if (reading.faceCount > 1) return 'Make sure only you are in the frame';
    return null;
  }

  /// What to change about the head position for the current step, or null when the pose is
  /// right (or there is no single face to judge; [hintFor] covers that).
  String? poseHint(FacePoseReading r) {
    if (isDone || r.faceCount != 1 || r.yaw == null || r.pitch == null) return null;
    if (_qualifyingSign(r) != null) return null;
    final yaw = r.yaw!;
    final pitch = r.pitch!;
    final angle = current.angle;
    final avoid = _avoidSign(angle);
    if (angle == 'front') {
      if (pitch.abs() > _frontMax) return 'Hold the phone at eye level and look straight ahead';
      if (yaw.abs() > _frontMax) return 'Turn your face straight toward the camera';
      return null;
    }
    if (_isTurn(angle)) {
      if (avoid != null && yaw.sign == avoid && yaw.abs() >= _turnMin / 2) return 'Turn to the other side';
      if (pitch.abs() > _tiltMax) return 'Keep your chin level';
      if (yaw.abs() < _turnMin) return 'Turn your head a little more';
      if (yaw.abs() > _turnMax) return 'Not so far — turn back a little';
      return null;
    }
    if (avoid != null && pitch.sign == avoid && pitch.abs() >= _tiltMin / 2) return 'Now tilt the other way';
    if (yaw.abs() > _turnMin) return 'Keep facing forward';
    if (pitch.abs() < _tiltMin) return 'Tilt your head a little more';
    if (pitch.abs() > _tiltMax) return 'Not so far — tilt back a little';
    return null;
  }

  /// Progress toward the current turn or tilt, or null for the front step (nothing to fill).
  FacePoseProgress? progressFor(FacePoseReading r) {
    if (isDone || r.faceCount != 1 || r.yaw == null || r.pitch == null) return null;
    final angle = current.angle;
    if (!_isTurn(angle) && !_isTilt(angle)) return null;
    final value = _isTurn(angle) ? r.yaw! : r.pitch!;
    final minimum = _isTurn(angle) ? _turnMin : _tiltMin;
    final avoid = _avoidSign(angle);
    final wrongWay = avoid != null && value.sign == avoid;
    final fraction = wrongWay ? 0.0 : (value.abs() / minimum).clamp(0.0, 1.0);
    return FacePoseProgress(fraction: fraction, inBand: _qualifyingSign(r) != null);
  }

  /// Feeds one reading; returns true once the current step has been held long enough to capture.
  bool accept(FacePoseReading reading) {
    if (isDone) return false;
    final sign = _qualifyingSign(reading);
    if (sign == null) {
      _stable = 0;
      _pendingSign = null;
      return false;
    }
    if (_pendingSign != null && _pendingSign != sign) _stable = 0;
    _pendingSign = sign;
    _stable++;
    return _stable >= requiredStableReadings;
  }

  /// Call after the current step's photo was captured.
  void advance() {
    final angle = current.angle;
    if (_pendingSign != null && _partner.containsKey(angle)) _signs[angle] = _pendingSign!;
    _index++;
    _stable = 0;
    _pendingSign = null;
  }

  /// Returns a sign (1 / -1, or 0 for the front step) when [reading] satisfies the current step.
  double? _qualifyingSign(FacePoseReading reading) {
    if (reading.faceCount != 1 || reading.yaw == null || reading.pitch == null) return null;
    final yaw = reading.yaw!;
    final pitch = reading.pitch!;
    final angle = current.angle;
    final avoid = _avoidSign(angle);
    switch (angle) {
      case 'front':
        return yaw.abs() <= _frontMax && pitch.abs() <= _frontMax ? 0 : null;
      case 'left':
      case 'right':
        if (yaw.abs() < _turnMin || yaw.abs() > _turnMax || pitch.abs() > _tiltMax) return null;
        final sign = yaw.sign;
        if (sign == avoid) return null;
        return sign;
      case 'up':
      case 'down':
        if (pitch.abs() < _tiltMin || pitch.abs() > _tiltMax || yaw.abs() > _turnMin) return null;
        final sign = pitch.sign;
        if (sign == avoid) return null;
        return sign;
    }
    return null;
  }
}
