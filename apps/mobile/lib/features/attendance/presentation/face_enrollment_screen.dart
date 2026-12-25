import 'dart:async';
import 'dart:io';
import 'dart:math' as math;

import 'package:camera/camera.dart';
import 'package:flutter/foundation.dart' show kDebugMode, visibleForTesting;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart' show Geolocator;
import 'package:google_mlkit_face_detection/google_mlkit_face_detection.dart';

import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_set.dart';
import '../../../core/api/api_error.dart';
import '../../../core/diagnostics/app_diagnostics.dart';
import '../domain/face_enrollment_errors.dart';
import '../domain/face_enrollment_window.dart';
import '../domain/face_framing.dart';
import '../domain/face_pose_tracker.dart';
import '../domain/face_quality.dart';
import '../data/attendance_repository.dart' show attendanceRepositoryProvider;
import 'camera_input_image.dart';
import '../domain/face_reject_reasons.dart';
import 'face_enrollment_widgets.dart';

enum _Stage { consent, capturing, review, submitting, confirming }

/// Which way a positive ML Kit yaw looks on screen. ML Kit: positive yaw = the face turns toward
/// the right of the unmirrored camera image. The front-camera preview is mirrored (selfie view) on
/// both Android (CameraX) and iOS, so on screen that is toward the left. Verify on a real device
/// if the camera plugin or its preview mirroring changes.
const _screenDxForPositiveYaw = -1;

/// One-time guided face enrollment inside an HR-opened window: tips + consent -> five auto-captured
/// photos (live camera + on-device face detection) -> review (any photo can be retaken on its own)
/// -> submit for HR approval. Pops with `true` once submitted.
class FaceEnrollmentScreen extends ConsumerStatefulWidget {
  const FaceEnrollmentScreen({
    super.key,
    @visibleForTesting this.debugInitialPhotos,
    @visibleForTesting this.confirmPollInterval = const Duration(seconds: 5),
    @visibleForTesting this.confirmTimeout = const Duration(seconds: 150),
  });

  /// Opens straight on the review page with these photos (tests only; no camera).
  final Map<String, Uint8List>? debugInitialPhotos;

  /// When a submit's outcome is unknown, how often the enrollment status is asked for, and for how
  /// long after the submit started (the server's own check takes up to 120 s).
  final Duration confirmPollInterval;
  final Duration confirmTimeout;

  @override
  ConsumerState<FaceEnrollmentScreen> createState() => _FaceEnrollmentScreenState();
}

class _FaceEnrollmentScreenState extends ConsumerState<FaceEnrollmentScreen> with TickerProviderStateMixin, WidgetsBindingObserver {
  static const _troubleAfter = Duration(seconds: 12);
  static const _startOverAfter = Duration(seconds: 30);
  static const _announceDelay = Duration(milliseconds: 700);

  _Stage _stage = _Stage.consent;
  bool _consent = false;

  /// Outside companies that get the photos (see [FaceEnrollmentStatus.photoRecipients]).
  List<String>? _photoRecipients;

  /// The employee can agree only once the page says where the photos really go.
  bool _statusLoaded = false;
  String? _error;
  bool _cameraDenied = false;
  DateTime? _windowExpiresAt;

  /// HR's tip from the last rejection, shown on the start page.
  String? _rejectTip;

  /// Tries left in this enrollment window (server count); null when unknown.
  int? _attemptsRemaining;

  CameraController? _camera;
  CameraDescription? _cameraDescription;

  /// Pose only (cheapest). The front photo uses [_eyesDetector], which also reports whether the
  /// eyes are open; the turned and tilted photos never need that.
  FaceDetector? _detector;
  FaceDetector? _eyesDetector;

  /// False until the camera's first frame arrives: the preview fades in over a placeholder that
  /// already shows the oval, instead of popping in through a black frame.
  bool _previewReady = false;
  FacePoseTracker _tracker = FacePoseTracker();
  final Map<String, Uint8List> _photos = {};
  Map<String, double> _recordedSigns = {};
  bool _processingFrame = false;
  bool _capturing = false;
  bool _paused = false;
  bool _suspended = false;
  String? _hint;
  int _unreadableFrames = 0;
  int _frameCount = 0;
  String? _debugReading;

  /// The hold before the automatic photo, as a ring filling around the oval. It only runs while
  /// the pose stays right; moving away cancels it so the photo is never taken mid-movement.
  late final AnimationController _hold;
  bool _faceDetected = false;
  bool _poseGood = false;
  bool _flash = false;
  String? _captureNotice;
  FacePoseProgress? _progress;
  String? _lightingAdvice;

  /// The capture moment: the photo just taken is shown frozen over the preview ([_frozen]), then
  /// shrinks into its step chip ([_landingAngle]) as [_fly] runs.
  late final AnimationController _fly;
  Uint8List? _frozen;
  String? _landingAngle;
  final _captureAreaKey = GlobalKey();
  final _previewKey = GlobalKey();
  final Map<String, GlobalKey> _chipKeys = {for (final s in facePoseSteps) s.angle: GlobalKey()};

  /// Bumped whenever capture starts or is left, so a capture moment still animating from an
  /// earlier run never advances (or blocks) the new one.
  int _captureRun = 0;

  static const _freezeFor = Duration(milliseconds: 280);
  static const _flyFor = Duration(milliseconds: 560);

  /// After a photo lands, the next instruction is shown this long before the camera starts
  /// reacting again, so the person has time to read it.
  static const _readNextFor = Duration(milliseconds: 900);

  DateTime _stepStartedAt = DateTime.now();
  final Map<String, int> _hintCounts = {};
  bool _showTrouble = false;

  String _announced = '';
  Timer? _announceTimer;

  FaceEnrollmentFailure? _failure;
  String? _lastFailedAngle;
  DateTime? _submitStartedAt;
  Duration _submitElapsed = Duration.zero;
  Timer? _submitTicker;

