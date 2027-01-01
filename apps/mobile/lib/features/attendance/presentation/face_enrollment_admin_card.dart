import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/time.dart';
import '../../auth/state/auth_controller.dart';
import '../data/attendance_repository.dart';
import '../../../core/widgets/ui.dart';
import '../domain/face_reject_reasons.dart';

/// HR side of face enrollment — mirrors `apps/web/src/components/attendance/face-enrollment-card.tsx`:
/// open a one-time self-enrollment window (the employee captures their face in the app), then
/// approve or reject what they submitted, or revoke an enrolled profile. Shown only to callers
/// holding `ATTENDANCE.FACE_ENROLLMENT_MANAGE`; the server still enforces scope.
/// The captures HR reviews, in the order they are taken. Only enrollments submitted when five
/// photos were taken have the last two; for the rest the API answers 404 and they are skipped.
const _reviewAngles = [
  (angle: 'front', label: 'Straight on'),
  (angle: 'left', label: 'Turned left'),
  (angle: 'right', label: 'Turned right'),
  (angle: 'up', label: 'Looking up'),
  (angle: 'down', label: 'Looking down'),
];

typedef _ReviewPhoto = ({String label, Uint8List bytes});

class FaceEnrollmentAdminCard extends ConsumerStatefulWidget {
  const FaceEnrollmentAdminCard({super.key, required this.employeeId, required this.employeeLabel});

  final String employeeId;
  final String employeeLabel;

  @override
  ConsumerState<FaceEnrollmentAdminCard> createState() => _FaceEnrollmentAdminCardState();
}

class _FaceEnrollmentAdminCardState extends ConsumerState<FaceEnrollmentAdminCard> {
  bool _loading = true;
  bool _busy = false;
  String? _loadError;
  Map<String, dynamic>? _profile;
  Map<String, dynamic>? _window;

  /// The employee used every try: their window is no use to them, so HR is offered a new one.
  bool _outOfTries = false;
  /// Null while loading, or when any photo failed to load ([_photoError]).
  List<_ReviewPhoto>? _reviewPhotos;
  String? _photoError;

  /// The photo already on the employee's record, to compare with; null when there is none.
  Uint8List? _referencePhoto;

