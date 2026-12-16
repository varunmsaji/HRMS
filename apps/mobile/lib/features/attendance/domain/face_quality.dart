/// On-device quality checks run before the automatic photo, so photos the server or HR would turn
/// down are caught before they use up one of the limited tries. Pure functions over numbers and
/// bytes, unit-tested without a camera.
///
/// Only the eyes-open check can hold back the shutter, and only for the front photo when ML Kit
/// reports both eyes. Lighting is advice only: brightness thresholds cannot be tuned for every
/// phone, skin tone and room without real devices, and a hard brightness gate could stop someone
/// from ever finishing. Both add to the existing pose and framing checks and never relax them.
library;

import 'dart:typed_data';

/// Below this ML Kit "eye open" probability an eye counts as closed. Open eyes usually read
/// above 0.9 and closed ones below 0.1; the low bar leaves room for glasses and narrow eyes.
const eyeOpenMinProbability = 0.3;

/// False only when ML Kit reports both eyes and at least one looks closed. Null probabilities
/// (classification off, or the eye not visible) never block.
bool eyesLookOpen(double? leftOpen, double? rightOpen) {
  if (leftOpen == null || rightOpen == null) return true;
  return leftOpen >= eyeOpenMinProbability && rightOpen >= eyeOpenMinProbability;
}

enum FaceLighting { ok, tooDark, backlit }

/// Mean brightness (0-255) of the face against the whole frame.
FaceLighting judgeLighting({required double faceLuma, required double frameLuma}) {
  if (faceLuma < 60) return FaceLighting.tooDark;
  if (frameLuma - faceLuma >= 50 && faceLuma < 110) return FaceLighting.backlit;
  return FaceLighting.ok;
}

String? lightingHint(FaceLighting lighting) => switch (lighting) {
      FaceLighting.ok => null,
      FaceLighting.tooDark => 'Find more light on your face',
      FaceLighting.backlit => 'Light is behind you — turn to face the light',
    };

/// A rectangle in whole pixels: [left, top) to [right, bottom).
class PixelRect {
  const PixelRect(this.left, this.top, this.right, this.bottom);
  final int left;
  final int top;
  final int right;
  final int bottom;

  @override
  bool operator ==(Object other) =>
      other is PixelRect && other.left == left && other.top == top && other.right == right && other.bottom == bottom;

  @override
  int get hashCode => Object.hash(left, top, right, bottom);

  @override
  String toString() => 'PixelRect($left, $top, $right, $bottom)';
}

/// Maps a rectangle in the upright image ML Kit reports faces in back to the raw camera buffer,
/// which is stored [rotationDegrees] (0/90/180/270, clockwise) away from upright. [rawWidth] and
/// [rawHeight] are the buffer's own size. The result is clamped to the buffer.
PixelRect uprightRectToRaw({
  required double left,
  required double top,
  required double right,
  required double bottom,
  required int rotationDegrees,
  required int rawWidth,
  required int rawHeight,
}) {
  double x0, y0, x1, y1;
  switch (rotationDegrees % 360) {
    case 90:
      // Raw (rx, ry) is shown upright at (rawHeight - ry, rx).
      x0 = top;
      x1 = bottom;
      y0 = rawHeight - right;
      y1 = rawHeight - left;
    case 180:
      x0 = rawWidth - right;
      x1 = rawWidth - left;
      y0 = rawHeight - bottom;
      y1 = rawHeight - top;
    case 270:
      // Raw (rx, ry) is shown upright at (ry, rawWidth - rx).
      x0 = rawWidth - bottom;
      x1 = rawWidth - top;
      y0 = left;
      y1 = right;
    default:
      x0 = left;
      x1 = right;
      y0 = top;
      y1 = bottom;
  }
  int clampTo(double v, int max) => v.round().clamp(0, max);
  return PixelRect(clampTo(x0, rawWidth), clampTo(y0, rawHeight), clampTo(x1, rawWidth), clampTo(y1, rawHeight));
}

/// Mean brightness (0-255) of [region] in a camera buffer, sampling every [step]th pixel each way
/// so it stays cheap on every frame. For a Y (luma) plane [bytesPerPixel] is 1; for iOS BGRA it is
/// 4 and brightness is estimated from the colour. Null when the region is empty or out of range.
double? meanLuma({
  required Uint8List bytes,
  required int rowStride,
  required int bytesPerPixel,
  required PixelRect region,
  int step = 6,
}) {
  var sum = 0.0;
  var count = 0;
  for (var y = region.top; y < region.bottom; y += step) {
    final row = y * rowStride;
    for (var x = region.left; x < region.right; x += step) {
      final i = row + x * bytesPerPixel;
      if (bytesPerPixel == 4) {
        if (i + 2 >= bytes.length) continue;
        // BGRA: Rec. 601 luma.
        sum += 0.114 * bytes[i] + 0.587 * bytes[i + 1] + 0.299 * bytes[i + 2];
      } else {
        if (i >= bytes.length) continue;
        sum += bytes[i];
      }
      count++;
    }
  }
  return count == 0 ? null : sum / count;
}
