import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/features/attendance/domain/face_pose_tracker.dart';

FacePoseReading face(double yaw, double pitch) => FacePoseReading(faceCount: 1, yaw: yaw, pitch: pitch);

/// Feeds [reading] until the tracker reports ready (or gives up), then captures.
bool hold(FacePoseTracker tracker, FacePoseReading reading) {
  for (var i = 0; i < tracker.requiredStableReadings; i++) {
    if (tracker.accept(reading)) {
      tracker.advance();
      return true;
    }
  }
  return false;
}

void main() {
  test('walks front, both turns and both tilts in order', () {
    final tracker = FacePoseTracker();
    expect(tracker.current.angle, 'front');
    expect(hold(tracker, face(2, -3)), isTrue);
    expect(tracker.current.angle, 'left');
    expect(hold(tracker, face(30, 0)), isTrue);
    expect(tracker.current.angle, 'right');
    expect(hold(tracker, face(-30, 0)), isTrue);
    expect(tracker.current.angle, 'up');
    expect(hold(tracker, face(0, 20)), isTrue);
    expect(tracker.current.angle, 'down');
    expect(hold(tracker, face(0, -20)), isTrue);
    expect(tracker.isDone, isTrue);
  });

  test('the second turn must go the opposite way from the first', () {
    final tracker = FacePoseTracker();
    hold(tracker, face(0, 0));
    hold(tracker, face(-28, 0));
    expect(hold(tracker, face(-28, 0)), isFalse, reason: 'same side as the first turn');
    expect(hold(tracker, face(28, 0)), isTrue);
  });

  test('the second tilt must go the opposite way from the first', () {
    final tracker = FacePoseTracker();
    hold(tracker, face(0, 0));
    hold(tracker, face(30, 0));
    hold(tracker, face(-30, 0));
    hold(tracker, face(0, -18));
    expect(hold(tracker, face(0, -18)), isFalse);
    expect(hold(tracker, face(0, 18)), isTrue);
  });

  test('front rejects a turned or tilted head', () {
    final tracker = FacePoseTracker();
    expect(hold(tracker, face(15, 0)), isFalse);
    expect(hold(tracker, face(0, 15)), isFalse);
    expect(tracker.current.angle, 'front');
  });

  test('turns outside 15-30 degrees do not count', () {
    final tracker = FacePoseTracker();
    hold(tracker, face(0, 0));
    expect(hold(tracker, face(8, 0)), isFalse, reason: 'too little');
    expect(hold(tracker, face(50, 0)), isFalse, reason: 'too far — face no longer matchable');
    expect(hold(tracker, face(22, 0)), isTrue);
  });

  test('needs several consecutive qualifying readings', () {
    final tracker = FacePoseTracker(requiredStableReadings: 3);
    expect(tracker.accept(face(0, 0)), isFalse);
    expect(tracker.accept(face(0, 0)), isFalse);
    expect(tracker.accept(face(20, 0)), isFalse, reason: 'a bad reading resets the count');
    expect(tracker.accept(face(0, 0)), isFalse);
    expect(tracker.accept(face(0, 0)), isFalse);
    expect(tracker.accept(face(0, 0)), isTrue);
  });

  test('no face or several faces never qualify, with a hint', () {
    final tracker = FacePoseTracker(requiredStableReadings: 1);
    const none = FacePoseReading(faceCount: 0);
    const two = FacePoseReading(faceCount: 2, yaw: 0, pitch: 0);
    expect(tracker.accept(none), isFalse);
    expect(tracker.accept(two), isFalse);
    expect(tracker.hintFor(none), contains('into the frame'));
    expect(tracker.hintFor(two), contains('only you'));
    expect(tracker.hintFor(face(0, 0)), isNull);
  });

  group('retaking one photo', () {
    /// A full run with the first turn at [turn] degrees and the first tilt at [tilt] degrees.
    FacePoseTracker fullRun({double turn = 25, double tilt = 18}) {
      final t = FacePoseTracker();
      hold(t, face(0, 0));
      hold(t, face(turn, 0));
      hold(t, face(-turn, 0));
      hold(t, face(0, tilt));
      hold(t, face(0, -tilt));
      expect(t.isDone, isTrue);
      return t;
    }

    test('a full run records the direction of every turn and tilt', () {
      expect(fullRun().recordedSigns, {'left': 1.0, 'right': -1.0, 'up': 1.0, 'down': -1.0});
      expect(fullRun(turn: -25, tilt: -18).recordedSigns, {'left': -1.0, 'right': 1.0, 'up': -1.0, 'down': 1.0});
    });

    test('retaking Side 2 must still go the other way from Side 1', () {
      final signs = fullRun().recordedSigns; // left was +1
      final t = FacePoseTracker.forRetake('right', recordedSigns: signs);
      expect(t.current.angle, 'right');
      expect(t.retakeAngle, 'right');
      expect(t.requiredSign, -1);
      expect(hold(t, face(25, 0)), isFalse, reason: 'same side as Side 1');
      expect(hold(t, face(-25, 0)), isTrue);
      expect(t.isDone, isTrue, reason: 'only the one step is run');
      expect(t.recordedSigns['right'], -1);
    });

    test('retaking Side 1 must go the other way from Side 2', () {
      final signs = fullRun().recordedSigns; // right was -1
      final t = FacePoseTracker.forRetake('left', recordedSigns: signs);
      expect(t.requiredSign, 1);
      expect(hold(t, face(-25, 0)), isFalse);
      expect(hold(t, face(25, 0)), isTrue);
    });

    test('retaking a tilt pairs with the other tilt', () {
      final signs = fullRun(tilt: -18).recordedSigns; // up -1, down +1
      final up = FacePoseTracker.forRetake('up', recordedSigns: signs);
      expect(hold(up, face(0, 18)), isFalse);
      expect(hold(up, face(0, -18)), isTrue);
      final down = FacePoseTracker.forRetake('down', recordedSigns: signs);
      expect(hold(down, face(0, -18)), isFalse);
      expect(hold(down, face(0, 18)), isTrue);
    });

    test('retaking the front photo needs a straight face, as in the full run', () {
      final t = FacePoseTracker.forRetake('front', recordedSigns: fullRun().recordedSigns);
      expect(t.requiredSign, isNull);
      expect(hold(t, face(15, 0)), isFalse);
      expect(hold(t, face(3, -2)), isTrue);
    });

    test('without recorded directions either side is accepted', () {
      final t = FacePoseTracker.forRetake('right');
      expect(t.requiredSign, isNull);
      expect(hold(t, face(25, 0)), isTrue);
    });

    test('the retake keeps the same limits as the full run', () {
      final t = FacePoseTracker.forRetake('right', recordedSigns: const {'left': 1});
      expect(hold(t, face(-10, 0)), isFalse, reason: 'too little');
      expect(hold(t, face(-45, 0)), isFalse, reason: 'too far');
    });
  });

  group('pose hints', () {
    FacePoseTracker at(String angle) {
      final t = FacePoseTracker();
      hold(t, face(0, 0));
      if (angle == 'left') return t;
      hold(t, face(25, 0));
      if (angle == 'right') return t;
      hold(t, face(-25, 0));
      if (angle == 'up') return t;
      hold(t, face(0, 18));
      return t;
    }

    test('front: phone height first, then turning toward the camera', () {
      final t = FacePoseTracker();
      expect(t.poseHint(face(0, 20)), contains('eye level'));
      expect(t.poseHint(face(20, 0)), contains('straight toward the camera'));
      expect(t.poseHint(face(2, 2)), isNull);
    });

    test('turns: too little, too far, chin and the wrong side are all explained', () {
      final first = at('left');
      expect(first.poseHint(face(5, 0)), 'Turn your head a little more');
      expect(first.poseHint(face(40, 0)), contains('Not so far'));
      expect(first.poseHint(face(22, 30)), 'Keep your chin level');
      expect(first.poseHint(face(22, 0)), isNull);
      final second = at('right'); // first turn went +
      expect(second.poseHint(face(22, 0)), 'Turn to the other side');
      expect(second.poseHint(face(-5, 0)), 'Turn your head a little more');
      expect(second.poseHint(face(-22, 0)), isNull);
    });

    test('tilts: too little, too far, facing forward and the wrong way', () {
      final first = at('up');
      expect(first.poseHint(face(0, 4)), 'Tilt your head a little more');
      expect(first.poseHint(face(0, 35)), contains('Not so far'));
      expect(first.poseHint(face(25, 15)), 'Keep facing forward');
      final second = at('down'); // first tilt went +
      expect(second.poseHint(face(0, 18)), 'Now tilt the other way');
      expect(second.poseHint(face(0, -18)), isNull);
    });

    test('no hint without a single face (hintFor covers that)', () {
      expect(FacePoseTracker().poseHint(const FacePoseReading(faceCount: 0)), isNull);
    });
  });

  group('progress toward a turn or tilt', () {
    test('front has no progress arc', () {
      expect(FacePoseTracker().progressFor(face(0, 0)), isNull);
    });

    test('fills toward the smallest angle that counts, and is in band once it counts', () {
      final t = FacePoseTracker();
      hold(t, face(0, 0));
      expect(t.progressFor(face(0, 0))!.fraction, 0);
      expect(t.progressFor(face(7.5, 0))!.fraction, closeTo(0.5, 0.001));
      final reached = t.progressFor(face(20, 0))!;
      expect(reached.fraction, 1);
      expect(reached.inBand, isTrue);
      expect(t.progressFor(face(45, 0))!.inBand, isFalse, reason: 'too far no longer counts');
    });

    test('turning the wrong way shows no progress', () {
      final t = FacePoseTracker();
      hold(t, face(0, 0));
      hold(t, face(25, 0));
      expect(t.progressFor(face(20, 0))!.fraction, 0);
      expect(t.progressFor(face(-20, 0))!.fraction, 1);
    });
  });
}
