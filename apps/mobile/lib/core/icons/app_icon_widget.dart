import 'package:flutter/material.dart';

import 'app_icon.dart';
import 'app_icon_set.dart';

/// Draws an [AppIcon]. With no [label] the icon is decorative and hidden from screen readers (the
/// text next to it already says the same thing). With a [label] it announces that label.
///
/// An icon-only button should not rely on this label: give the `IconButton` a `tooltip`.
class AppIconView extends StatelessWidget {
  const AppIconView(
    this.icon, {
    super.key,
    this.size = AppIconSize.lg,
    this.style = AppIconStyle.regular,
    this.color,
    this.label,
  });

  final AppIcon icon;
  final AppIconSize size;
  final AppIconStyle style;
  final Color? color;

  /// Spoken description. Null means decorative.
  final String? label;

  @override
  Widget build(BuildContext context) {
    final glyph = Icon(icon.data(style), size: size.px, color: color, semanticLabel: label);
    return label == null ? ExcludeSemantics(child: glyph) : glyph;
  }
}
