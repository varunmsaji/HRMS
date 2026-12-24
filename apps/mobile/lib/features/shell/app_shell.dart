import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/auth/auth_types.dart';
import '../../core/auth/permissions.dart';
import '../../core/auth/surface.dart';
import '../../core/icons/app_icon.dart';
import '../../core/icons/app_icon_widget.dart';
import '../auth/state/auth_controller.dart';

/// Bottom navigation chrome for the authenticated app — mirrors the Stitch
/// "Mobile Dashboard" screen's tab bar (Home / Attendance / Leave / Payslips / More). Used as a `StatefulShellRoute.indexedStack` branch container so
/// each tab keeps its own navigation state across switches.
class AppShell extends ConsumerWidget {
  const AppShell({super.key, required this.navigationShell});

  final StatefulNavigationShell navigationShell;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final user = ref.watch(authControllerProvider).user;
    final status = user?.companyStatus;
    final branches = visibleShellBranches(user);
    final selected = branches.contains(navigationShell.currentIndex) ? branches.indexOf(navigationShell.currentIndex) : 0;
    final employee = usesEmployeeSurface(user);
    final scheme = Theme.of(context).colorScheme;
    // On the employee surface Home is the root: Back from another tab returns to Home before it
    // leaves the app. Administrators keep the platform behaviour.
    final backToHome = employee && navigationShell.currentIndex != shellHomeBranch;
    return PopScope(
      canPop: !backToHome,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop && backToHome) navigationShell.goBranch(shellHomeBranch);
      },
      child: Scaffold(
        body: Column(
          children: [
            if (status == 'PENDING_APPROVAL' || status == 'SUSPENDED') CompanyReadOnlyBanner(status: status!),
            Expanded(child: navigationShell),
          ],
        ),
        bottomNavigationBar: DecoratedBox(
          decoration: BoxDecoration(
            border: Border(top: BorderSide(color: employee ? scheme.outlineVariant.withValues(alpha: 0.5) : const Color(0xFFE4E7EB))),
          ),
          // Tab labels are one short word each: past about 1.15x they break mid-word on a 320 dp phone, so
          // the bar (only) stops growing there. Every screen's own text keeps the full scale.
          child: MediaQuery.withClampedTextScaling(maxScaleFactor: 1.15, child: NavigationBar(
            selectedIndex: selected,
            labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
            onDestinationSelected: (index) {
              HapticFeedback.selectionClick();
              final branch = branches[index];
              navigationShell.goBranch(branch, initialLocation: branch == navigationShell.currentIndex);
            },
            destinations: [for (final branch in branches) (employee ? _employeeDestinations : _destinations)[branch]],
          )),
        ),
      ),
    );
  }
}

/// Branch indexes of the `StatefulShellRoute` in `app_router.dart`, in tab order.
const shellHomeBranch = 0;
/// The Employees directory branch: appended after the original five so their indexes never move.
const shellEmployeesBranch = 5;

const _destinations = [
  NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home_rounded), label: 'Home'),
  NavigationDestination(icon: Icon(Icons.schedule_outlined), selectedIcon: Icon(Icons.schedule_rounded), label: 'Attendance'),
  NavigationDestination(icon: Icon(Icons.event_available_outlined), selectedIcon: Icon(Icons.event_available_rounded), label: 'Leave'),
  NavigationDestination(icon: Icon(Icons.receipt_long_outlined), selectedIcon: Icon(Icons.receipt_long_rounded), label: 'Payslips'),
  NavigationDestination(icon: Icon(Icons.more_horiz_rounded), selectedIcon: Icon(Icons.more_horiz_rounded), label: 'More'),
  NavigationDestination(icon: AppIconView(AppIcon.employees), selectedIcon: AppIconView(AppIcon.employees, style: AppIconStyle.fill), label: 'Employees'),
];

/// The same five tabs, names and glyphs on both surfaces, so "tap Home" means one thing in training
/// and support (audit MOB-UX-005).
const _employeeDestinations = _destinations;

/// The shell branch indexes to show as tabs, in order. The five core tabs for everyone: the Home
/// tab is the company dashboard for an administrator, the employee Home for a user with an
/// employee record, and the existing explanatory page for a user with neither (`app_router.dart`
/// decides which route inside branch 0 applies). Employees sits before More for a user who may
/// view the whole directory (`EMPLOYEE.VIEW_ALL`). UX only; the API enforces the permission.
List<int> visibleShellBranches(UserProfile? user) => [
      0, 1, 2, 3,
      if (user != null && user.permissions.contains(employeeViewAll)) shellEmployeesBranch,
      4,
    ];

/// Read-only notice for a company the platform has not (yet) cleared for changes. The API
/// enforces it regardless of what this shows.
class CompanyReadOnlyBanner extends StatelessWidget {
  const CompanyReadOnlyBanner({super.key, required this.status});

  final String status;

  @override
  Widget build(BuildContext context) {
    final pending = status == 'PENDING_APPROVAL';
    final scheme = Theme.of(context).colorScheme;
    return Material(
      color: scheme.tertiaryContainer,
      child: SafeArea(
        bottom: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 16, 10),
          child: Row(
            children: [
              Icon(pending ? Icons.hourglass_top_rounded : Icons.lock_outline_rounded, size: 18, color: scheme.onTertiaryContainer),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  pending
                      ? 'Your company is awaiting approval. You can view data, but changes are disabled.'
                      : 'Your company is suspended. You can view data, but changes are disabled.',
                  style: TextStyle(color: scheme.onTertiaryContainer, fontSize: 13, fontWeight: FontWeight.w500, height: 1.3),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
