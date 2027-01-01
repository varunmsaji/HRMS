import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/auth/auth_types.dart';
import '../../core/auth/surface.dart';
import '../../core/nav/nav_entries.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/employee_tokens.dart';
import '../../core/widgets/employee/layout.dart';
import '../../core/widgets/ui.dart';
import '../auth/presentation/confirm_sign_out.dart';
import '../auth/state/auth_controller.dart';

/// The More menu: who is signed in, then everything outside the bottom nav as grouped lists, the
/// company configuration folded away, and Sign out last.
class SettingsHubScreen extends ConsumerStatefulWidget {
  const SettingsHubScreen({super.key});

  @override
  ConsumerState<SettingsHubScreen> createState() => _SettingsHubScreenState();
}

class _SettingsHubScreenState extends ConsumerState<SettingsHubScreen> {
  String _query = '';

  /// Configuration screens are folded under one "Company setup" row until opened, so the daily
  /// tools are what the menu shows first (audit MOB-UX-009). Search always looks in all of them.
  bool _setupOpen = false;

  Future<void> _confirmSignOut() => confirmSignOut(context, ref);

  @override
  Widget build(BuildContext context) {
    final query = _query.trim().toLowerCase();
    final searching = query.isNotEmpty;
    // What this user may open (core/nav/nav_entries.dart). An employee gets one short list in
    // employee wording; everyone else gets the existing structure minus what they cannot use.
    final user = ref.watch(authControllerProvider).user;
    final permissions = user?.permissions ?? const <String>[];
    final employeeMenu = usesEmployeeSurface(user);
    // An employee-surface user may also hold manager permissions (Employees, Team attendance, ...):
    // those entries follow the employee ones, using the same structure administrators see.
    final groups =
        employeeMenu
            ? [
              NavGroup('Your work', [
                for (final e in visibleEmployeeEntries(permissions))
                  NavEntry(e.employeeLabel ?? e.label, e.appIcon, e.route),
              ]),
              for (final g in visibleNavGroups(permissions))
                if (g.items.any((e) => e.guarded))
                  NavGroup(g.label, [
                    for (final e in g.items)
                      if (e.guarded) e,
                  ]),
            ]
            : visibleNavGroups(
              permissions,
              hasEmployee: user?.employeeId != null,
            );

    // The daily tools, with the long "Quick links" list split by what it is about.
    final daily = [
      for (final g in groups.where((g) => !_isSetup(g)))
        if (g.label == navQuickLinks.label)
          ..._splitQuickLinks(g.items)
        else if (g.items.isNotEmpty)
          g,
    ];
    final setup = groups.where(_isSetup).toList();

    final matches = [
      for (final g in [...daily, ...setup])
        for (final item in g.items)
          if (item.label.toLowerCase().contains(query) ||
              g.label.toLowerCase().contains(query))
            (g.label, item),
    ];

    return Scaffold(
      appBar: AppBar(title: const Text('More')),
      body: ListView(
        padding: const EdgeInsets.only(top: 8, bottom: 40),
        children: [
          if (user != null && !searching)
            _AccountCard(user: user, employeeMenu: employeeMenu),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
            child: AppSearchField(
              hint: 'Search settings and tools',
              onChanged: (v) => setState(() => _query = v),
            ),
          ),
          if (searching) ...[
            if (matches.isEmpty)
              const Padding(
                padding: EdgeInsets.only(top: 48),
                child: EmployeeEmptyState(
                  icon: Icons.search_off_rounded,
                  title: 'No matches',
                  message: 'Try a different word.',
                ),
              )
            else ...[
              EmployeeSectionHeader(
                '${matches.length} ${matches.length == 1 ? 'result' : 'results'}',
              ),
              _Group(
                children: [
                  for (final m in matches)
                    _NavRow(
                      icon: m.$2.icon,
                      title: m.$2.label,
                      subtitle: m.$1,
                      onTap: () => context.push(m.$2.route),
                    ),
                ],
              ),
            ],
          ] else ...[
            if (user != null) ...[
              const EmployeeSectionHeader('Account'),
              _Group(
                children: [
                  _NavRow(icon: Icons.person_outline_rounded, title: 'My profile', onTap: () => context.push('/app/me')),
                  _NavRow(icon: Icons.notifications_none_rounded, title: 'Notifications', onTap: () => context.push('/app/notifications')),
                ],
              ),
            ],
            for (final group in daily) ...[
              EmployeeSectionHeader(group.label),
              _Group(
                children: [
                  for (final item in group.items)
                    _NavRow(
                      icon: item.icon,
                      title: item.label,
                      onTap: () => context.push(item.route),
                    ),
                ],
              ),
            ],
            if (setup.isNotEmpty) ...[
              const EmployeeSectionHeader('Administration'),
              _Group(
                children: [
                  Semantics(
                    expanded: _setupOpen,
                    child: _NavRow(
                      icon: Icons.tune_rounded,
                      title: 'Company setup',
                      subtitle:
                          '${[for (final g in setup) ...g.items].length} settings · policies, structure and pay',
                      trailing: Icon(
                        _setupOpen
                            ? Icons.expand_less_rounded
                            : Icons.expand_more_rounded,
                        color: EmployeeTokens.of(context).inkTertiary,
                      ),
                      onTap: () => setState(() => _setupOpen = !_setupOpen),
                    ),
                  ),
                ],
              ),
              if (_setupOpen) ...[
                const _Note('Complex rules are easier to set up on the web.'),
                for (final group in setup) ...[
                  EmployeeSectionHeader(group.label),
                  _Group(
                    children: [
                      for (final item in group.items)
                        _NavRow(
                          icon: item.icon,
                          title: item.label,
                          onTap: () => context.push(item.route),
                        ),
                    ],
                  ),
                ],
              ],
            ],
            const SizedBox(height: 28),
            _Group(children: [_SignOutRow(onTap: _confirmSignOut)]),
          ],
        ],
      ),
    );
  }
}

