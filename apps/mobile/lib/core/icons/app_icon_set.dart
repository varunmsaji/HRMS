import 'package:flutter/widgets.dart';

import 'app_icon.dart';
import 'material_set.dart';

/// Turns a semantic [AppIcon] into a glyph. The registry depends on this interface only, so the
/// library behind it (Material today) can change without touching a screen.
abstract interface class AppIconSet {
  IconData resolve(AppIcon icon, AppIconStyle style);
}

/// The set the app draws with. Const-constructible, so `NavEntry` and other `const` tables keep working.
const AppIconSet appIconSet = MaterialIconSet();

extension AppIconData on AppIcon {
  /// The glyph for this icon, for APIs that still take an [IconData] (`IconBadge`, `StateMessage`).
  IconData data([AppIconStyle style = AppIconStyle.regular]) => appIconSet.resolve(this, style);
}
