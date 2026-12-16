import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/widgets/ui.dart';
import '../state/auth_controller.dart';
import 'confirm_sign_out.dart';

/// Shown when the person is signed in but their profile could not be loaded (no signal, a slow
/// server). Without the profile the app cannot choose a landing page or theme, so this replaces
/// the empty dashboard the router used to land on (MOB-003). Retry is a button and also runs when
/// the app returns to the foreground; once the profile loads the router moves on by itself.
class ProfileUnavailableScreen extends ConsumerStatefulWidget {
  const ProfileUnavailableScreen({super.key});

  @override
  ConsumerState<ProfileUnavailableScreen> createState() => _ProfileUnavailableScreenState();
}

class _ProfileUnavailableScreenState extends ConsumerState<ProfileUnavailableScreen> with WidgetsBindingObserver {
  bool _busy = false;
  bool _failedAgain = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) _retry();
  }

  Future<void> _retry() async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _failedAgain = false;
    });
    final user = await ref.read(authControllerProvider.notifier).reloadProfile();
    // On success the router leaves this screen; only a failure needs showing.
    if (mounted) {
      setState(() {
        _busy = false;
        _failedAgain = user == null;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: _busy
                  ? const Center(child: CircularProgressIndicator())
                  : StateMessage(
                      icon: Icons.cloud_off_rounded,
                      tone: Tone.warning,
                      title: 'Can\'t reach the server',
                      message: _failedAgain
                          ? 'Still no connection. Check your signal and try again.'
                          : 'You are signed in, but your details did not load. Check your connection and try again.',
                      actionLabel: 'Try again',
                      onAction: _retry,
                    ),
            ),
            Padding(
              padding: const EdgeInsets.only(bottom: 16),
              child: TextButton(
                style: TextButton.styleFrom(minimumSize: const Size(48, 48)),
                onPressed: _busy ? null : () => confirmSignOut(context, ref),
                child: const Text('Sign out'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
