import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';
import 'dart:ui' show Rect;

import 'package:camera/camera.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/features/attendance/domain/face_shot_selection.dart';
import 'package:hrms_mobile/features/attendance/presentation/camera_input_image.dart';
import 'package:image/image.dart' as img;

FaceShot shot(int id, {int? faces = 1, double? width = 300, double? sharp = 10, double? eyes = 0.9, double yaw = 0, int size = 4}) => FaceShot(
      bytes: Uint8List(size)..[0] = id,
      faceCount: faces,
      faceWidthPx: width,
      yaw: yaw,
      pitch: 0,
      leftEyeOpen: eyes,
      rightEyeOpen: eyes,
      sharpness: sharp,
    );

List<int>? ids(List<Uint8List>? photos) => photos?.map((b) => b[0]).toList();

void main() {
  group('pickBestShots', () {
    test('leaves out the blurriest and keeps the order taken', () {
      expect(ids(pickBestShots([shot(1, sharp: 9), shot(2, sharp: 2), shot(3, sharp: 5), shot(4, sharp: 7)], 3)), [1, 3, 4]);
    });

    test('a sharp photo without a face, with closed eyes, turned away or too small loses to a good one', () {
      for (final bad in [shot(1, faces: 0, sharp: 99), shot(1, eyes: 0.05, sharp: 99), shot(1, yaw: 35, sharp: 99), shot(1, width: 120, sharp: 99), shot(1, faces: 2, sharp: 99)]) {
        expect(ids(pickBestShots([bad, shot(2), shot(3), shot(4)], 3)), [2, 3, 4]);
      }
    });

    test('blur, closed eyes or a small face never stop a punch when there is nothing better', () {
      expect(ids(pickBestShots([shot(1, sharp: 0), shot(2, eyes: 0), shot(3, width: 100)], 3)), [1, 2, 3]);
    });

    test('one photo without a face may still be sent; two are not worth sending', () {
      expect(ids(pickBestShots([shot(1), shot(2, faces: 0), shot(3)], 3)), [1, 2, 3]);
      expect(pickBestShots([shot(1), shot(2, faces: 0), shot(3, faces: 0)], 3), isNull);
    });

    test('photos the phone could not check are not held back', () {
      expect(ids(pickBestShots([for (var i = 1; i <= 3; i++) FaceShot(bytes: Uint8List(1)..[0] = i)], 3)), [1, 2, 3]);
    });

    test('a photo over the server limit is never sent', () {
      expect(ids(pickBestShots([shot(1, size: maxShotBytes + 1), shot(2), shot(3), shot(4)], 3)), [2, 3, 4]);
      expect(pickBestShots([shot(1, size: maxShotBytes + 1), shot(2), shot(3)], 3), isNull);
    });

    test('oversized photos are not blamed on the light', () {
      expect(shotsRejectedMessage([for (var i = 0; i < 6; i++) shot(i, size: maxShotBytes + 1)], 3), contains('contact HR'));
      expect(shotsRejectedMessage([for (var i = 0; i < 6; i++) shot(i, faces: 0)], 3), contains('good light'));
    });

    test('works when the server asks for a single photo', () {
      expect(ids(pickBestShots([shot(1, sharp: 1), shot(2, sharp: 3)], 1)), [2]);
      expect(pickBestShots([shot(1, faces: 0)], 1), isNull);
    });
  });

  group('takeShots', () {
    Future<List<FaceShot>?> run(List<FaceShot> camera, {bool Function(int taken)? mayContinue, bool Function(int taken)? cancelled}) {
      var taken = 0;
      return takeShots(
        required: 3,
        gap: Duration.zero,
        shoot: () async => camera[taken++],
        mayContinue: () => mayContinue?.call(taken) ?? true,
        cancelled: () => cancelled?.call(taken) ?? false,
      );
    }

    test('takes one spare when all is well', () async {
      expect(await run([for (var i = 0; i < 9; i++) shot(i)]), hasLength(4));
    });

    test('replaces bad photos, up to the limit', () async {
      expect(await run([shot(0, faces: 0), shot(1, faces: 0), shot(2), shot(3), shot(4), shot(5)]), hasLength(5));
      expect(await run([for (var i = 0; i < 9; i++) shot(i, faces: 0)]), hasLength(3 + maxSpareShots));
    });

    test('takes no spares when the challenge is about to expire', () async {
      expect(await run([for (var i = 0; i < 9; i++) shot(i, faces: 0)], mayContinue: (_) => false), hasLength(3));
      expect(await run([for (var i = 0; i < 9; i++) shot(i, faces: 0)], mayContinue: (taken) => taken < 4), hasLength(4));
    });

    test('stops as soon as the screen is closed', () async {
      expect(await run([for (var i = 0; i < 9; i++) shot(i)], cancelled: (taken) => taken >= 2), isNull);
    });
  });

  group('sharpness', () {
    Uint8List image(int Function(int x, int y) grey) {
      final out = Uint8List(64 * 64 * 4);
      for (var y = 0; y < 64; y++) {
        for (var x = 0; x < 64; x++) {
          final i = (y * 64 + x) * 4;
          out.fillRange(i, i + 3, grey(x, y));
          out[i + 3] = 255;
        }
      }
      return out;
    }

    double? measure(Uint8List px, {int left = 0, int right = 64}) =>
        regionSharpness(px, width: 64, height: 64, left: left, top: 0, right: right, bottom: 64);

    test('hard edges score above soft ones, and a flat area scores zero', () {
      final hard = measure(image((x, y) => (x ~/ 4).isEven ? 0 : 255))!;
      final soft = measure(image((x, y) => x * 4))!;
      expect(hard, greaterThan(soft));
      expect(measure(image((x, y) => 128)), 0);
    });

    test('a face box partly outside the photo is clipped; one fully outside is not measured', () {
      final px = image((x, y) => x);
      expect(measure(px, left: -40, right: 200), isNotNull);
      expect(measure(px, left: 90, right: 200), isNull);
    });

    testWidgets('a photo that cannot be decoded is simply not measured', (tester) async {
      await tester.runAsync(() async {
        expect(await photoSharpness(Uint8List.fromList(utf8.encode('not a photo')), const Rect.fromLTWH(0, 0, 50, 50)), isNull);
      });
    });
  });

  group('sharpness of a real JPEG', () {
    img.Image photo(int width, int height, int Function(int x, int y) grey) {
      final out = img.Image(width: width, height: height);
      for (final p in out) {
        final g = grey(p.x, p.y);
        p.setRgb(g, g, g);
      }
      return out;
    }

    int stripes(int x, int y) => (x ~/ 4).isEven ? 0 : 255;

    test('a sharp photo scores above a blurred one', () async {
      final sharp = photo(160, 120, stripes);
      final blurred = img.gaussianBlur(sharp.clone(), radius: 4);
      const box = Rect.fromLTWH(10, 10, 100, 100);
      final sharpScore = await photoSharpness(img.encodeJpg(sharp), box);
      final blurredScore = await photoSharpness(img.encodeJpg(blurred), box);
      expect(sharpScore, isNotNull);
      expect(blurredScore, isNotNull);
      expect(sharpScore!, greaterThan(blurredScore!));
    });

    test('the face box is read in upright coordinates when the photo is stored rotated', () async {
      // Stored 160x80 with its detail on the left; orientation 6 makes it 80x160 with that at the top.
      final stored = photo(160, 80, (x, y) => x < 80 ? stripes(x, y) : 128)..exif.imageIfd.orientation = 6;
      final bytes = img.encodeJpg(stored);
      final top = await photoSharpness(bytes, const Rect.fromLTWH(4, 4, 70, 66));
      final bottom = await photoSharpness(bytes, const Rect.fromLTWH(4, 90, 70, 66));
      expect(top, isNotNull);
      expect(bottom, isNotNull);
      expect(top!, greaterThan(bottom! + 100));
    });
  });

  test('the camera file is deleted once read, even when reading fails', () async {
    final dir = await Directory.systemTemp.createTemp('face_shot');
    addTearDown(() => dir.delete(recursive: true));
    final file = File('${dir.path}/a.jpg')..writeAsBytesSync([1, 2, 3]);
    expect(await readAndDeleteCapture(XFile(file.path)), [1, 2, 3]);
    expect(file.existsSync(), isFalse);
    await expectLater(readAndDeleteCapture(XFile('${dir.path}/missing.jpg')), throwsA(anything));
  });
}