  bool get _busy => _stage == _Stage.submitting || _stage == _Stage.confirming;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _hold = AnimationController(vsync: this)..addStatusListener(_onHoldStatus);
    _fly = AnimationController(vsync: this, duration: _flyFor);
    final initial = widget.debugInitialPhotos;
    if (initial != null) {
      _photos.addAll(initial);
      _consent = true;
      _stage = _Stage.review;
    }
    _loadWindow();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _hold.dispose();
    _fly.dispose();
    _announceTimer?.cancel();
    _submitTicker?.cancel();
    _stopCamera();
    super.dispose();
  }

  /// The window's deadline for the start page. Best effort: the page works without it.
  Future<void> _loadWindow() async {
    try {
      final status = await ref.read(attendanceRepositoryProvider).getMyFaceEnrollment();
      if (mounted) {
        setState(() {
          _windowExpiresAt = status.windowExpiresAt;
          _attemptsRemaining = status.attemptsRemaining;
          _photoRecipients = status.photoRecipients;
          _rejectTip = status.profileStatus == 'REJECTED' ? faceRejectTip(status.reviewReasonCode) : null;
        });
      }
    } catch (e, s) {
      AppDiagnostics.instance.recordHandled(e, s);
    }
    if (mounted) setState(() => _statusLoaded = true);
  }

  /// What the employee is told, and agrees to, about who receives the photos.
  ({String where, String also, String consent}) _photoDisclosure() {
    const agree = 'I agree to my face being used to verify my attendance';
    final names = _photoRecipients;
    if (names == null) {
      return (
        where: 'Your face photos may be sent to an outside face-checking company, such as Face++ or Microsoft Azure, now and each time you punch in with your face.',
        also: 'Our own system may also check the same photos. HR sees your photos when approving them.',
        consent: '$agree, and to my face photos being sent to an outside face-checking company.',
      );
    }
    if (names.isEmpty) {
      return (
        where: 'Your face photos are checked by our own system, now and each time you punch in with your face. They are not sent to an outside company.',
        also: 'HR sees your photos when approving them.',
        consent: '$agree.',
      );
    }
    final who = names.join(' and ');
    return (
      where: 'Your face photos are sent to $who, ${names.length == 1 ? 'an outside company' : 'outside companies'}, now and each time you punch in with your face, to check that it is you.',
      also: 'Our own system may also check the same photos, to compare the results. HR sees your photos when approving them.',
      consent: '$agree, and to my face photos being sent to $who.',
    );
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.inactive || state == AppLifecycleState.paused) {
      // The camera must be let go in the background; photos taken so far are kept.
      if (_stage == _Stage.capturing && _camera != null && !_suspended) {
        _suspended = true;
        _cancelHold();
        _stopCamera();
      }
    } else if (state == AppLifecycleState.resumed) {
      if (_suspended && _stage == _Stage.capturing) {
        _suspended = false;
        setState(() => _previewReady = false);
        _openCamera();
      } else if (_openedSettings && _cameraDenied && _stage != _Stage.capturing) {
        // Back from the phone's settings: try again in case camera access was allowed.
        _openedSettings = false;
        _beginCapture(retake: _retakeAfterDenial);
      }
    }
  }

  // -------------------------------------------------------------------------------------------
  // Camera
  // -------------------------------------------------------------------------------------------

  String? _retakeAfterDenial;

  /// Set when the person went to the phone's settings to allow the camera, so returning to the
  /// app tries the camera again (and only then: a permission prompt also pauses the app).
  bool _openedSettings = false;

  /// Starts the full five-step run, or retakes just [retake] (keeping the other photos).
  Future<void> _beginCapture({String? retake}) async {
    _cancelHold();
    _endCaptureMoment();
    setState(() {
      _stage = _Stage.capturing;
      _error = null;
      _cameraDenied = false;
      _hint = null;
      _captureNotice = null;
      _faceDetected = false;
      _poseGood = false;
      _progress = null;
      _lightingAdvice = null;
      _paused = false;
      _suspended = false;
      _previewReady = false;
      _frozen = null;
      _landingAngle = null;
      if (retake == null) {
        _photos.clear();
        _recordedSigns = {};
        _lastFailedAngle = null;
        _failure = null;
        _tracker = FacePoseTracker();
      } else {
        _tracker = FacePoseTracker.forRetake(retake, recordedSigns: _recordedSigns);
      }
    });
    _resetStepTimer();
    await _openCamera();
  }

  Future<void> _openCamera() async {
    try {
      final cameras = await availableCameras();
      _cameraDescription = cameras.firstWhere(
        (c) => c.lensDirection == CameraLensDirection.front,
        orElse: () => cameras.first,
      );
      final controller = CameraController(
        _cameraDescription!,
        // 720p keeps each capture well under the server's 5 MB limit with plenty of face detail.
        ResolutionPreset.high,
        enableAudio: false,
        imageFormatGroup: Platform.isAndroid ? ImageFormatGroup.nv21 : ImageFormatGroup.bgra8888,
      );
      await controller.initialize();
      _detector ??= FaceDetector(options: FaceDetectorOptions(performanceMode: FaceDetectorMode.fast, minFaceSize: 0.2));
      // Classification gives the eye-open probabilities; only the front photo needs them.
      _eyesDetector ??= FaceDetector(
        options: FaceDetectorOptions(performanceMode: FaceDetectorMode.fast, minFaceSize: 0.2, enableClassification: true),
      );
      if (!mounted || _stage != _Stage.capturing) {
        await controller.dispose();
        return;
      }
      setState(() => _camera = controller);
      await controller.startImageStream(_onFrame);
    } on CameraException catch (e) {
      final denied = e.code.contains('AccessDenied') || e.code.contains('AccessRestricted');
      _cameraFailed(
        denied ? 'Camera access is off. Allow camera access for this app, then come back here.' : 'Could not start the camera. Please try again.',
        denied: denied,
      );
    } catch (_) {
      _cameraFailed('Could not start the camera. Please try again.');
    }
  }

  Future<void> _stopCamera() async {
    // Detach both synchronously, so a camera reopened while this one is still closing (a quick
    // background/foreground switch) gets fresh ones instead of the ones being closed here.
    final controller = _camera;
    final detectors = [_detector, _eyesDetector];
    _camera = null;
    _detector = null;
    _eyesDetector = null;
    if (controller != null) {
      try {
        if (controller.value.isStreamingImages) await controller.stopImageStream();
      } catch (e, s) {
        // The stream may already have stopped; the controller is disposed either way.
        AppDiagnostics.instance.recordHandled(e, s);
      }
      await controller.dispose();
    }
    for (final d in detectors) {
      await d?.close();
    }
  }

  /// Leaves the camera after a failure: back to the review page when retaking one photo (the
  /// others are kept), otherwise to the start page.
  void _cameraFailed(String message, {bool denied = false}) {
    final retake = _tracker.retakeAngle;
    _cancelHold();
    _endCaptureMoment();
    _stopCamera();
    if (!mounted) return;
    setState(() {
      _stage = retake != null && _photos.length == facePoseSteps.length ? _Stage.review : _Stage.consent;
      _error = message;
      _cameraDenied = denied;
      _retakeAfterDenial = retake;
    });
  }

  /// Leaves the camera without submitting: back to the review page when retaking one photo,
  /// otherwise to the start page.
  void _cancelCapture() {
    final retake = _tracker.retakeAngle;
    _cancelHold();
    _endCaptureMoment();
    _stopCamera();
    if (mounted) setState(() => _stage = retake != null ? _Stage.review : _Stage.consent);
  }

  Future<void> _openSettings() async {
    _openedSettings = true;
    try {
      await Geolocator.openAppSettings();
    } catch (e, s) {
      AppDiagnostics.instance.recordHandled(e, s);
    }
  }

  // -------------------------------------------------------------------------------------------
  // Frames
  // -------------------------------------------------------------------------------------------

  Future<void> _onFrame(CameraImage image) async {
    if (_processingFrame || _capturing || _paused || _tracker.isDone) return;
    if (!_previewReady && mounted) setState(() => _previewReady = true);
    final input = _toInputImage(image);
    final detector = _tracker.current.angle == 'front' ? _eyesDetector : _detector;
    if (input == null || detector == null) {
      // Never silently ignore every frame: after a few, say so instead of "hold still" forever.
      if (++_unreadableFrames == 15 && mounted) {
        setState(() => _hint = "This phone's camera could not be read for automatic photos. Please contact support.");
      }
      return;
    }
    _unreadableFrames = 0;
    _processingFrame = true;
    try {
      final faces = await detector.processImage(input);
      if (_paused || _capturing || !mounted) return;
      final face = faces.length == 1 ? faces.first : null;
      final reading = FacePoseReading(faceCount: faces.length, yaw: face?.headEulerAngleY, pitch: face?.headEulerAngleX);
      // A face that is too small, too big or off to the side is treated like no usable face, so
      // the hold never starts on a badly framed photo.
      final framing = face == null ? null : _judgeFraming(face, input);
      final framingOk = framing == null || framing == FaceFraming.ok;
      // Closed eyes hold back only the front photo (the far eye is unreliable when turned).
      final eyesOk = face == null || _tracker.current.angle != 'front' || eyesLookOpen(face.leftEyeOpenProbability, face.rightEyeOpenProbability);
      // Brightness changes slowly; measuring every few frames keeps the analysis light.
      if (face != null && ++_frameCount % 6 == 0) _lightingAdvice = _measureLighting(image, face, input);
      final wasReady = _poseGood;
      final ready = _tracker.accept(framingOk && eyesOk ? reading : const FacePoseReading(faceCount: 0));
      if (ready) {
        if (!wasReady) HapticFeedback.selectionClick();
        _startHold();
      } else {
        _cancelHold();
      }
      final hint = _tracker.hintFor(reading) ??
          (framing == null ? null : framingHint(framing)) ??
          (eyesOk ? null : 'Keep your eyes open') ??
          (ready ? null : _tracker.poseHint(reading)) ??
          (ready ? null : _lightingAdvice);
      if (hint != null) _hintCounts[hint] = (_hintCounts[hint] ?? 0) + 1;
      final stuck = DateTime.now().difference(_stepStartedAt) >= _troubleAfter;
      final raw = _tracker.progressFor(reading);
      // Rounded so tiny head wobbles do not rebuild the screen; the arc animates between values.
      final progress = raw == null ? null : FacePoseProgress(fraction: (raw.fraction * 40).round() / 40, inBand: raw.inBand);
      final faceDetected = reading.faceCount > 0;
      final clearNotice = _captureNotice != null && faceDetected && !ready;
      final debug = kDebugMode
          ? (reading.yaw == null ? 'faces: ${reading.faceCount}' : 'yaw ${reading.yaw!.toStringAsFixed(0)}°  pitch ${reading.pitch!.toStringAsFixed(0)}°  $framing')
          : null;
      final changed = faceDetected != _faceDetected ||
          ready != _poseGood ||
          progress?.fraction != _progress?.fraction ||
          progress?.inBand != _progress?.inBand ||
          hint != _hint ||
          clearNotice ||
          (stuck && !_showTrouble) ||
          debug != _debugReading;
      // Only rebuild when something on screen changes: the live preview never has to wait.
      if (changed) {
        setState(() {
          _faceDetected = faceDetected;
          _poseGood = ready;
          _progress = progress;
          if (clearNotice) _captureNotice = null;
          _hint = hint;
          if (stuck) _showTrouble = true;
          _debugReading = debug;
        });
        _scheduleAnnouncement();
      }
    } catch (_) {
      // A dropped frame is harmless; the next one is analysed instead.
    } finally {
      _processingFrame = false;
    }
  }

  FaceFraming _judgeFraming(Face face, InputImage input) {
    final metadata = input.metadata!;
    final quarterTurn = metadata.rotation == InputImageRotation.rotation90deg || metadata.rotation == InputImageRotation.rotation270deg;
    final width = quarterTurn ? metadata.size.height : metadata.size.width;
    final height = quarterTurn ? metadata.size.width : metadata.size.height;
    final box = face.boundingBox;
    return judgeFraming(
      centerX: box.center.dx / width,
      centerY: box.center.dy / height,
      heightFraction: box.height / height,
      strict: _tracker.current.angle == 'front',
    );
  }

  /// Advice about the light on the face (never blocks the photo), from the frame's brightness.
  String? _measureLighting(CameraImage image, Face face, InputImage input) {
    if (image.planes.isEmpty) return null;
    final plane = image.planes.first;
    final bytesPerPixel = Platform.isIOS ? 4 : 1;
    final rotation = input.metadata?.rotation.rawValue ?? 0;
    final box = face.boundingBox;
    final faceRect = uprightRectToRaw(
      left: box.left,
      top: box.top,
      right: box.right,
      bottom: box.bottom,
      rotationDegrees: rotation,
      rawWidth: image.width,
      rawHeight: image.height,
    );
    final faceLuma = meanLuma(bytes: plane.bytes, rowStride: plane.bytesPerRow, bytesPerPixel: bytesPerPixel, region: faceRect, step: 4);
    final frameLuma = meanLuma(
      bytes: plane.bytes,
      rowStride: plane.bytesPerRow,
      bytesPerPixel: bytesPerPixel,
      region: PixelRect(0, 0, image.width, image.height),
      step: 12,
    );
    if (faceLuma == null || frameLuma == null) return null;
    return lightingHint(judgeLighting(faceLuma: faceLuma, frameLuma: frameLuma));
  }

  InputImage? _toInputImage(CameraImage image) {
    final camera = _cameraDescription;
    final controller = _camera;
    if (camera == null || controller == null) return null;
    return cameraFrameToInputImage(image, camera, controller);
  }

  // -------------------------------------------------------------------------------------------
  // Hold, capture, trouble
  // -------------------------------------------------------------------------------------------

  void _startHold() {
    if (_hold.isAnimating || _capturing) return;
    // Short for the turned/tilted poses (they are hard to hold), a bit longer for the front shot.
    _hold.duration = Duration(seconds: _tracker.current.angle == 'front' ? 3 : 2);
    _hold.forward(from: 0);
  }

  void _cancelHold() {
    if (_hold.isAnimating || _hold.value > 0) _hold.reset();
  }

  void _onHoldStatus(AnimationStatus status) {
    if (status == AnimationStatus.completed) {
      // The ring stays full ("Hold still…") until the photo has actually been taken.
      unawaited(_captureCurrentStep());
    }
  }

  void _resetStepTimer() {
    _stepStartedAt = DateTime.now();
    _hintCounts.clear();
    _showTrouble = false;
  }

  /// The capture moment: an instant flash and tap, then the photo is held frozen on screen and
  /// shrinks into its step chip. The next instruction appears once it lands and the camera starts
  /// reacting again only after a short pause, so nothing feels rushed. The live preview keeps
  /// running throughout (no stop/restart, which stalls it on Android).
  Future<void> _captureCurrentStep() async {
    final controller = _camera;
    if (controller == null || _capturing) return;
    _capturing = true;
    final run = _captureRun;
    bool current() => mounted && run == _captureRun;
    final angle = _tracker.current.angle;
    final retaking = _tracker.retakeAngle != null;
    try {
      // No feedback until the photo exists: a buzz or flash now would make people relax the pose
      // while the shutter is still open (and the flash would light the photo).
      final bytes = await _takePicture(controller);
      if (!current()) return;
      _photos[angle] = bytes;
      HapticFeedback.mediumImpact();
      _hold.reset();
      setState(() {
        _flash = true;
        _poseGood = false;
        _progress = null;
        _hint = null;
        _frozen = bytes;
        _landingAngle = angle;
        _captureNotice = retaking ? 'Photo retaken' : 'Photo ${_photos.length} of ${facePoseSteps.length} taken';
        if (retaking && _failure?.angle == angle) _failure = null;
      });
      _scheduleAnnouncement();
      await Future<void>.delayed(const Duration(milliseconds: 120));
      if (!current()) return;
      setState(() => _flash = false);
      await Future<void>.delayed(_freezeFor);
      if (!current()) return;
      // Not awaited: a reset animation's future never completes, which would leave this waiting.
      unawaited(_fly.forward(from: 0));
      await Future<void>.delayed(_flyFor);
      if (!current()) return;
      HapticFeedback.lightImpact();
      _tracker.advance();
      _recordedSigns = {..._recordedSigns, ..._tracker.recordedSigns};
      setState(() {
        _frozen = null;
        _landingAngle = null;
      });
      _fly.reset();
      if (_tracker.isDone) {
        await Future<void>.delayed(const Duration(milliseconds: 650));
        if (!current()) return;
        await _stopCamera();
        if (current()) setState(() => _stage = _Stage.review);
        return;
      }
      await Future<void>.delayed(_readNextFor);
      if (!current()) return;
      _resetStepTimer();
      setState(() => _captureNotice = null);
      _scheduleAnnouncement();
      // Only needed if the stream had to be stopped for the photo (see [_takePicture]).
      if (_camera == controller && !controller.value.isStreamingImages) await controller.startImageStream(_onFrame);
    } catch (e, s) {
      AppDiagnostics.instance.recordHandled(e, s);
      if (current()) _cameraFailed('Could not take the photo. Please try again.');
    } finally {
      if (run == _captureRun) _capturing = false;
    }
  }

  /// Abandons a capture moment in progress (the photo already taken is kept).
  void _endCaptureMoment() {
    _captureRun++;
    _capturing = false;
    if (mounted) _fly.reset();
    _flash = false;
    _frozen = null;
    _landingAngle = null;
  }

  /// Takes the photo while frames keep streaming (CameraX on Android and AVFoundation on iOS allow
  /// it), so the preview never stalls. A device that refuses gets the stream stopped and one more try.
  Future<Uint8List> _takePicture(CameraController controller) async {
    try {
      return await readAndDeleteCapture(await controller.takePicture());
    } on CameraException catch (e, s) {
      if (!controller.value.isStreamingImages) rethrow;
      AppDiagnostics.instance.recordHandled(e, s);
      await controller.stopImageStream();
      return await readAndDeleteCapture(await controller.takePicture());
    }
  }

  String? get _mostCommonHint {
    String? best;
    var count = 0;
    _hintCounts.forEach((hint, n) {
      if (n > count) {
        best = hint;
        count = n;
      }
    });
    return best;
  }

  Future<void> _openTroubleSheet() async {
    if (_tracker.isDone) return;
    final step = _tracker.current;
    final offerStartOver = DateTime.now().difference(_stepStartedAt) >= _startOverAfter;
    final retaking = _tracker.retakeAngle != null;
    setState(() => _paused = true);
    _cancelHold();
    final startOver = await showModalBottomSheet<bool>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (_) => FaceTroubleSheet(
        step: step,
        tips: faceStepTips(step.angle, mostCommonHint: _mostCommonHint),
        offerStartOver: offerStartOver,
        startOverLabel: retaking ? 'Back to my photos' : 'Start over',
      ),
    );
    if (!mounted || _stage != _Stage.capturing) return;
    if (startOver == true) {
      if (retaking) {
        _cancelCapture();
      } else {
        await _stopCamera();
        await _beginCapture();
      }
      return;
    }
    setState(() {
      _paused = false;
      _resetStepTimer();
    });
  }

  // -------------------------------------------------------------------------------------------
  // Screen reader announcements
  // -------------------------------------------------------------------------------------------

  /// The status line is a live region; it is only updated once the text has stayed the same for
  /// a moment, so a changing hint is not read out several times a second.
  void _scheduleAnnouncement() {
    final text = _status().text;
    if (text == _announced) {
      _announceTimer?.cancel();
      return;
    }
    _announceTimer?.cancel();
    _announceTimer = Timer(_announceDelay, () {
      if (mounted && _stage == _Stage.capturing && _status().text == text) setState(() => _announced = text);
    });
  }

  // -------------------------------------------------------------------------------------------
  // Submit
  // -------------------------------------------------------------------------------------------

  Future<void> _submit() async {
    setState(() {
      _stage = _Stage.submitting;
      _error = null;
      _failure = null;
      _submitStartedAt = DateTime.now();
      _submitElapsed = Duration.zero;
    });
    _submitTicker?.cancel();
    _submitTicker = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && _submitStartedAt != null) setState(() => _submitElapsed = DateTime.now().difference(_submitStartedAt!));
    });
    try {
      await ref.read(attendanceRepositoryProvider).submitFaceEnrollment(photos: _photos, consentConfirmed: _consent);
      _succeed();
    } catch (error) {
      final failure = describeEnrollmentFailure(error, previousFailedAngle: _lastFailedAngle);
      final remaining = attemptsRemainingFrom(error);
      if (remaining != null) {
        _attemptsRemaining = remaining;
      } else if (error is ApiError && error.code == 'FACE_ENROLLMENT_ATTEMPTS_EXCEEDED') {
        _attemptsRemaining = 0;
      }
      switch (failure.action) {
        case FaceEnrollmentAction.done:
          _succeed();
        case FaceEnrollmentAction.confirmWithServer:
          await _confirmWithServer();
        case FaceEnrollmentAction.retakeAngle:
          _showFailure(failure, failedAngle: failure.angle);
        case FaceEnrollmentAction.retakeAll:
          _showFailure(failure);
        case FaceEnrollmentAction.retry:
        case FaceEnrollmentAction.contactHr:
          _showFailure(failure, failedAngle: _lastFailedAngle);
      }
    }
  }

  /// The submit's outcome is unknown: ask the server for the enrollment status for a while
  /// instead of reporting a failure. Never submits again by itself.
  Future<void> _confirmWithServer() async {
    if (!mounted) return;
    setState(() => _stage = _Stage.confirming);
    // Asks until [FaceEnrollmentScreen.confirmTimeout] after the submit started, and at least
    // three times (a timed-out submit may already have used up that period).
    final started = _submitStartedAt ?? DateTime.now();
    final remaining = started.add(widget.confirmTimeout).difference(DateTime.now());
    final polls = math.max(3, (remaining.inMilliseconds / widget.confirmPollInterval.inMilliseconds).ceil());
    final repo = ref.read(attendanceRepositoryProvider);
    for (var i = 0; i < polls && mounted; i++) {
      await Future<void>.delayed(widget.confirmPollInterval);
      if (!mounted) return;
      try {
        final status = await repo.getMyFaceEnrollment();
        if (status.attemptsRemaining != null) _attemptsRemaining = status.attemptsRemaining;
        switch (judgeConfirmation(status)) {
          case EnrollmentConfirmation.accepted:
            _succeed();
            return;
          case EnrollmentConfirmation.closed:
            _showFailure(closedDuringSubmitFailure);
            return;
          case EnrollmentConfirmation.undecided:
            break;
        }
      } catch (e, s) {
        // No answer this time; ask again.
        AppDiagnostics.instance.recordHandled(e, s);
      }
    }
    if (mounted) _showFailure(unconfirmedSubmitFailure, failedAngle: _lastFailedAngle);
  }

  void _succeed() {
    _submitTicker?.cancel();
    if (mounted) Navigator.of(context).pop(true);
  }

  void _showFailure(FaceEnrollmentFailure failure, {String? failedAngle}) {
    _submitTicker?.cancel();
    if (!mounted) return;
    setState(() {
      _stage = _Stage.review;
      _failure = failure;
      _lastFailedAngle = failedAngle;
    });
  }

  Future<void> _confirmLeaveWhileBusy() async {
    final leave = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Leave this screen?'),
        content: const Text('Your photos are still being checked. If you leave, check the Home screen later to see whether they were received.'),
        actions: [
          TextButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Stay')),
          TextButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('Leave')),
        ],
      ),
    );
    if (leave == true && mounted) {
      _submitTicker?.cancel();
      Navigator.of(context).pop(false);
    }
  }

  // -------------------------------------------------------------------------------------------
  // Build
  // -------------------------------------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    final capturing = _stage == _Stage.capturing;
    return PopScope(
      canPop: !capturing && !_busy,
      onPopInvokedWithResult: (didPop, _) {
        if (didPop) return;
        if (capturing) {
          _cancelCapture();
        } else if (_busy) {
          _confirmLeaveWhileBusy();
        }
      },
      child: Scaffold(
        backgroundColor: capturing ? Colors.black : null,
        appBar: capturing ? null : AppBar(title: const Text('Set up face attendance')),
        body: SafeArea(
          child: switch (_stage) {
            _Stage.consent => _buildConsent(context),
            _Stage.capturing => _buildCapture(context),
            _Stage.review || _Stage.submitting || _Stage.confirming => _buildReview(context),
          },
        ),
      ),
    );
  }

  // -------------------------------------------------------------------------------------------
  // Start page
  // -------------------------------------------------------------------------------------------

  Widget _buildConsent(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final disclosure = _photoDisclosure();
    Widget tip(IconData icon, String text) => Padding(
          padding: const EdgeInsets.symmetric(vertical: 7),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Container(
              width: 36,
              height: 36,
              decoration: BoxDecoration(color: scheme.primaryContainer, shape: BoxShape.circle),
              child: Icon(icon, size: 19, color: scheme.onPrimaryContainer),
            ),
            const SizedBox(width: 12),
            Expanded(child: Padding(padding: const EdgeInsets.only(top: 8), child: Text(text, style: theme.textTheme.bodyMedium))),
          ]),
        );
    final expires = _windowExpiresAt;
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Text('Register your face', style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 6),
        Text(
          'It takes about 30 seconds. Five photos are taken for you, one after another — you only need to follow the on-screen steps.',
          style: theme.textTheme.bodyMedium?.copyWith(color: scheme.onSurfaceVariant),
        ),
        if (expires != null && expires.isAfter(DateTime.now())) ...[
          const SizedBox(height: 12),
          _DeadlineBanner(expiresAt: expires),
        ],
        if (_rejectTip != null) ...[
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: scheme.secondaryContainer, borderRadius: BorderRadius.circular(10)),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Icon(Icons.lightbulb_outline_rounded, size: 18, color: scheme.onSecondaryContainer),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  'Last time HR could not approve your photos. $_rejectTip',
                  style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSecondaryContainer),
                ),
              ),
            ]),
          ),
        ],
        const SizedBox(height: 16),
        const FaceStepsPreview(),
        const SizedBox(height: 16),
        Text('Before you start', style: theme.textTheme.titleSmall),
        tip(Icons.wb_sunny_outlined, 'Stand where there is good, even light on your face — not with a window behind you.'),
        tip(Icons.phone_android, 'Hold the phone at eye level, about an arm\'s length away.'),
        tip(Icons.face_retouching_off, 'Take off sunglasses, a cap or a mask. Make sure only you are in view.'),
        tip(Icons.check_circle_outline, 'You can check every photo and retake any of them before sending. HR then checks your photos before face punching is switched on.'),
        const SizedBox(height: 16),
        Text('Where your photos go', style: theme.textTheme.titleSmall),
        tip(AppIcon.companyProfile.data(), disclosure.where),
        tip(AppIcon.info.data(), disclosure.also),
        const SizedBox(height: 8),
        CheckboxListTile(
          value: _consent,
          onChanged: _statusLoaded ? (v) => setState(() => _consent = v ?? false) : null,
          controlAffinity: ListTileControlAffinity.leading,
          contentPadding: EdgeInsets.zero,
          title: Text(disclosure.consent),
        ),
        if (_error != null) ...[
          const SizedBox(height: 8),
          _ErrorBox(message: _error!, onOpenSettings: _cameraDenied ? _openSettings : null),
        ],
        const SizedBox(height: 16),
        FilledButton.icon(
          onPressed: _consent ? () => _beginCapture() : null,
          icon: const Icon(Icons.camera_front),
          label: const Text('Start'),
        ),
      ],
    );
  }

  // -------------------------------------------------------------------------------------------
  // Capture
  // -------------------------------------------------------------------------------------------

  /// The status line under the instruction: the one thing the person should do (or know) now.
  ({String text, IconData icon, Color color}) _status() {
    if (_captureNotice != null) return (text: _captureNotice!, icon: Icons.check_circle, color: faceGreen);
    if (_poseGood) return (text: 'Hold still…', icon: Icons.timer_outlined, color: faceGreen);
    if (_hint != null) return (text: _hint!, icon: Icons.info_outline, color: faceAmber);
    if (_faceDetected) return (text: 'Looking good — hold still', icon: Icons.face_retouching_natural, color: Colors.white);
    return (text: 'Position your face in the oval', icon: Icons.center_focus_strong_outlined, color: Colors.white);
  }

  /// The arrow for the current step, or null when none should show.
  FaceDirectionCue? _directionCue() {
    if (_tracker.isDone || _capturing || _poseGood || (_progress?.inBand ?? false)) return null;
    final angle = _tracker.current.angle;
    final sign = _tracker.requiredSign;
    if (angle == 'left' || angle == 'right') {
      if (sign == null) return const FaceDirectionCue(either: Axis.horizontal);
      return FaceDirectionCue(dx: (sign * _screenDxForPositiveYaw).round());
    }
    if (angle == 'up' || angle == 'down') {
      if (sign == null) return const FaceDirectionCue(either: Axis.vertical);
      // Positive pitch = looking up = up on screen.
      return FaceDirectionCue(dy: sign > 0 ? -1 : 1);
    }
    return null;
  }

  /// The preview is a mirror image (selfie view) but saved photos are not: on the capture page the
  /// frozen photo and the step chips are flipped alike, so a photo never flips as it lands.
  bool get _mirrorPhotos => _cameraDescription?.lensDirection == CameraLensDirection.front;

  /// Where [key]'s widget sits inside the capture page, for the photo's flight to its chip.
  Rect? _rectInCaptureArea(GlobalKey key) {
    final box = key.currentContext?.findRenderObject() as RenderBox?;
    final area = _captureAreaKey.currentContext?.findRenderObject() as RenderBox?;
    if (box == null || area == null || !box.hasSize || !box.attached) return null;
    // Both corners, so a scaled widget (the current step chip is drawn larger) is measured as drawn.
    return Rect.fromPoints(
      box.localToGlobal(Offset.zero, ancestor: area),
      box.localToGlobal(box.size.bottomRight(Offset.zero), ancestor: area),
    );
  }

  /// The photo just taken: first frozen where the preview is, then shrinking into its step chip.
  Widget _buildFlyingPhoto() {
    final photo = _frozen;
    final angle = _landingAngle;
    if (photo == null || angle == null) return const SizedBox.shrink();
    final mirror = _mirrorPhotos;
    return IgnorePointer(
      child: AnimatedBuilder(
        animation: _fly,
        builder: (context, _) {
          final from = _rectInCaptureArea(_previewKey);
          if (from == null) return const SizedBox.shrink();
          final to = _rectInCaptureArea(_chipKeys[angle]!) ?? from;
          final t = Curves.easeInOutCubic.transform(_fly.value);
          final rect = Rect.lerp(from, to, t)!;
          final radius = 20 + (to.shortestSide / 2 - 20) * t;
          return Stack(children: [
            Positioned.fromRect(
              rect: rect,
              child: DecoratedBox(
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(radius),
                  border: Border.all(color: Color.lerp(Colors.white70, faceGreen, t)!, width: 1.5 + t),
                  boxShadow: [BoxShadow(color: Colors.black.withValues(alpha: 0.45 * (1 - t)), blurRadius: 24, spreadRadius: 2)],
                ),
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(radius),
                  child: Transform.flip(
                    flipX: mirror,
                    child: Image.memory(photo, fit: BoxFit.cover, alignment: Alignment(0, -0.35 * t), gaplessPlayback: true),
                  ),
                ),
              ),
            ),
          ]);
        },
      ),
    );
  }

  Widget _buildCapture(BuildContext context) {
    final controller = _camera;
    final initialized = controller != null && controller.value.isInitialized;
    final step = _tracker.isDone ? null : _tracker.current;
    final retaking = _tracker.retakeAngle != null;
    final stepNumber = _tracker.isDone ? facePoseSteps.length : _tracker.completedSteps + 1;
    final status = _status();
    final portrait = MediaQuery.orientationOf(context) == Orientation.portrait;
    final cue = _directionCue();
    final faceColor = _poseGood || _landingAngle != null ? faceGreen : (_faceDetected ? faceAmber : Colors.white70);
    // Until the camera reports its shape, assume the usual 16:9 so nothing jumps when it starts.
    final aspect = initialized ? (portrait ? 1 / controller.value.aspectRatio : controller.value.aspectRatio) : (portrait ? 9 / 16 : 16 / 9);
    final landed = _landingAngle != null;
    final headline = landed ? 'Got it' : (step?.instruction ?? 'All done');
    final stepLabel = retaking ? 'Retake: ${step?.label ?? ''}' : 'Step $stepNumber of ${facePoseSteps.length}';
    const swap = Duration(milliseconds: 320);
    Widget slideFade(Widget child, Animation<double> animation) => FadeTransition(
          opacity: animation,
          child: SlideTransition(
            position: Tween(begin: const Offset(0, 0.25), end: Offset.zero).animate(CurvedAnimation(parent: animation, curve: Curves.easeOutCubic)),
            child: child,
          ),
        );
    return Stack(
      key: _captureAreaKey,
      children: [
        Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(4, 4, 16, 0),
              child: Row(children: [
                IconButton(onPressed: _cancelCapture, icon: const Icon(Icons.close, color: Colors.white), tooltip: 'Cancel'),
                const Spacer(),
                AnimatedSwitcher(
                  duration: swap,
                  transitionBuilder: (child, a) => FadeTransition(opacity: a, child: child),
                  child: Text(stepLabel, key: ValueKey(stepLabel), style: const TextStyle(color: Colors.white70, fontWeight: FontWeight.w600)),
                ),
              ]),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 0, 24, 10),
              child: Semantics(
                header: true,
                child: AnimatedSwitcher(
                  duration: swap,
                  switchInCurve: Curves.easeOutCubic,
                  switchOutCurve: Curves.easeInCubic,
                  transitionBuilder: slideFade,
                  child: Row(
                    key: ValueKey(headline),
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      if (landed) ...[
                        const Icon(Icons.check_circle_rounded, color: faceGreen, size: 26),
                        const SizedBox(width: 8),
                      ],
                      Flexible(
                        child: Text(
                          headline,
                          style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w700, height: 1.2),
                          textAlign: TextAlign.center,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            Expanded(
              child: Center(
                child: TweenAnimationBuilder<double>(
                  tween: Tween(end: aspect),
                  duration: const Duration(milliseconds: 250),
                  curve: Curves.easeOut,
                  builder: (context, ratio, child) => AspectRatio(aspectRatio: ratio, child: child),
                  // The preview at its real shape (no stretching), so the oval and the face
                  // detector's coordinates line up with what the person sees.
                  child: ClipRRect(
                    key: _previewKey,
                    borderRadius: BorderRadius.circular(20),
                    child: Stack(fit: StackFit.expand, children: [
                      const ColoredBox(color: Color(0xFF1B1E23)),
                      if (initialized)
                        AnimatedOpacity(
                          opacity: _previewReady ? 1 : 0,
                          duration: const Duration(milliseconds: 300),
                          curve: Curves.easeOut,
                          child: CameraPreview(controller),
                        ),
                      // Everything outside the oval is dimmed, so the eye goes to the face. (A plain
                      // tint, not a blur: blurring a live camera feed costs frames on most phones.)
                      IgnorePointer(
                        child: ClipPath(
                          clipper: FaceOutsideOvalClipper(),
                          child: const ColoredBox(color: Color(0x99000000)),
                        ),
                      ),
                      IgnorePointer(
                        child: TweenAnimationBuilder<Color?>(
                          tween: ColorTween(end: faceColor),
                          duration: const Duration(milliseconds: 220),
                          builder: (context, color, _) => TweenAnimationBuilder<double>(
                            // Readings arrive a few times a second; the arc glides between them.
                            tween: Tween(end: _progress?.fraction ?? 0),
                            duration: const Duration(milliseconds: 180),
                            curve: Curves.easeOut,
                            builder: (context, fraction, _) => AnimatedBuilder(
                              animation: _hold,
                              builder: (context, _) => CustomPaint(
                                painter: FaceGuidePainter(
                                  color: color ?? faceColor,
                                  progress: _progress == null ? null : fraction,
                                  progressInBand: _progress?.inBand ?? false,
                                  hold: _hold.value,
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                      if (!_previewReady)
                        const IgnorePointer(
                          child: Align(
                            alignment: Alignment(0, 0.05),
                            child: Column(mainAxisSize: MainAxisSize.min, children: [
                              SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white70)),
                              SizedBox(height: 10),
                              Text('Starting camera…', style: TextStyle(color: Colors.white70, fontWeight: FontWeight.w600)),
                            ]),
                          ),
                        ),
                      Positioned.fill(
                        child: IgnorePointer(
                          child: AnimatedSwitcher(
                            duration: const Duration(milliseconds: 240),
                            transitionBuilder: (child, a) => FadeTransition(opacity: a, child: ScaleTransition(scale: Tween(begin: 0.8, end: 1.0).animate(a), child: child)),
                            child: cue == null || !_previewReady
                                ? const SizedBox.shrink(key: ValueKey('no-cue'))
                                : Align(
                                    key: ValueKey('cue ${cue.dx} ${cue.dy} ${cue.either}'),
                                    alignment: switch (cue) {
                                      FaceDirectionCue(dx: < 0) => const Alignment(-0.92, -0.08),
                                      FaceDirectionCue(dx: > 0) => const Alignment(0.92, -0.08),
                                      FaceDirectionCue(dy: < 0) => const Alignment(0, -0.82),
                                      FaceDirectionCue(dy: > 0) => const Alignment(0, 0.62),
                                      _ => const Alignment(0, -0.82),
                                    },
                                    child: cue,
                                  ),
                          ),
                        ),
                      ),
                      if (_showTrouble && !_poseGood && !_capturing)
                        Align(
                          alignment: const Alignment(0.95, -0.97),
                          child: Padding(
                            padding: const EdgeInsets.all(8),
                            child: ActionChip(
                              onPressed: _openTroubleSheet,
                              avatar: const Icon(Icons.help_outline_rounded, size: 18),
                              label: const Text('Having trouble?'),
                              materialTapTargetSize: MaterialTapTargetSize.padded,
                            ),
                          ),
                        ),
                      if (_previewReady)
                        Align(
                          alignment: const Alignment(0, 0.93),
                          child: Semantics(
                            liveRegion: true,
                            label: _announced,
                            child: ExcludeSemantics(
                              child: AnimatedSwitcher(
                                duration: const Duration(milliseconds: 220),
                                transitionBuilder: (child, a) => FadeTransition(opacity: a, child: child),
                                child: Container(
                                  key: ValueKey(status.text),
                                  margin: const EdgeInsets.symmetric(horizontal: 16),
                                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
                                  decoration: BoxDecoration(color: const Color(0xCC000000), borderRadius: BorderRadius.circular(24)),
                                  child: Row(mainAxisSize: MainAxisSize.min, children: [
                                    Icon(status.icon, size: 18, color: status.color),
                                    const SizedBox(width: 8),
                                    Flexible(child: Text(status.text, style: TextStyle(color: status.color, fontWeight: FontWeight.w600), textAlign: TextAlign.center)),
                                  ]),
                                ),
                              ),
                            ),
                          ),
                        ),
                      IgnorePointer(
                        child: AnimatedOpacity(
                          opacity: _flash ? 0.6 : 0,
                          duration: Duration(milliseconds: _flash ? 90 : 260),
                          child: const ColoredBox(color: Colors.white),
                        ),
                      ),
                    ]),
                  ),
                ),
              ),
            ),
            if (kDebugMode && _debugReading != null) Text(_debugReading!, style: const TextStyle(fontSize: 11, color: Colors.white38)),
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 12, 12, 16),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                children: [
                  for (final s in facePoseSteps)
                    FaceStepChip(
                      step: s,
                      circleKey: _chipKeys[s.angle],
                      mirror: _mirrorPhotos,
                      // The chip a photo is flying to stays "current" until the photo lands in it.
                      active: _landingAngle != null ? _landingAngle == s.angle : step?.angle == s.angle,
                      photo: _landingAngle == s.angle ? null : _photos[s.angle],
                    ),
                ],
              ),
            ),
          ],
        ),
        if (_frozen != null) Positioned.fill(child: _buildFlyingPhoto()),
      ],
    );
  }

  // -------------------------------------------------------------------------------------------
  // Review
  // -------------------------------------------------------------------------------------------

  Widget _buildReview(BuildContext context) {
    final theme = Theme.of(context);
    final busy = _busy;
    final failure = _failure;
    final blocked = failure?.action == FaceEnrollmentAction.contactHr;
    final highlight = failure?.action == FaceEnrollmentAction.retakeAngle ? failure!.angle : null;
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Text('Check your photos', style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 6),
        Text(
          'Make sure your face is clear and well lit in every photo. Tap Retake under any photo that looks wrong.',
          style: theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant),
        ),
        const SizedBox(height: 14),
        FaceEnrollmentReviewGrid(
          photos: _photos,
          highlightAngle: highlight,
          highlightReason: highlight == null ? null : failure!.message,
          onRetake: busy || blocked ? null : (angle) => _beginCapture(retake: angle),
        ),
        if (failure != null && highlight == null) ...[
          const SizedBox(height: 14),
          _ErrorBox(title: failure.title, message: failure.message),
        ],
        if (_error != null) ...[
          const SizedBox(height: 14),
          _ErrorBox(message: _error!, onOpenSettings: _cameraDenied ? _openSettings : null),
        ],
        const SizedBox(height: 20),
        if (busy) ...[
          FaceSubmitProgress(elapsed: _submitElapsed, confirming: _stage == _Stage.confirming),
          const SizedBox(height: 16),
        ],
        if (blocked)
          FilledButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Close'))
        else ...[
          if (_attemptsRemaining != null && !busy) ...[
            _TriesLeft(remaining: _attemptsRemaining!),
            const SizedBox(height: 10),
          ],
          FilledButton(
            onPressed: busy ? null : _submit,
            child: Text(busy ? 'Checking your photos…' : 'Submit for HR approval'),
          ),
          const SizedBox(height: 8),
          OutlinedButton(
            onPressed: busy ? null : () => _beginCapture(),
            child: const Text('Retake all photos'),
          ),
        ],
      ],
    );
  }
}

