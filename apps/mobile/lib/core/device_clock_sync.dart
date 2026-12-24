import 'package:flutter/widgets.dart';

import 'time.dart';

/// Puts the device's 12/24-hour setting where `core/time.dart` can read it, so every clock time in
/// the app is written the way the phone is set up. Place it once, above every screen (in the app's
/// `builder`). It only copies a boolean; it never changes a time zone or an instant.
///
/// Screens already on show pick a changed setting up the next time they rebuild; the setting is
/// rarely changed while the app is open, so they are not forced to.
class DeviceClockSync extends StatelessWidget {
  const DeviceClockSync({super.key, required this.child});
  final Widget child;

  @override
  Widget build(BuildContext context) {
    deviceUses24HourClock = MediaQuery.alwaysUse24HourFormatOf(context);
    return child;
  }
}
