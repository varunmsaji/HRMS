import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/format.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_set.dart';
import '../../../core/providers.dart';
import '../../../core/theme/employee_tokens.dart';
import '../../../core/widgets/employee/employee_status_chip.dart';
import '../../../core/widgets/employee/layout.dart';
import '../../../core/widgets/employee/status_map.dart';
import '../domain/my_workplaces.dart';

/// The workplaces the employee may sign in and out at. Read-only: HR assigns them.
class MySitesScreen extends ConsumerStatefulWidget {
  const MySitesScreen({super.key});

  @override
  ConsumerState<MySitesScreen> createState() => _MySitesScreenState();
}

class _MySitesScreenState extends ConsumerState<MySitesScreen> {
  MyWorkplaces? _data;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final data = await ref.read(apiClientProvider).get('/attendance/workplaces/me', parse: (d) => MyWorkplaces.fromJson(d as Map<String, dynamic>));
      if (mounted) setState(() { _data = data; _error = null; });
    } catch (e) {
      // An older list must not be shown as if it were current.
      if (mounted) setState(() { _data = null; _error = e is ApiError ? describeApiError(e) : 'Something went wrong.'; });
    }
  }

  void _retry() {
    setState(() => _error = null);
    _load();
  }

  static String _note(String mode) => switch (mode) {
        'REQUIRED' => 'You need to be at one of these sites to sign in or out. You can sign in at one site and sign out at another.',
        'OPTIONAL' => 'Your location is recorded when you sign in or out, but you can punch from anywhere.',
        _ => 'Your location is not checked when you sign in or out, so you can punch from anywhere.',
      };

  @override
  Widget build(BuildContext context) {
    final t = EmployeeTokens.of(context);
    final data = _data;
    return Scaffold(
      backgroundColor: t.canvas,
      appBar: AppBar(title: const Text('My sites', style: TextStyle(fontSize: 18))),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.symmetric(vertical: 16),
          children: [
            if (_error != null)
              EmployeeEmptyState(icon: AppIcon.loadError.data(), title: "Couldn't load your sites", message: _error, actionLabel: 'Try again', onAction: _retry)
            else if (data == null)
              const Padding(padding: EdgeInsets.all(48), child: Center(child: CircularProgressIndicator(strokeWidth: 2.5)))
            else ...[
              if (data.workplaces.isNotEmpty || data.mode != 'REQUIRED')
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                  child: Text(_note(data.mode), style: Theme.of(context).textTheme.bodyMedium?.copyWith(color: t.inkSecondary)),
                ),
              if (data.workplaces.isEmpty)
                EmployeeEmptyState(
                  icon: AppIcon.emptyList.data(),
                  title: 'No sites assigned',
                  message: data.mode == 'REQUIRED' ? "You can't sign in or out until HR assigns you a site. Please contact HR." : null,
                )
              else
                EmployeeListGroup(children: [for (final w in data.workplaces) _row(w, required: data.mode == 'REQUIRED')]),
            ],
          ],
        ),
      ),
    );
  }

  Widget _row(MyWorkplace w, {required bool required}) {
    final place = [w.addressLine1, w.city].whereType<String>().where((p) => p.trim().isNotEmpty).join(', ');
    final dates = w.isAssignedBranch
        ? 'Your branch'
        : w.effectiveFrom == null && w.effectiveTo == null
            ? null
            : formatPeriod(w.effectiveFrom, w.effectiveTo);
    // Only a required check stops a punch at a site with no location set.
    final EmployeeStatus status = required && !w.usable
        ? (kind: StatusKind.warning, label: 'Not available', glyph: glyphFor(StatusKind.warning))
        : w.status == 'UPCOMING'
            ? (kind: StatusKind.info, label: 'Not started', glyph: glyphFor(StatusKind.info))
            : (kind: StatusKind.success, label: 'Active', glyph: glyphFor(StatusKind.success));
    final caption = [if (place.isNotEmpty) place, if (dates != null) dates].join('\n');
    return EmployeeListRow(
      key: ValueKey('my-site:${w.branchId}'),
      title: w.name,
      caption: caption.isEmpty ? null : caption,
      trailing: EmployeeStatusChip(status: status),
    );
  }
}
