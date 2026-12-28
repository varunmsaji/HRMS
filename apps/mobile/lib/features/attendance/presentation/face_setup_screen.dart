import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../home/presentation/employee_home_screen.dart' show FaceSetupCard;
import '../data/attendance_repository.dart';

/// "Face Attendance Setup" as its own screen - the destination of the "Face Enrollment Requested"
/// notification. It never trusts the notification: it reads the canonical enrollment status from
/// the server, then offers Start Enrollment (or says to ask HR) through the same [FaceSetupCard] Home uses.
class FaceSetupScreen extends ConsumerStatefulWidget {
  const FaceSetupScreen({super.key});

  @override
  ConsumerState<FaceSetupScreen> createState() => _FaceSetupScreenState();
}

class _FaceSetupScreenState extends ConsumerState<FaceSetupScreen> {
  FaceEnrollmentStatus? _status;
  String? _error;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = _status == null;
      _error = null;
    });
    try {
      final status = await ref.read(attendanceRepositoryProvider).getMyFaceEnrollment();
      if (mounted) setState(() => _status = status);
    } catch (e) {
      if (mounted) setState(() => _error = describeApiError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final status = _status;
    return Scaffold(
      appBar: AppBar(title: const Text('Face Attendance Setup')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(child: Padding(padding: const EdgeInsets.all(24), child: Column(mainAxisSize: MainAxisSize.min, children: [Text(_error!, textAlign: TextAlign.center), const SizedBox(height: 12), OutlinedButton(onPressed: _load, child: const Text('Try again'))])))
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView(padding: const EdgeInsets.all(16), physics: const AlwaysScrollableScrollPhysics(), children: [
                    const _Intro(),
                    const SizedBox(height: 16),
                    if (status != null && status.isEnrolled)
                      const Card(child: Padding(padding: EdgeInsets.all(16), child: Text('Your face is enrolled. You can use face verification when you punch.')))
                    else if (status != null)
                      FaceSetupCard(status: status, onChanged: _load),
                    const SizedBox(height: 16),
                    const _PrivacyNote(),
                  ]),
                ),
    );
  }
}

class _Intro extends StatelessWidget {
  const _Intro();

  static const _steps = [
    (Icons.light_mode_outlined, 'Step 1', 'Good lighting', 'Find a well-lit area and avoid strong backlighting or shadows on your face.'),
    (Icons.visibility_outlined, 'Step 2', 'Look at the camera', 'Remove glasses or hats if needed and keep your eyes directed at the screen.'),
    (Icons.center_focus_strong_outlined, 'Step 3', 'Stay still', 'Hold your phone steady at eye level until the scan completes automatically.'),
  ];

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      const SizedBox(height: 8),
      Container(
        width: 72,
        height: 72,
        decoration: const BoxDecoration(color: Color(0xFFDBEAFE), shape: BoxShape.circle),
        child: const Icon(Icons.face_retouching_natural, size: 36, color: Sp.primary),
      ),
      const SizedBox(height: 16),
      const Text('Quick & secure check-in', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: Sp.ink)),
      const SizedBox(height: 8),
      const Text('Verify your identity in seconds when clocking in. Follow these three quick tips for the best scan.', textAlign: TextAlign.center, style: TextStyle(fontSize: 14, color: Sp.slate500)),
      const SizedBox(height: 16),
      Container(
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: Sp.border)),
        child: Column(children: [
          for (var i = 0; i < _steps.length; i++) ...[
            if (i > 0) const Divider(height: 1, color: Sp.divider),
            Padding(
              padding: const EdgeInsets.all(16),
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Container(width: 40, height: 40, decoration: BoxDecoration(color: const Color(0xFFEFF6FF), borderRadius: BorderRadius.circular(8)), child: Icon(_steps[i].$1, color: Sp.primary, size: 22)),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Container(padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2), decoration: BoxDecoration(color: const Color(0xFFEFF6FF), borderRadius: BorderRadius.circular(4)), child: Text(_steps[i].$2, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: Sp.primary))),
                      const SizedBox(width: 8),
                      Expanded(child: Text(_steps[i].$3, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Sp.ink))),
                    ]),
                    const SizedBox(height: 4),
                    Text(_steps[i].$4, style: const TextStyle(fontSize: 12, color: Sp.slate500)),
                  ]),
                ),
              ]),
            ),
          ],
        ]),
      ),
    ]);
  }
}

class _PrivacyNote extends StatelessWidget {
  const _PrivacyNote();

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: Sp.border)),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Container(width: 36, height: 36, decoration: BoxDecoration(color: const Color(0xFFF1F5F9), borderRadius: BorderRadius.circular(8)), child: const Icon(Icons.lock_outline, size: 20, color: Color(0xFF475569))),
          const SizedBox(width: 12),
          const Expanded(child: Text.rich(TextSpan(children: [TextSpan(text: 'Privacy protected. ', style: TextStyle(fontWeight: FontWeight.w600, color: Sp.ink)), TextSpan(text: 'Your biometric data is encrypted and used exclusively for attendance verification.', style: TextStyle(color: Sp.slate500))]), style: TextStyle(fontSize: 12))),
        ]),
      );
}
