/// Takes a few more photos than a face punch needs and keeps the best ones, so a blink, a blur or a
/// face that slipped out of view is replaced on the phone instead of failing the punch.
///
/// QUALITY only. Nothing here decides who the person is or whether they are live: the server does,
/// on the photos it receives. No blur limit is enforced, because one cannot be tuned for every
/// phone; the blurriest photo is simply the first to be left out.
library;

import 'dart:typed_data';

/// The server refuses a larger photo (`FACE_LIVENESS_FRAME_MAX_BYTES`).
const maxShotBytes = 1024 * 1024;

/// The smallest face Face++ accepts, in pixels.
const minShotFacePx = 150.0;
const _maxShotAngle = 20.0;
const _minShotEyeOpen = 0.3;

class FaceShot {
  const FaceShot({
    required this.bytes,
    this.faceCount,
    this.faceWidthPx,
    this.yaw,
    this.pitch,
    this.leftEyeOpen,
    this.rightEyeOpen,
    this.sharpness,
  });

  final Uint8List bytes;

  /// Null when the phone could not check the photo; that never counts against it.
  final int? faceCount;
  final double? faceWidthPx;
  final double? yaw;
  final double? pitch;
  final double? leftEyeOpen;
  final double? rightEyeOpen;

  /// Higher is sharper. Only comparable between photos of one capture.
  final double? sharpness;

  bool get sendable => bytes.isNotEmpty && bytes.length <= maxShotBytes;

  /// Exactly one face, or not checked.
  bool get showsOneFace => faceCount == null || faceCount == 1;

  /// Nothing the phone can see is wrong with it.
  bool get good =>
      sendable &&
      showsOneFace &&
      (faceWidthPx ?? minShotFacePx) >= minShotFacePx &&
      (yaw ?? 0).abs() <= _maxShotAngle &&
      (pitch ?? 0).abs() <= _maxShotAngle &&
      (leftEyeOpen ?? 1) >= _minShotEyeOpen &&
      (rightEyeOpen ?? 1) >= _minShotEyeOpen;
}

/// The [required] best of [shots], in the order they were taken. Null when they are not worth
/// sending: too few can be sent at all, or fewer than two (one, when only one is asked for) show a
/// single face, which the server would certainly refuse.
List<Uint8List>? pickBestShots(List<FaceShot> shots, int required) {
  final candidates = [for (var i = 0; i < shots.length; i++) if (shots[i].sendable) i];
  if (required < 1 || candidates.length < required) return null;
  int rank(FaceShot s) => s.good ? 0 : (s.showsOneFace ? 1 : 2);
  candidates.sort((a, b) {
    final byRank = rank(shots[a]).compareTo(rank(shots[b]));
    if (byRank != 0) return byRank;
    final bySharpness = (shots[b].sharpness ?? 0).compareTo(shots[a].sharpness ?? 0);
    return bySharpness != 0 ? bySharpness : a.compareTo(b);
  });
  final chosen = candidates.take(required).toList()..sort();
  final withFace = chosen.where((i) => shots[i].showsOneFace).length;
  if (withFace < (required < 2 ? required : 2)) return null;
  return [for (final i in chosen) shots[i].bytes];
}

/// What to tell the user when [pickBestShots] found nothing worth sending. Photos too big for the
/// server are the phone's doing, so better light would not help and is not suggested.
String shotsRejectedMessage(List<FaceShot> shots, int required) => shots.where((s) => s.sendable).length < required
    ? "This phone's photos could not be used for face attendance. Please contact HR."
    : 'Your face was not clear in the photos. Find good light, hold the phone steady and try again.';

/// Photos beyond the required number: one spare always (so the blurriest can go), and up to this
/// many while there are not yet enough good ones.
const maxSpareShots = 3;

/// Calls [shoot] until there are enough good photos, the spare limit is reached, or [mayContinue]
/// says there is no time for spares. The required photos are always taken. Null when [cancelled].
Future<List<FaceShot>?> takeShots({
  required int required,
  required Future<FaceShot> Function() shoot,
  required bool Function() mayContinue,
  required bool Function() cancelled,
  Duration gap = const Duration(milliseconds: 200),
}) async {
  final shots = <FaceShot>[];
  while (shots.length < required + maxSpareShots) {
    if (cancelled()) return null;
    if (shots.length >= required) {
      final enough = shots.length > required && shots.where((s) => s.good).length >= required;
      if (enough || !mayContinue()) break;
    }
    if (shots.isNotEmpty) await Future<void>.delayed(gap);
    if (cancelled()) return null;
    shots.add(await shoot());
  }
  return cancelled() ? null : shots;
}

/// How much fine detail a region of an RGBA image holds: the mean squared difference between each
/// sampled pixel and its neighbours. Null when the region is outside the image or too small.
double? regionSharpness(
  Uint8List rgba, {
  required int width,
  required int height,
  required int left,
  required int top,
  required int right,
  required int bottom,
  int step = 2,
}) {
  final x0 = left < 1 ? 1 : left;
  final y0 = top < 1 ? 1 : top;
  final x1 = right > width - 1 ? width - 1 : right;
  final y1 = bottom > height - 1 ? height - 1 : bottom;
  if (x1 - x0 < 8 || y1 - y0 < 8 || rgba.length < width * height * 4) return null;
  int luma(int x, int y) {
    final i = (y * width + x) * 4;
    return (299 * rgba[i] + 587 * rgba[i + 1] + 114 * rgba[i + 2]) ~/ 1000;
  }

  var sum = 0.0;
  var count = 0;
  for (var y = y0; y < y1; y += step) {
    for (var x = x0; x < x1; x += step) {
      final d = 4 * luma(x, y) - luma(x - 1, y) - luma(x + 1, y) - luma(x, y - 1) - luma(x, y + 1);
      sum += d * d;
      count++;
    }
  }
  return sum / count;
}
