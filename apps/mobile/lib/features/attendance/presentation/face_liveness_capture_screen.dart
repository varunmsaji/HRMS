import 'dart:async';
import 'dart:io';
import 'dart:math' show Random;

import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:go_router/go_router.dart';
import 'package:google_mlkit_face_detection/google_mlkit_face_detection.dart';

import '../data/attendance_repository.dart' show FaceLivenessSession;
import '../domain/active_liveness.dart';
import '../domain/face_liveness_capture.dart';
import '../domain/face_shot_selection.dart';
import 'active_liveness_panel.dart';
import 'camera_input_image.dart';
import '../../../core/diagnostics/app_diagnostics.dart';

/// Captures the frames for one server-issued liveness challenge: live camera + on-device
/// quality gating (one face, close, facing the camera, eyes open), then [FaceLivenessSession
/// .framesRequired] photos in quick succession, plus a few spares so that a blurred or missed one
/// can be left out ([takeShots]). Pops with a [FaceCaptureOutcome].
///
/// Frames live in memory only (each camera temp file is deleted as soon as it is read) and are
/// handed straight to the caller. No liveness decision is made here — the server makes it.
class FaceLivenessCaptureScreen extends StatefulWidget {
  const FaceLivenessCaptureScreen({super.key, required this.session, this.liveness = const ActiveLivenessConfig(), this.random, this.shiftText});

  /// Today's scheduled shift ("Shift 09:00 – 18:00"), shown under the camera when known.
  final String? shiftText;

  final FaceLivenessSession session;

  /// When [ActiveLivenessConfig.enabled], a randomized on-device challenge must be completed
  /// before any frame is captured. Disabled = the original quality-gate-only behaviour.
  final ActiveLivenessConfig liveness;

  /// Test seam; production uses a secure random per attempt.
  final Random? random;

  @override
  State<FaceLivenessCaptureScreen> createState() => _FaceLivenessCaptureScreenState();
}

class _FaceLivenessCaptureScreenState extends State<FaceLivenessCaptureScreen> with WidgetsBindingObserver {
  CameraController? _camera;
  CameraDescription? _cameraDescription;
  FaceDetector? _detector;
  final FaceCaptureGate _gate = FaceCaptureGate();
  Timer? _expiryTimer;
  Timer? _livenessTimer;
  ActiveLivenessEngine? _engine;
  bool _processingFrame = false;
  bool _capturing = false;
  bool _finished = false;
  FaceCaptureHint _hint = FaceCaptureHint.noFace;

