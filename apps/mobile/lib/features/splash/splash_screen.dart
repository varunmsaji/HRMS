import 'package:flutter/material.dart';

/// Shown only while [AuthController] is resolving a persisted session; the
/// router's redirect sends the user on to `/login` or the authenticated
/// landing route as soon as that resolves.
class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF0A1330),
      body: SafeArea(
        child: Column(children: [
          Expanded(
            child: Center(
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                Container(
                  width: 80,
                  height: 80,
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(color: const Color(0xFF172036), borderRadius: BorderRadius.circular(16), border: Border.all(color: const Color(0xFF273049))),
                  child: const Image(image: AssetImage('assets/brand/krewoxa-mark-on-dark.png')),
                ),
                const SizedBox(height: 28),
                const Text('Krewoxa HRMS', style: TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w700)),
                const SizedBox(height: 28),
                const SizedBox(width: 24, height: 24, child: CircularProgressIndicator(strokeWidth: 2.5, color: Color(0xFF2563EB), backgroundColor: Color(0xFF273049))),
              ]),
            ),
          ),
          const Padding(padding: EdgeInsets.only(bottom: 32), child: Text('Secure workforce platform', style: TextStyle(color: Color(0xFF94A3B8), fontSize: 14, letterSpacing: 0.4))),
        ]),
      ),
    );
  }
}