/// A configuration group (company structure, policies, pay setup), as opposed to a daily tool.
bool _isSetup(NavGroup g) => navSettingsGroups.any((s) => s.label == g.label);

/// Where each quick link belongs. Anything not listed (a link added later) goes under "Tools", so
/// no destination is ever dropped from the menu.
const _quickLinkSections = <(String, List<String>)>[
  (
    'People & approvals',
    ['/app/approvals', '/app/employees', '/app/onboarding'],
  ),
  (
    'Attendance',
    [
      '/app/me/calendar',
      '/app/my-roster',
      '/app/my-sites',
      '/app/team-attendance',
      '/app/attendance/changes',
      '/app/attendance/face-enrollment',
      '/app/attendance/calendar',
      '/app/attendance-insights',
      '/app/schedule',
      '/app/shift-swaps',
      '/app/regularizations',
      '/app/overtime',
      '/app/attendance-periods',
    ],
  ),
  (
    'Leave & pay',
    ['/app/leave-balances', '/app/me/payslips', '/app/payroll/pay-runs'],
  ),
];

List<NavGroup> _splitQuickLinks(List<NavEntry> items) {
  final known = {for (final s in _quickLinkSections) ...s.$2};
  return [
    for (final s in _quickLinkSections)
      if (items.any((e) => s.$2.contains(e.route)))
        NavGroup(s.$1, [
          for (final e in items)
            if (s.$2.contains(e.route)) e,
        ]),
    if (items.any((e) => !known.contains(e.route)))
      NavGroup('Tools', [
        for (final e in items)
          if (!known.contains(e.route)) e,
      ]),
  ];
}

