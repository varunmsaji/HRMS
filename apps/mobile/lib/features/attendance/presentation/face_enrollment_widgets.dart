import 'dart:math' as math;

import 'package:flutter/foundation.dart' show Uint8List;
import 'package:flutter/material.dart';

import '../domain/face_framing.dart';
import '../domain/face_pose_tracker.dart';

/// Pieces of the face enrollment screen that need no camera, so they can be widget-tested.

const faceGreen = Color(0xFF34D399);
const faceAmber = Color(0xFFFBBF24);

IconData faceStepIcon(String angle) => switch (angle) {
      'front' => Icons.face_rounded,
      'left' || 'right' => Icons.swap_horiz_rounded,
      'up' => Icons.arrow_upward_rounded,
      _ => Icons.arrow_downward_rounded,
    };

// ---------------------------------------------------------------------------------------------
// Review
// ---------------------------------------------------------------------------------------------

/// The five photos on the review page, each with its own Retake button. [highlightAngle] is the
/// photo the server turned down: outlined in red with [highlightReason] under it.
class FaceEnrollmentReviewGrid extends StatelessWidget {
  const FaceEnrollmentReviewGrid({
    super.key,
    required this.photos,
    this.highlightAngle,
    this.highlightReason,
    this.onRetake,
  });

  final Map<String, Uint8List> photos;
  final String? highlightAngle;
  final String? highlightReason;

  /// Null disables every Retake button (for example while submitting).
  final ValueChanged<String>? onRetake;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final error = theme.colorScheme.error;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      GridView.count(
        crossAxisCount: 3,
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        mainAxisSpacing: 6,
        crossAxisSpacing: 10,
        childAspectRatio: 0.6,
        children: [
          for (final step in facePoseSteps)
            if (photos[step.angle] != null)
              _ReviewTile(
                key: ValueKey('face-review-${step.angle}'),
                step: step,
                photo: photos[step.angle]!,
                highlighted: step.angle == highlightAngle,
                errorColor: error,
                onRetake: onRetake == null ? null : () => onRetake!(step.angle),
              ),
        ],
      ),
      if (highlightAngle != null && highlightReason != null) ...[
        const SizedBox(height: 4),
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Icon(Icons.error_outline, size: 18, color: error),
          const SizedBox(width: 6),
          Expanded(child: Text(highlightReason!, style: theme.textTheme.bodySmall?.copyWith(color: error))),
        ]),
      ],
    ]);
  }
}

class _ReviewTile extends StatelessWidget {
  const _ReviewTile({super.key, required this.step, required this.photo, required this.highlighted, required this.errorColor, this.onRetake});

  final FacePoseStep step;
  final Uint8List photo;
  final bool highlighted;
  final Color errorColor;
  final VoidCallback? onRetake;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(children: [
      Expanded(
        child: Container(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(12),
            border: highlighted ? Border.all(color: errorColor, width: 3) : null,
          ),
          padding: highlighted ? const EdgeInsets.all(2) : EdgeInsets.zero,
          child: ClipRRect(
            borderRadius: BorderRadius.circular(10),
            child: SizedBox.expand(
              child: Semantics(
                container: true,
                image: true,
                label: '${step.label} photo${highlighted ? ', needs to be retaken' : ''}',
                child: Image.memory(photo, fit: BoxFit.cover, gaplessPlayback: true),
              ),
            ),
          ),
        ),
      ),
      const SizedBox(height: 2),
      Text(step.label, style: theme.textTheme.labelMedium?.copyWith(color: highlighted ? errorColor : null, fontWeight: highlighted ? FontWeight.w700 : null)),
      Semantics(
        container: true,
        button: true,
        label: 'Retake ${step.label} photo',
        excludeSemantics: true,
        child: TextButton.icon(
          onPressed: onRetake,
          style: TextButton.styleFrom(
            minimumSize: const Size(48, 40),
            padding: const EdgeInsets.symmetric(horizontal: 6),
            foregroundColor: highlighted ? errorColor : null,
            visualDensity: VisualDensity.compact,
          ),
          icon: const Icon(Icons.refresh_rounded, size: 16),
          label: const Text('Retake'),
        ),
      ),
    ]);
  }
}