/// "You have 3 tries left" above Submit; amber at two or fewer.
class _TriesLeft extends StatelessWidget {
  const _TriesLeft({required this.remaining});
  final int remaining;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final low = remaining <= 2;
    final fg = low ? const Color(0xFF7A4B00) : theme.colorScheme.onSurfaceVariant;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: low ? const Color(0xFFFFF4D6) : theme.colorScheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(10),
      ),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(low ? Icons.warning_amber_rounded : Icons.info_outline, size: 18, color: fg),
        const SizedBox(width: 8),
        Expanded(
          child: Text.rich(
            TextSpan(children: [
              TextSpan(text: formatTriesLeft(remaining), style: const TextStyle(fontWeight: FontWeight.w700)),
              const TextSpan(text: '. A submit that is turned down uses one; after that HR has to open enrollment again.'),
            ]),
            style: theme.textTheme.bodySmall?.copyWith(color: fg),
          ),
        ),
      ]),
    );
  }
}

/// "Open until …" on the start page; amber when little time is left.
class _DeadlineBanner extends StatelessWidget {
  const _DeadlineBanner({required this.expiresAt});
  final DateTime expiresAt;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final soon = enrollmentClosingSoon(expiresAt);
    final bg = soon ? const Color(0xFFFFF4D6) : theme.colorScheme.surfaceContainerHighest;
    final fg = soon ? const Color(0xFF7A4B00) : theme.colorScheme.onSurfaceVariant;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(10)),
      child: Row(children: [
        Icon(soon ? Icons.schedule_rounded : Icons.event_available_outlined, size: 18, color: fg),
        const SizedBox(width: 8),
        Expanded(
          child: Text(
            soon ? 'Closes soon — open until ${formatEnrollmentDeadline(expiresAt)}' : 'Open until ${formatEnrollmentDeadline(expiresAt)}',
            style: theme.textTheme.bodyMedium?.copyWith(color: fg, fontWeight: FontWeight.w600),
          ),
        ),
      ]),
    );
  }
}

class _ErrorBox extends StatelessWidget {
  const _ErrorBox({required this.message, this.title, this.onOpenSettings});
  final String message;
  final String? title;
  final VoidCallback? onOpenSettings;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final fg = theme.colorScheme.onErrorContainer;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: theme.colorScheme.errorContainer, borderRadius: BorderRadius.circular(10)),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(Icons.error_outline, color: fg),
        const SizedBox(width: 10),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            if (title != null) Text(title!, style: TextStyle(color: fg, fontWeight: FontWeight.w700)),
            Text(message, style: TextStyle(color: fg)),
            if (onOpenSettings != null) ...[
              const SizedBox(height: 6),
              OutlinedButton.icon(
                onPressed: onOpenSettings,
                icon: const Icon(Icons.settings_outlined, size: 18),
                label: const Text('Open settings'),
              ),
            ],
          ]),
        ),
      ]),
    );
  }
}
