import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/features/attendance/domain/face_enrollment_window.dart';
import 'package:hrms_mobile/features/attendance/domain/face_quality.dart';

void main() {
  group('eyesLookOpen', () {
    test('blocks only when both eyes are reported and one looks closed', () {
      expect(eyesLookOpen(0.95, 0.9), isTrue);
      expect(eyesLookOpen(0.05, 0.9), isFalse);
      expect(eyesLookOpen(0.9, 0.1), isFalse);
      expect(eyesLookOpen(0.35, 0.4), isTrue, reason: 'glasses and narrow eyes read lower; still open');
    });

    test('unknown probabilities never block', () {
      expect(eyesLookOpen(null, 0.0), isTrue);
      expect(eyesLookOpen(0.0, null), isTrue);
      expect(eyesLookOpen(null, null), isTrue);
    });
  });

  group('judgeLighting', () {
    test('a well-lit face is fine', () {
      expect(judgeLighting(faceLuma: 130, frameLuma: 120), FaceLighting.ok);
      expect(lightingHint(FaceLighting.ok), isNull);
    });

    test('a dark face asks for more light', () {
      expect(judgeLighting(faceLuma: 40, frameLuma: 45), FaceLighting.tooDark);
      expect(lightingHint(FaceLighting.tooDark), contains('more light'));
    });

    test('a face much darker than a bright background is backlit', () {
      expect(judgeLighting(faceLuma: 80, frameLuma: 170), FaceLighting.backlit);
      expect(lightingHint(FaceLighting.backlit), contains('behind you'));
    });

    test('a bright face against a brighter background is not backlit', () {
      expect(judgeLighting(faceLuma: 140, frameLuma: 210), FaceLighting.ok);
    });
  });

  group('uprightRectToRaw', () {
    // Raw buffer 400 x 300. Upright rectangle given in the upright image's coordinates.
    PixelRect map(int rotation, double l, double t, double r, double b) =>
        uprightRectToRaw(left: l, top: t, right: r, bottom: b, rotationDegrees: rotation, rawWidth: 400, rawHeight: 300);

    test('no rotation keeps the rectangle', () {
      expect(map(0, 10, 20, 110, 220), const PixelRect(10, 20, 110, 220));
    });

    test('180 degrees mirrors both ways', () {
      expect(map(180, 10, 20, 110, 220), const PixelRect(290, 80, 390, 280));
    });

    test('90 degrees: upright is 300 wide and 400 tall', () {
      // Upright top-left corner (0,0) comes from raw bottom-left (0, 300).
      expect(map(90, 0, 0, 30, 40), const PixelRect(0, 270, 40, 300));
    });

    test('270 degrees: upright top-left comes from raw top-right', () {
      expect(map(270, 0, 0, 30, 40), const PixelRect(360, 0, 400, 30));
    });

    test('clamps to the buffer', () {
      expect(map(0, -50, -50, 900, 900), const PixelRect(0, 0, 400, 300));
    });
  });

  group('meanLuma', () {
    test('averages a Y plane region', () {
      // 4 x 2, left half 100, right half 200; row stride 4.
      final bytes = Uint8List.fromList([100, 100, 200, 200, 100, 100, 200, 200]);
      expect(meanLuma(bytes: bytes, rowStride: 4, bytesPerPixel: 1, region: const PixelRect(0, 0, 2, 2), step: 1), 100);
      expect(meanLuma(bytes: bytes, rowStride: 4, bytesPerPixel: 1, region: const PixelRect(0, 0, 4, 2), step: 1), 150);
    });

    test('estimates brightness from BGRA', () {
      final white = Uint8List.fromList([255, 255, 255, 255]);
      expect(meanLuma(bytes: white, rowStride: 4, bytesPerPixel: 4, region: const PixelRect(0, 0, 1, 1), step: 1), closeTo(255, 0.01));
      final blue = Uint8List.fromList([255, 0, 0, 255]);
      expect(meanLuma(bytes: blue, rowStride: 4, bytesPerPixel: 4, region: const PixelRect(0, 0, 1, 1), step: 1), closeTo(29.07, 0.01));
    });

    test('an empty region gives no reading', () {
      expect(meanLuma(bytes: Uint8List(4), rowStride: 2, bytesPerPixel: 1, region: const PixelRect(1, 1, 1, 1)), isNull);
    });
  });

  group('enrollment deadline', () {
    final now = DateTime(2026, 12, 16, 10, 0);

    test('today, tomorrow, or the date', () {
      expect(formatEnrollmentDeadline(DateTime(2026, 12, 16, 17, 30), now: now), 'today at 5:30 pm');
      expect(formatEnrollmentDeadline(DateTime(2026, 12, 17, 9, 5), now: now), 'tomorrow at 9:05 am');
      expect(formatEnrollmentDeadline(DateTime(2026, 12, 18, 0, 0), now: now), 'Fri 18 Dec at 12:00 am');
      expect(formatEnrollmentDeadline(DateTime(2027, 1, 2, 12, 0), now: now), 'Sat 2 Jan at 12:00 pm');
    });

    test('closing soon under six hours', () {
      expect(enrollmentClosingSoon(DateTime(2026, 12, 16, 15, 59), now: now), isTrue);
      expect(enrollmentClosingSoon(DateTime(2026, 12, 16, 16, 1), now: now), isFalse);
    });
  });
}