// ---------------------------------------------------------------------------------------------
// Start page
// ---------------------------------------------------------------------------------------------

/// The five steps in a row, so people know what is coming before they start.
class FaceStepsPreview extends StatelessWidget {
  const FaceStepsPreview({super.key});

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Semantics(
      label: 'Five photos: front, one side, the other side, up and down.',
      excludeSemantics: true,
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          for (var i = 0; i < facePoseSteps.length; i++)
            Expanded(
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                Container(
                  width: 40,
                  height: 40,
                  decoration: BoxDecoration(color: scheme.secondaryContainer, shape: BoxShape.circle),
                  child: Icon(faceStepIcon(facePoseSteps[i].angle), size: 20, color: scheme.onSecondaryContainer),
                ),
                const SizedBox(height: 4),
                Text('${i + 1}. ${facePoseSteps[i].label}', style: Theme.of(context).textTheme.labelSmall, textAlign: TextAlign.center),
              ]),
            ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------------------------
// Capture overlay
// ---------------------------------------------------------------------------------------------

/// One of the five steps along the bottom: the photo itself once taken (so it is obvious it
/// worked), a highlighted icon for the step in progress, a dim icon for the rest.
class FaceStepChip extends StatelessWidget {
  const FaceStepChip({super.key, required this.step, required this.active, this.photo, this.circleKey, this.mirror = false});

  final FacePoseStep step;
  final bool active;
  final Uint8List? photo;

  /// On the circle itself (not the label), so a photo can fly exactly into it.
  final Key? circleKey;

  /// Show the photo as a mirror image, matching a mirrored camera preview.
  final bool mirror;

  @override
  Widget build(BuildContext context) {
    final done = !active && photo != null;
    const ease = Curves.easeOutCubic;
    const duration = Duration(milliseconds: 280);
    return SizedBox(
      width: 58,
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        AnimatedScale(
          scale: active ? 1.1 : 1,
          duration: duration,
          curve: ease,
          child: Stack(clipBehavior: Clip.none, children: [
            AnimatedContainer(
              key: circleKey,
              duration: duration,
              curve: ease,
              width: 48,
              height: 48,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: active ? Colors.white : Colors.white10,
                border: Border.all(color: done ? faceGreen : (active ? Colors.white : Colors.white24), width: active || done ? 2.5 : 1),
              ),
              clipBehavior: Clip.antiAlias,
              // No cross-fade here: the photo must be in place the moment the flying copy lands.
              child: done
                  ? Transform.flip(
                      flipX: mirror,
                      child: Image.memory(photo!, fit: BoxFit.cover, width: 48, height: 48, alignment: const Alignment(0, -0.35), gaplessPlayback: true),
                    )
                  : Icon(faceStepIcon(step.angle), color: active ? Colors.black87 : Colors.white38, size: 24),
            ),
            if (done)
              Positioned(
                right: -3,
                bottom: -3,
                // Pops in when the photo lands.
                child: TweenAnimationBuilder<double>(
                  tween: Tween(begin: 0, end: 1),
                  duration: const Duration(milliseconds: 420),
                  curve: Curves.easeOutBack,
                  builder: (context, v, child) => Transform.scale(scale: v, child: child),
                  child: const CircleAvatar(radius: 9, backgroundColor: faceGreen, child: Icon(Icons.check, size: 13, color: Colors.black)),
                ),
              ),
          ]),
        ),
        const SizedBox(height: 5),
        AnimatedDefaultTextStyle(
          duration: duration,
          style: TextStyle(fontSize: 11, color: active || done ? Colors.white : Colors.white38, fontWeight: active ? FontWeight.w700 : FontWeight.w500),
          child: Text(step.label),
        ),
      ]),
    );
  }
}

/// The fixed face oval, centred and slightly above the middle so the head sits naturally in it.
/// Keep in step with `faceGuideCenterY` in `domain/face_framing.dart`.
Rect faceGuideOval(Size size) => Rect.fromCenter(
      center: Offset(size.width * faceGuideCenterX, size.height * faceGuideCenterY),
      width: size.width * 0.70,
      height: size.height * 0.52,
    );