  /// The gap between consecutive shots, so the frames are distinct moments.
  static const _frameGap = Duration(milliseconds: 200);

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    if (widget.liveness.enabled) {
      _engine = ActiveLivenessEngine(config: widget.liveness, random: widget.random)..start();
      _livenessTimer = Timer.periodic(const Duration(milliseconds: 250), (_) {
        final engine = _engine;
        if (engine == null || _finished) return;
        final before = engine.state;
        engine.checkTimeout(DateTime.now());
        if (engine.state != before && mounted) setState(() {});
      });
    }
    _expiryTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!challengeStillUsable(widget.session.expiresAt, DateTime.now())) _finish(const FaceCaptureExpired());
    });
    _start();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _expiryTimer?.cancel();
    _livenessTimer?.cancel();
    _engine?.cancel(); // destroys the sequence and any progress; late frames are ignored
    _stopCamera();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    // Leaving the app mid-capture (call, app switch) abandons this attempt; a new one gets a
    // fresh challenge. Not `inactive`, and not before the camera runs: the system camera
    // permission prompt itself makes the app inactive.
    if (state == AppLifecycleState.paused && _camera != null) {
      _finish(const FaceCaptureFailed('The camera was interrupted. Please try again.'));
    }
  }

  Future<void> _start() async {
    try {
      final cameras = await availableCameras();
      if (cameras.isEmpty) {
        _finish(const FaceCaptureFailed('No camera is available on this device.'));
        return;
      }
      _cameraDescription = cameras.firstWhere(
        (c) => c.lensDirection == CameraLensDirection.front,
        orElse: () => cameras.first,
      );
      // `high` is 720p, as for face setup: at the smallest face the gate accepts, 480p left it
      // under the 150 pixels Face++ needs. A photo over the server's 1 MB limit is never sent.
      final controller = CameraController(
        _cameraDescription!,
        ResolutionPreset.high,
        enableAudio: false,
        imageFormatGroup: Platform.isAndroid ? ImageFormatGroup.nv21 : ImageFormatGroup.bgra8888,
      );
      await controller.initialize();
      _detector ??= FaceDetector(
        options: FaceDetectorOptions(performanceMode: FaceDetectorMode.fast, enableClassification: true, minFaceSize: 0.2),
      );
      if (!mounted || _finished) {
        await controller.dispose();
        return;
      }
      setState(() => _camera = controller);
      await controller.startImageStream(_onFrame);
      _engine?.cameraReady(DateTime.now());
      if (mounted) setState(() {});
    } on CameraException catch (e) {
      _finish(e.code.contains('AccessDenied') || e.code.contains('Restricted')
          ? const FaceCapturePermissionDenied()
          : const FaceCaptureFailed('Could not start the camera. Please try again.'));
    } catch (_) {
      _finish(const FaceCaptureFailed('Face attendance is not supported on this device.'));
    }
  }

  Future<void> _stopCamera() async {
    final controller = _camera;
    _camera = null;
    if (controller != null) {
      try {
        if (controller.value.isStreamingImages) await controller.stopImageStream();
      } catch (e, s) { AppDiagnostics.instance.recordHandled(e, s); }
      await controller.dispose();
    }
    await _detector?.close();
    _detector = null;
  }

  void _finish(FaceCaptureOutcome outcome) {
    if (_finished) return;
    _finished = true;
    _expiryTimer?.cancel();
    _livenessTimer?.cancel();
    _stopCamera();
    if (mounted) Navigator.of(context).pop(outcome);
  }

  Future<void> _onFrame(CameraImage image) async {
    if (_processingFrame || _capturing || _finished) return;
    final engine = _engine;
    // Backpressure: one frame in flight at a time, and none at all once the attempt has ended.
    if (engine != null && !engine.passed && !engine.consumesFrames) return;
    final session = engine?.sessionId ?? 0;
    final camera = _cameraDescription;
    final controller = _camera;
    final detector = _detector;
    if (camera == null || controller == null || detector == null) return;
    final input = cameraFrameToInputImage(image, camera, controller);
    if (input == null) return;
    _processingFrame = true;
    try {
      final faces = await detector.processImage(input);
      if (_finished) return;
      final face = faces.length == 1 ? faces.first : null;
      final reading = FaceFrameReading(
        faceCount: faces.length,
        faceWidthFraction: face == null ? null : face.boundingBox.width / uprightWidth(input),
        yaw: face?.headEulerAngleY,
        pitch: face?.headEulerAngleX,
        leftEyeOpen: face?.leftEyeOpenProbability,
        rightEyeOpen: face?.rightEyeOpenProbability,
      );
      if (engine != null && !engine.passed) {
        // Challenge stage. The session id was read before the await, so a result that belongs
        // to an earlier attempt is ignored by the engine.
        final before = (engine.state, engine.hint, engine.challengeIndex);
        engine.accept(reading, DateTime.now(), forSession: session);
        if (mounted && before != (engine.state, engine.hint, engine.challengeIndex)) setState(() {});
        return;
      }
      final hint = _gate.accept(reading);
      if (mounted && hint != _hint) setState(() => _hint = hint);
      if (_gate.ready) await _captureFrames();
    } catch (_) {
      // A dropped frame is harmless; the next one is analysed instead.
    } finally {
      _processingFrame = false;
    }
  }

  Future<void> _captureFrames() async {
    final controller = _camera;
    if (controller == null || _capturing) return;
    // Never capture for a punch unless the required challenge was completed in this session.
    if (_engine != null && !_engine!.passed) return;
    _capturing = true;
    final frames = <Uint8List>[];
    try {
      await controller.stopImageStream();
      final shots = await takeShots(
        required: widget.session.framesRequired,
        gap: _frameGap,
        shoot: () async => _checkedShot(await controller.takePicture()),
        mayContinue: () => challengeStillUsable(widget.session.expiresAt, DateTime.now()),
        cancelled: () => _finished,
      );
      if (shots == null) return;
      final best = pickBestShots(shots, widget.session.framesRequired);
      if (best == null) {
        _finish(FaceCaptureFailed(shotsRejectedMessage(shots, widget.session.framesRequired)));
        return;
      }
      frames.addAll(best);
      HapticFeedback.mediumImpact();
      if (!challengeStillUsable(widget.session.expiresAt, DateTime.now(), margin: const Duration(seconds: 5))) {
        frames.clear();
        _finish(const FaceCaptureExpired());
        return;
      }
      if (_engine != null && !_engine!.passed) {
        frames.clear();
        _finish(const FaceCaptureFailed('Face verification could not be completed. Please try again.'));
        return;
      }
      _finish(FaceCaptureFrames(frames, activeLivenessPassed: _engine?.passed ?? false));
    } catch (_) {
      frames.clear();
      _finish(const FaceCaptureFailed('Could not take the photos. Please try again.'));
    }
  }

  /// Checks one photo on the phone, then reads it and deletes the camera's file. A check that
  /// fails leaves the photo unchecked, never rejected.
  Future<FaceShot> _checkedShot(XFile file) async {
    List<Face>? faces;
    try {
      faces = await _detector?.processImage(InputImage.fromFilePath(file.path));
    } catch (_) {
      faces = null;
    }
    final bytes = await readAndDeleteCapture(file);
    final face = faces?.length == 1 ? faces!.first : null;
    return FaceShot(
      bytes: bytes,
      faceCount: faces?.length,
      faceWidthPx: face?.boundingBox.width,
      yaw: face?.headEulerAngleY,
      pitch: face?.headEulerAngleX,
      leftEyeOpen: face?.leftEyeOpenProbability,
      rightEyeOpen: face?.rightEyeOpenProbability,
      sharpness: face == null ? null : await photoSharpness(bytes, face.boundingBox),
    );
  }

  void _retryLiveness() {
    final engine = _engine;
    if (engine == null || _finished) return;
    // A new session with a new random sequence; nothing from the failed attempt survives.
    if (engine.retry()) {
      _gate.accept(const FaceFrameReading(faceCount: 0)); // reset the quality streak
      engine.cameraReady(DateTime.now());
    }
    if (mounted) setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final controller = _camera;
    final engine = _engine;
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.session.direction == 'IN' ? 'Face punch in' : 'Face punch out'),
        leading: IconButton(
          icon: const Icon(Icons.close),
          tooltip: 'Cancel',
          onPressed: () => _finish(const FaceCaptureCancelled()),
        ),
      ),
      body: SafeArea(
        child: Column(children: [
          ConstrainedBox(
            // Large text on a small screen scrolls here instead of squeezing out the camera.
            constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.42),
            child: SingleChildScrollView(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(20, 16, 20, 8),
                child: Column(children: [
              Text(
                'Hold the phone yourself and look straight at the camera.',
                style: Theme.of(context).textTheme.titleMedium,
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 4),
              if (engine != null && !engine.passed)
                ActiveLivenessPanel(
                  state: engine.state,
                  hint: engine.hint,
                  challenge: engine.currentChallenge,
                  challengeIndex: engine.challengeIndex,
                  challengeCount: engine.challengeCount,
                  attemptsExhausted: engine.attemptsExhausted,
                  onRetry: _retryLiveness,
                  onClose: () => _finish(engine.attemptsExhausted
                      ? const FaceCaptureFailed('Liveness verification could not be completed. Please try again later.')
                      : const FaceCaptureCancelled()),
                )
              else
                Semantics(
                  liveRegion: true,
                  child: Text(
                    faceCaptureHintText(_hint),
                    style: TextStyle(color: scheme.onSurfaceVariant),
                    textAlign: TextAlign.center,
                  ),
                ),
            ]),
          ),
            ),
          ),
          Expanded(
            child: Center(
              child: controller == null || !controller.value.isInitialized
                  ? const CircularProgressIndicator()
                  : LayoutBuilder(builder: (context, box) {
                      final side = (box.biggest.shortestSide.isFinite ? box.biggest.shortestSide : 280.0).clamp(160.0, 300.0);
                      final preview = controller.value.previewSize;
                      return Container(
                        width: side,
                        height: side,
                        padding: const EdgeInsets.all(6),
                        decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: const Color(0xFF2563EB), width: 3)),
                        child: ClipOval(
                          child: FittedBox(
                            fit: BoxFit.cover,
                            child: SizedBox(
                              width: preview == null ? side : preview.height,
                              height: preview == null ? side : preview.width,
                              child: CameraPreview(controller),
                            ),
                          ),
                        ),
                      );
                    }),
            ),
          ),
          if (widget.shiftText != null)
            Container(
              margin: const EdgeInsets.fromLTRB(16, 8, 16, 0),
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: const Color(0xFFE2E8F0))),
              child: Row(children: [
                const Icon(Icons.schedule_rounded, size: 18, color: Color(0xFF64748B)),
                const SizedBox(width: 10),
                Expanded(child: Text(widget.shiftText!, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF0F172A)))),
              ]),
            ),
          if (engine != null && engine.passed)
            Container(
              margin: const EdgeInsets.fromLTRB(16, 8, 16, 0),
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              decoration: BoxDecoration(color: const Color(0xFFF0FDF4), borderRadius: BorderRadius.circular(8), border: Border.all(color: const Color(0xFFBBF7D0))),
              child: const Row(children: [
                Icon(Icons.verified_user_outlined, size: 18, color: Color(0xFF16A34A)),
                SizedBox(width: 10),
                Expanded(child: Text('Face verified. Checking location next.', style: TextStyle(fontSize: 14, color: Color(0xFF166534)))),
              ]),
            ),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
            child: OutlinedButton(
              style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(48), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8))),
              onPressed: () {
                final router = GoRouter.maybeOf(context);
                _finish(const FaceCaptureCancelled());
                router?.push('/app/regularizations');
              },
              child: const Text('Trouble? Use manual request'),
            ),
          ),
          const Padding(
            padding: EdgeInsets.all(16),
            child: Text(
              'Photos are taken automatically and are not saved on your phone.',
              textAlign: TextAlign.center,
            ),
          ),
        ]),
      ),
    );
  }
}
