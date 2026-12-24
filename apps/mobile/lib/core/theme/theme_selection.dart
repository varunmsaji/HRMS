import 'package:flutter/material.dart';

import '../auth/auth_types.dart';
import 'app_theme.dart';

/// The `MaterialApp` theme arguments for a session. Every session (employee, administrator,
/// no employee record, and the pre-authentication screens) gets the Stitch light theme.
({ThemeData theme, ThemeData darkTheme, ThemeMode themeMode}) themeSelectionFor(UserProfile? user) =>
    (theme: AppTheme.employee, darkTheme: AppTheme.dark, themeMode: ThemeMode.light);
