import 'package:flutter/material.dart';

import 'app_icon.dart';
import 'app_icon_set.dart';

/// Draws an [AppIcon]. With no [label] the icon is decorative and hidden from screen readers (the
/// text next to it already says the same thing). With a [label] it announces that label.
///
/// With no [size] the icon takes the size of the surrounding [IconTheme] (a button, list tile, input
/// decoration or `IconTheme` ancestor), exactly like a bare `Icon`. Pass a [size] only to override it.
///
/// An icon-only button should not rely on this label: give the `IconButton` a `tooltip`.
class AppIconView extends StatelessWidget {
  const AppIconView(
    this.icon, {
    super.key,
    this.size,
    this.style = AppIconStyle.regular,
    this.color,
    this.label,
  });

  final AppIcon icon;
  /// Null inherits the ambient icon size (the theme's, 24 dp by default).
  final AppIconSize? size;
  final AppIconStyle style;
  final Color? color;

  /// Spoken description. Null means decorative.
  final String? label;

  @override
  Widget build(BuildContext context) {
    final glyph = Icon(icon.data(style), size: size?.px, color: color, semanticLabel: label);
    return label == null ? ExcludeSemantics(child: glyph) : glyph;
  }
}