  AttendanceRepository get _repo => ref.read(attendanceRepositoryProvider);
  String get _tz => ref.read(authControllerProvider).user?.companyTimezone ?? 'Asia/Kolkata';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _loadError = null;
      _reviewPhotos = null;
      _photoError = null;
      _referencePhoto = null;
    });
    try {
      final status = await _repo.getFaceProfileStatus(widget.employeeId);
      final profile = status['profile'] as Map<String, dynamic>?;
      final window = status['open_window'] as Map<String, dynamic>?;
      if (mounted) {
        setState(() {
          _profile = profile;
          _outOfTries = window != null && status['attempts_remaining'] == 0;
          _window = _outOfTries ? null : window;
        });
      }
      if (profile?['status'] == 'PENDING_APPROVAL' && profile?['has_review_photo'] == true) {
        final reference = _loadReferencePhoto();
        try {
          final photos = await Future.wait(_reviewAngles.map((a) async {
            try {
              final file = await _repo.downloadFaceReviewPhoto(widget.employeeId, angle: a.angle);
              return (label: a.label, bytes: Uint8List.fromList(file.bytes));
            } on ApiError catch (e) {
              // Only a turned angle the server says does not exist is skipped. Any other failure
              // hides a photo HR has to see, so approving stays off until all of them load.
              if (a.angle != 'front' && e.status == 404) return null;
              rethrow;
            }
          }));
          if (mounted) setState(() => _reviewPhotos = photos.whereType<_ReviewPhoto>().toList());
        } catch (e) {
          if (mounted) setState(() => _photoError = e is ApiError ? describeApiError(e) : 'Something went wrong.');
        }
        final bytes = await reference;
        if (mounted) setState(() => _referencePhoto = bytes);
      }
    } catch (e) {
      if (mounted) setState(() => _loadError = e is ApiError ? describeApiError(e) : 'Something went wrong.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  /// Only a help: nothing on the record, or no permission to see documents, shows nothing.
  Future<Uint8List?> _loadReferencePhoto() async {
    try {
      return Uint8List.fromList((await _repo.downloadEmployeePhoto(widget.employeeId)).bytes);
    } catch (_) {
      return null;
    }
  }

  Future<bool> _act(Future<void> Function() run, String success, String failure) async {
    setState(() => _busy = true);
    try {
      await run();
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(success)));
      if (mounted) await _load();
      return true;
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('$failure ${e is ApiError ? describeApiError(e) : ''}'.trim())));
      if (mounted) await _load(); // the screen may be out of date: show what the server has now
      return false;
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _reject() async {
    final note = TextEditingController();
    String? reason;
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Reject face enrollment?'),
        content: StatefulBuilder(
          builder: (ctx, setInner) => SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('The submitted face is deleted from the verification service. You can open enrollment again for ${widget.employeeLabel} afterwards.'),
              const SizedBox(height: 12),
              Text('What was wrong? (optional — the employee gets a matching tip)', style: Theme.of(ctx).textTheme.labelLarge),
              const SizedBox(height: 6),
              Wrap(spacing: 6, runSpacing: 6, children: [
                for (final r in faceRejectReasons)
                  ChoiceChip(
                    label: Text(r.label),
                    selected: reason == r.code,
                    onSelected: (on) => setInner(() => reason = on ? r.code : null),
                  ),
              ]),
              const SizedBox(height: 12),
              TextField(controller: note, maxLength: 500, maxLines: 3, decoration: const InputDecoration(labelText: 'Note (shown to the employee, optional)')),
            ]),
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: const Text('Cancel')),
          FilledButton(style: FilledButton.styleFrom(backgroundColor: Theme.of(ctx).colorScheme.error), onPressed: () => Navigator.of(ctx).pop(true), child: const Text('Reject')),
        ],
      ),
    );
    if (ok == true) {
      await _act(() => _repo.rejectFaceProfile(widget.employeeId, note: note.text.trim(), reasonCode: reason), 'Face profile rejected.', 'Could not reject.');
    }
  }

  Future<void> _revoke() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Revoke face profile?'),
        content: Text('${widget.employeeLabel} will no longer be able to punch with their face until they enrol again. The face record is deleted from the verification service.'),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: const Text('Cancel')),
          FilledButton(style: FilledButton.styleFrom(backgroundColor: Theme.of(ctx).colorScheme.error), onPressed: () => Navigator.of(ctx).pop(true), child: const Text('Revoke')),
        ],
      ),
    );
    if (ok == true) await _act(() => _repo.revokeFaceProfile(widget.employeeId), 'Face profile revoked.', 'Could not revoke.');
  }

  /// Three photos per row; tap one to see it full size.
  Widget _reviewGrid(BuildContext context, List<_ReviewPhoto> photos) {
    final scheme = Theme.of(context).colorScheme;
    return LayoutBuilder(builder: (context, constraints) {
      const spacing = 8.0;
      final width = (constraints.maxWidth - spacing * 2) / 3;
      return Wrap(
        spacing: spacing,
        runSpacing: spacing,
        children: [
          for (final photo in photos)
            SizedBox(
              width: width,
              child: Semantics(
                button: true,
                label: identical(photo.bytes, _referencePhoto)
                    ? "Photo on ${widget.employeeLabel}'s record"
                    : 'Face submitted for ${widget.employeeLabel}, ${photo.label.toLowerCase()}',
                child: InkWell(
                  borderRadius: BorderRadius.circular(8),
                  onTap: () => _showPhoto(photo),
                  child: Column(children: [
                    ClipRRect(
                      borderRadius: BorderRadius.circular(8),
                      child: AspectRatio(
                        aspectRatio: 3 / 4,
                        child: Image.memory(photo.bytes, fit: BoxFit.cover, gaplessPlayback: true),
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(photo.label, style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant)),
                  ]),
                ),
              ),
            ),
        ],
      );
    });
  }

  void _showPhoto(_ReviewPhoto photo) {
    showDialog<void>(
      context: context,
      builder: (ctx) => Dialog(
        clipBehavior: Clip.antiAlias,
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Flexible(child: InteractiveViewer(child: Image.memory(photo.bytes, fit: BoxFit.contain))),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 8, 8),
            child: Row(children: [
              Expanded(child: Text(photo.label, style: Theme.of(ctx).textTheme.titleSmall)),
              TextButton(onPressed: () => Navigator.of(ctx).pop(), child: const Text('Close')),
            ]),
          ),
        ]),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final profile = _profile;
    final pending = profile?['status'] == 'PENDING_APPROVAL';
    String badge;
    Color badgeColor;
    String description;
    List<Widget> actions;
    String? at(String key) => profile?[key] as String?;

    if (profile?['status'] == 'ENROLLED') {
      badge = 'Enrolled';
      badgeColor = Colors.green;
      description = 'Approved ${formatDateTime(at('reviewed_at') ?? at('enrolled_at'), _tz)}';
      actions = [OutlinedButton(onPressed: _busy ? null : _revoke, child: const Text('Revoke'))];
    } else if (pending) {
      badge = 'Awaiting approval';
      badgeColor = Colors.orange;
      description = 'Submitted ${formatDateTime(at('enrolled_at'), _tz)} from the mobile app. Check that this is ${widget.employeeLabel} before approving.';
      actions = [
        OutlinedButton(onPressed: _busy ? null : _reject, child: const Text('Reject')),
        FilledButton(onPressed: _busy || (_reviewPhotos?.isEmpty ?? true) ? null : () => _act(() => _repo.approveFaceProfile(widget.employeeId), 'Face profile approved.', 'Could not approve.'), child: const Text('Approve')),
      ];
    } else if (_window != null) {
      badge = 'Enrollment open';
      badgeColor = Colors.blue;
      description = '${widget.employeeLabel} can set up face attendance in the mobile app until ${formatDateTime(_window!['expires_at'] as String?, _tz)}. The link closes once they finish.';
      actions = [OutlinedButton(onPressed: _busy ? null : () => _act(() => _repo.cancelFaceEnrollmentWindow(widget.employeeId), 'Face enrollment cancelled.', 'Could not cancel.'), child: const Text('Cancel enrollment'))];
    } else {
      if (_outOfTries) {
        badge = 'No tries left';
        badgeColor = Colors.orange;
        description = '${widget.employeeLabel} has used every try for this enrollment. Open it again to give them more.';
      } else if (profile?['status'] == 'REJECTED') {
        badge = 'Rejected';
        badgeColor = scheme.error;
        final reasonLabel = faceRejectReasonFor(at('review_reason_code'))?.label;
        description = 'Rejected ${formatDateTime(at('reviewed_at'), _tz)}. Open enrollment again to let them retry.'
            '${reasonLabel != null ? ' Reason: $reasonLabel.' : ''}'
            '${at('review_note') != null ? ' ${reasonLabel != null ? 'Note' : 'Reason'}: ${at('review_note')}' : ''}';
      } else if (profile?['status'] == 'REVOKED') {
        badge = 'Revoked';
        badgeColor = Colors.orange;
        description = 'Revoked ${formatDateTime(at('revoked_at'), _tz)}. The face record was deleted from the verification service.';
      } else {
        badge = 'Not enrolled';
        badgeColor = scheme.onSurfaceVariant;
        description = 'Open a one-time enrollment so ${widget.employeeLabel} can register their face from the mobile app.';
      }
      actions = [FilledButton(onPressed: _busy ? null : () => _act(() => _repo.openFaceEnrollmentWindow(widget.employeeId), 'Face enrollment opened.', 'Could not open face enrollment.'), child: const Text('Open face enrollment'))];
    }

    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: AppCard(
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          const IconBadge(icon: Icons.face_retouching_natural, size: 34),
          const SizedBox(width: 10),
          Expanded(
            child: Wrap(spacing: 8, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
              Text('Face attendance', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
              if (!_loading && _loadError == null)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                  decoration: BoxDecoration(color: badgeColor.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(20)),
                  child: Text(badge, style: TextStyle(color: badgeColor, fontSize: 11, fontWeight: FontWeight.w600)),
                ),
            ]),
          ),
        ]),
        const SizedBox(height: 6),
        Text(_loading ? 'Loading…' : (_loadError ?? description), style: TextStyle(color: scheme.onSurfaceVariant)),
        if (!_loading && _loadError == null && pending) ...[
          const SizedBox(height: 8),
          if (profile?['has_review_photo'] != true)
            Text('There are no photos to check, so this cannot be approved. Reject it and ask ${widget.employeeLabel} to enroll again.', style: TextStyle(color: scheme.onSurfaceVariant))
          else if (_photoError != null) ...[
            Text('The submitted photos could not be loaded, so this cannot be approved yet. $_photoError', style: TextStyle(color: scheme.onSurfaceVariant)),
            TextButton(onPressed: _busy ? null : _load, child: const Text('Try again')),
          ] else if (_reviewPhotos == null)
            Text('Loading submitted photos…', style: TextStyle(color: scheme.onSurfaceVariant))
          else
            _reviewGrid(context, [
              if (_referencePhoto != null) (label: 'On their record (compare)', bytes: _referencePhoto!),
              ..._reviewPhotos!,
            ]),
        ],
        if (!_loading && _loadError == null) ...[
          const SizedBox(height: 10),
          Wrap(spacing: 8, runSpacing: 8, children: actions),
        ],
      ]),
      ),
    );
  }
}
