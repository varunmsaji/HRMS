import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../../core/theme/app_theme.dart' show AppRadii;

/// Shared chrome for every public/unauthenticated screen (login, register,
/// forgot/reset password, verify email, accept invite): a navy brand header
/// with a rounded form sheet over it — the common native sign-in layout. Same
/// content as `apps/web/src/components/layout/auth-layout.tsx`, laid out for phones.
class AuthScaffold extends StatelessWidget {
  const AuthScaffold({
    super.key,
    required this.title,
    this.description,
    required this.child,
    this.footer,
  });

  final String title;
  final String? description;
  final Widget child;
  final Widget? footer;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.dark.copyWith(statusBarColor: Colors.transparent),
      child: Scaffold(
        backgroundColor: Colors.white,
        body: SafeArea(
          child: CustomScrollView(
            keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
            slivers: [
              SliverFillRemaining(
                hasScrollBody: false,
                child: Align(
                  alignment: Alignment.topCenter,
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 440),
                    child: Padding(
                      padding: const EdgeInsets.fromLTRB(24, 32, 24, 16),
                      child: Theme(
                        data: _authFormTheme(theme),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            const _BrandHeader(),
                            const SizedBox(height: 28),
                            Text(title, textAlign: TextAlign.center, style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w700, color: Color(0xFF0F172A), height: 32 / 24)),
                            if (description != null) ...[
                              const SizedBox(height: 6),
                              Text(description!, textAlign: TextAlign.center, style: TextStyle(fontSize: 14, color: scheme.onSurfaceVariant)),
                            ],
                            const SizedBox(height: 28),
                            child,
                            if (footer != null) ...[
                              const SizedBox(height: 24),
                              DefaultTextStyle(
                                style: theme.textTheme.bodyLarge!.copyWith(color: scheme.onSurfaceVariant),
                                textAlign: TextAlign.center,
                                child: footer!,
                              ),
                            ],
                            const Spacer(),
                            const SizedBox(height: 32),
                            const _TrustFooter(),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Larger touch targets for the auth forms than the dense in-app theme:
/// 52px inputs and buttons, softer corners.
ThemeData _authFormTheme(ThemeData base) {
  final scheme = base.colorScheme;
  final radius = BorderRadius.circular(AppRadii.xl);
  OutlineInputBorder border(Color color, [double width = 1]) =>
      OutlineInputBorder(borderRadius: radius, borderSide: BorderSide(color: color, width: width));
  const buttonSize = Size.fromHeight(52);
  final buttonShape = RoundedRectangleBorder(borderRadius: radius);
  final buttonText = base.textTheme.bodyLarge?.copyWith(fontSize: 15, fontWeight: FontWeight.w600);
  return base.copyWith(
    inputDecorationTheme: base.inputDecorationTheme.copyWith(
      fillColor: scheme.surfaceContainerLowest,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
      prefixIconColor: scheme.onSurfaceVariant,
      suffixIconColor: scheme.onSurfaceVariant,
      border: border(scheme.outline),
      enabledBorder: border(scheme.outline),
      disabledBorder: border(scheme.outline.withValues(alpha: 0.5)),
      focusedBorder: border(scheme.primary, 2),
      errorBorder: border(scheme.error),
      focusedErrorBorder: border(scheme.error, 2),
      hintStyle: base.textTheme.bodyLarge?.copyWith(color: scheme.onSurfaceVariant.withValues(alpha: 0.7), fontSize: 15),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        backgroundColor: scheme.primary,
        foregroundColor: scheme.onPrimary,
        disabledBackgroundColor: scheme.primary.withValues(alpha: 0.5),
        disabledForegroundColor: scheme.onPrimary,
        minimumSize: buttonSize,
        elevation: 0,
        shape: buttonShape,
        textStyle: buttonText,
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: scheme.onSurface,
        minimumSize: buttonSize,
        side: BorderSide(color: scheme.outline),
        shape: buttonShape,
        textStyle: buttonText,
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: scheme.primary,
        textStyle: base.textTheme.bodyLarge?.copyWith(fontWeight: FontWeight.w600),
      ),
    ),
  );
}

class _BrandHeader extends StatelessWidget {
  const _BrandHeader();

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      Container(
        width: 56,
        height: 56,
        padding: const EdgeInsets.all(10),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(12), border: Border.all(color: const Color(0xFFDBEAFE))),
        child: const Image(image: AssetImage('assets/brand/krewoxa-mark.png')),
      ),
      const SizedBox(height: 10),
      const Text('Krewoxa', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: Color(0xFF0F172A))),
    ]);
  }
}

class _TrustFooter extends StatelessWidget {
  const _TrustFooter();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final muted = theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant);
    return Column(
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.verified_user_outlined, size: 14, color: theme.colorScheme.onSurfaceVariant),
            const SizedBox(width: 6),
            Flexible(child: Text('Protected by enterprise grade 256-bit encryption', style: muted)),
          ],
        ),
        const SizedBox(height: 4),
        Text('© ${DateTime.now().year} Krewoxa. All rights reserved.', style: muted, textAlign: TextAlign.center),
      ],
    );
  }
}