/// Everything except the face oval (used to blur the background).
class FaceOutsideOvalClipper extends CustomClipper<Path> {
  @override
  Path getClip(Size size) => Path.combine(
        PathOperation.difference,
        Path()..addRect(Offset.zero & size),
        Path()..addOval(faceGuideOval(size)),
      );

  @override
  bool shouldReclip(covariant CustomClipper<Path> oldClipper) => false;
}

/// The oval face guide, with two optional rings drawn on it from the top, clockwise:
/// [progress] (thin) shows how far a turn or tilt has gone toward the angle that counts;
/// [hold] (thick, green) fills while the pose is held before the automatic photo.
class FaceGuidePainter extends CustomPainter {
  FaceGuidePainter({required this.color, this.progress, this.progressInBand = false, this.hold = 0});

  final Color color;
  final double? progress;
  final bool progressInBand;
  final double hold;

  static const _start = -math.pi / 2;

  @override
  void paint(Canvas canvas, Size size) {
    final oval = faceGuideOval(size);
    canvas.drawOval(oval, Paint()..color = color..style = PaintingStyle.stroke..strokeWidth = 4);
    if (hold > 0) {
      canvas.drawArc(
        oval,
        _start,
        2 * math.pi * hold.clamp(0.0, 1.0),
        false,
        Paint()..color = faceGreen..style = PaintingStyle.stroke..strokeWidth = 9..strokeCap = StrokeCap.round,
      );
    } else if (progress != null && progress! > 0) {
      canvas.drawArc(
        oval.inflate(9),
        _start,
        2 * math.pi * progress!.clamp(0.0, 1.0),
        false,
        Paint()..color = progressInBand ? faceGreen : faceAmber..style = PaintingStyle.stroke..strokeWidth = 5..strokeCap = StrokeCap.round,
      );
    }
  }

  @override
  bool shouldRepaint(FaceGuidePainter old) =>
      old.color != color || old.progress != progress || old.progressInBand != progressInBand || old.hold != hold;
}

/// Which way to move, as an arrow beside the oval. [dx]/[dy] are -1, 0 or 1 on screen; both 0
/// with [either] set shows a two-way arrow ("either side").
class FaceDirectionCue extends StatefulWidget {
  const FaceDirectionCue({super.key, this.dx = 0, this.dy = 0, this.either});

  final int dx;
  final int dy;

  /// Axis.horizontal / Axis.vertical for "either way" on that axis.
  final Axis? either;

  @override
  State<FaceDirectionCue> createState() => _FaceDirectionCueState();
}

class _FaceDirectionCueState extends State<FaceDirectionCue> with SingleTickerProviderStateMixin {
  late final AnimationController _bounce = AnimationController(vsync: this, duration: const Duration(milliseconds: 700))..repeat(reverse: true);