/// Who is signed in: an initial, the sign-in email and the kind of account.
class _AccountCard extends StatelessWidget {
  const _AccountCard({required this.user, required this.employeeMenu});
  final UserProfile user;
  final bool employeeMenu;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    final email = user.email?.trim() ?? '';
    final initial = email.isEmpty ? '?' : email[0].toUpperCase();
    final kind = employeeMenu ? 'Employee account' : 'Administrator account';
    final shape = RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(EmployeeTokens.radiusSurface),
      side: BorderSide(color: t.line),
    );
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Material(
        color: t.sheet,
        shape: shape,
        child: InkWell(
          customBorder: shape,
          // The profile is reached from here now that More is a tab.
          onTap: () => context.push('/app/me'),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Semantics(
              container: true,
              button: true,
              label:
                  'Signed in${email.isEmpty ? '' : ' as $email'}, $kind. Opens your profile.',
              excludeSemantics: true,
              child: Row(
                children: [
                  CircleAvatar(
                    radius: 24,
                    backgroundColor: t.actionSubtle,
                    child: Text(
                      initial,
                      style: theme.textTheme.titleLarge?.copyWith(
                        color: t.action,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          email.isEmpty ? 'Signed in' : email,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: theme.textTheme.bodyLarge?.copyWith(
                            fontWeight: FontWeight.w600,
                            color: t.ink,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Row(
                          children: [
                            Icon(
                              employeeMenu
                                  ? Icons.badge_outlined
                                  : Icons.admin_panel_settings_outlined,
                              size: 16,
                              color: t.inkSecondary,
                            ),
                            const SizedBox(width: 6),
                            Flexible(
                              child: Text(
                                kind,
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: t.inkSecondary,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  Icon(Icons.chevron_right_rounded, color: t.inkSecondary),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// One white group on the canvas; rows are separated by hairlines that start after the icon.
class _Group extends StatelessWidget {
  const _Group({required this.children});
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    return Container(
      margin: const EdgeInsets.symmetric(horizontal: 16),
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        color: t.sheet,
        borderRadius: BorderRadius.circular(EmployeeTokens.radiusSurface),
        border: Border.all(color: t.line),
      ),
      child: Material(
        type: MaterialType.transparency,
        child: Column(
          children: [
            for (var i = 0; i < children.length; i++) ...[
              if (i > 0)
                Divider(height: 1, thickness: 1, indent: 64, color: t.line),
              children[i],
            ],
          ],
        ),
      ),
    );
  }
}

/// The small tinted square every row's icon sits in.
class _IconTile extends StatelessWidget {
  const _IconTile({required this.icon, this.color, this.background});
  final IconData icon;
  final Color? color;
  final Color? background;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    return ExcludeSemantics(
      child: Container(
        width: 34,
        height: 34,
        decoration: BoxDecoration(
          color: background ?? t.actionSubtle,
          borderRadius: BorderRadius.circular(EmployeeTokens.radiusControl),
        ),
        child: Icon(icon, size: 19, color: color ?? t.action),
      ),
    );
  }
}

class _NavRow extends StatelessWidget {
  const _NavRow({
    required this.icon,
    required this.title,
    this.subtitle,
    this.trailing,
    required this.onTap,
  });
  final IconData icon;
  final String title;
  final String? subtitle;
  final Widget? trailing;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    return InkWell(
      onTap: onTap,
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 56),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 10, 10),
          child: Row(
            children: [
              _IconTile(icon: icon),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      title,
                      style: theme.textTheme.bodyLarge?.copyWith(
                        fontWeight: FontWeight.w500,
                        color: t.ink,
                      ),
                    ),
                    if (subtitle != null) ...[
                      const SizedBox(height: 2),
                      Text(
                        subtitle!,
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: t.inkSecondary,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(width: 8),
              trailing ??
                  ExcludeSemantics(
                    child: Icon(
                      Icons.chevron_right_rounded,
                      color: t.inkTertiary,
                    ),
                  ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SignOutRow extends StatelessWidget {
  const _SignOutRow({required this.onTap});
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final theme = Theme.of(context);
    final status = theme.extension<AppStatusColors>() ?? AppStatusColors.light;
    return InkWell(
      onTap: onTap,
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 56),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 16, 10),
          child: Row(
            children: [
              _IconTile(
                icon: Icons.logout_rounded,
                color: t.dangerText,
                background: status.dangerSubtle,
              ),
              const SizedBox(width: 14),
              Text(
                'Sign out',
                style: theme.textTheme.bodyLarge?.copyWith(
                  fontWeight: FontWeight.w600,
                  color: t.dangerText,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Note extends StatelessWidget {
  const _Note(this.text);
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(20, 8, 20, 0),
    child: Text(
      text,
      style: Theme.of(context).textTheme.bodySmall?.copyWith(
        color: EmployeeTokens.of(context).inkSecondary,
      ),
    ),
  );
}