  @override
  void dispose() {
    _bounce.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final IconData icon;
    if (widget.dx < 0) {
      icon = Icons.keyboard_double_arrow_left_rounded;
    } else if (widget.dx > 0) {
      icon = Icons.keyboard_double_arrow_right_rounded;
    } else if (widget.dy < 0) {
      icon = Icons.keyboard_double_arrow_up_rounded;
    } else if (widget.dy > 0) {
      icon = Icons.keyboard_double_arrow_down_rounded;
    } else if (widget.either == Axis.vertical) {
      icon = Icons.swap_vert_rounded;
    } else {
      icon = Icons.swap_horiz_rounded;
    }
    return ExcludeSemantics(
      child: AnimatedBuilder(
        animation: _bounce,
        builder: (context, child) {
          final t = Curves.easeInOut.transform(_bounce.value) * 8;
          return Transform.translate(offset: Offset(widget.dx * t, widget.dy * t), child: child);
        },
        child: Container(
          padding: const EdgeInsets.all(6),
          decoration: const BoxDecoration(color: Color(0x99000000), shape: BoxShape.circle),
          child: Icon(icon, color: Colors.white, size: 34),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------------------------
// Having trouble?
// ---------------------------------------------------------------------------------------------

/// Tips for one step, most useful first. [mostCommonHint] is the hint shown most during this
/// step (what the person keeps getting wrong), if any.
List<String> faceStepTips(String angle, {String? mostCommonHint}) {
  final tips = switch (angle) {
    'front' => const [
        'Hold the phone at eye level, about an arm\'s length away.',
        'Look into the camera lens, not at the screen.',
        'Face a window or lamp so your face is evenly lit.',
      ],
    'left' || 'right' => const [
        'Turn your head slowly, only about a quarter of the way — like glancing at someone beside you.',
        'Keep your chin level while you turn.',
        'Keep your face inside the oval and follow the arrow.',
      ],
    _ => const [
        'Tilt your chin a little, like a slow nod.',
        'Keep looking forward, not to the side.',
        'Keep your face inside the oval and follow the arrow.',
      ],
  };
  return [if (mostCommonHint != null) 'Most often: $mostCommonHint.', ...tips];
}

/// The "Having trouble?" sheet. Pops `true` when the person chooses to start over.
class FaceTroubleSheet extends StatelessWidget {
  const FaceTroubleSheet({super.key, required this.step, required this.tips, required this.offerStartOver, required this.startOverLabel});

  final FacePoseStep step;
  final List<String> tips;
  final bool offerStartOver;
  final String startOverLabel;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 4, 20, 16),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [
            _StepMotion(angle: step.angle),
            const SizedBox(width: 14),
            Expanded(child: Text('Tips for "${step.label}"', style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700))),
          ]),
          const SizedBox(height: 4),
          Text(step.instruction, style: theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
          const SizedBox(height: 10),
          for (final tip in tips)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 4),
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Padding(padding: EdgeInsets.only(top: 2), child: Icon(Icons.lightbulb_outline_rounded, size: 18)),
                const SizedBox(width: 8),
                Expanded(child: Text(tip, style: theme.textTheme.bodyMedium)),
              ]),
            ),
          const SizedBox(height: 14),
          FilledButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Keep trying')),
          if (offerStartOver) ...[
            const SizedBox(height: 8),
            OutlinedButton(onPressed: () => Navigator.of(context).pop(true), child: Text(startOverLabel)),
          ],
        ]),
      ),
    );
  }
}

/// A small looping picture of the movement for a step: a face that turns side to side or nods.
class _StepMotion extends StatefulWidget {
  const _StepMotion({required this.angle});
  final String angle;

  @override
  State<_StepMotion> createState() => _StepMotionState();
}

class _StepMotionState extends State<_StepMotion> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400))..repeat(reverse: true);

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final turn = widget.angle == 'left' || widget.angle == 'right';
    final tilt = widget.angle == 'up' || widget.angle == 'down';
    return ExcludeSemantics(
      child: Container(
        width: 52,
        height: 52,
        decoration: BoxDecoration(color: scheme.primaryContainer, shape: BoxShape.circle),
        child: AnimatedBuilder(
          animation: _c,
          builder: (context, child) {
            final v = Curves.easeInOut.transform(_c.value) * 2 - 1; // -1..1
            return Transform(
              alignment: Alignment.center,
              transform: Matrix4.identity()
                ..setEntry(3, 2, 0.002)
                ..rotateY(turn ? v * 0.55 : 0)
                ..rotateX(tilt ? v * 0.45 : 0),
              child: child,
            );
          },
          child: Icon(Icons.face_rounded, size: 32, color: scheme.onPrimaryContainer),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------------------------
// Submitting
// ---------------------------------------------------------------------------------------------

/// The step shown while the photos are being checked. Timed, not real progress (the server
/// reports none), so no percentage is shown.
String faceSubmitStageText(Duration elapsed, {required bool confirming}) {
  if (confirming) return 'Still checking your photos…';
  if (elapsed < const Duration(seconds: 4)) return 'Uploading photos…';
  if (elapsed < const Duration(seconds: 40)) return "Checking it's you in every photo…";
  return 'Saving for HR review…';
}

class FaceSubmitProgress extends StatelessWidget {
  const FaceSubmitProgress({super.key, required this.elapsed, required this.confirming});

  final Duration elapsed;
  final bool confirming;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Semantics(
      liveRegion: true,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        const LinearProgressIndicator(),
        const SizedBox(height: 12),
        Text(faceSubmitStageText(elapsed, confirming: confirming), style: theme.textTheme.titleSmall),
        const SizedBox(height: 4),
        Text(
          'This can take up to 2 minutes. Keep this screen open.',
          style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
        ),
      ]),
    );
  }
}
