import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_set.dart';
import '../../../core/widgets/ui.dart';
import '../../profile/data/employee_repository.dart';
import '../../profile/presentation/profile_screen.dart' show employeeRepositoryProvider;
import 'employee_detail_screen.dart';

/// `/app/employees/:id`: opens one employee from a link (a notification). The detail screen needs
/// the employee up front, so this reads the record first.
class EmployeeRouteScreen extends ConsumerStatefulWidget {
  const EmployeeRouteScreen({super.key, required this.employeeId});

  final String employeeId;

  @override
  ConsumerState<EmployeeRouteScreen> createState() => _EmployeeRouteScreenState();
}

class _EmployeeRouteScreenState extends ConsumerState<EmployeeRouteScreen> {
  Employee? _employee;
  ApiError? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final loaded = await ref.read(employeeRepositoryProvider).getEmployee(widget.employeeId);
      if (mounted) setState(() => _employee = loaded);
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'));
    }
  }

  @override
  Widget build(BuildContext context) {
    final employee = _employee;
    if (employee != null) return EmployeeDetailScreen(employee: employee);
    final error = _error;
    final notFound = error?.status == 404 || error?.status == 403;
    return Scaffold(
      appBar: AppBar(title: const Text('Employee')),
      body: error == null
          ? const ListSkeleton(count: 3)
          : StateMessage(
              icon: notFound ? AppIcon.accessDenied.data() : AppIcon.loadError.data(),
              tone: notFound ? Tone.neutral : Tone.danger,
              title: notFound ? 'Not found' : 'Couldn\'t load this employee',
              message: notFound ? 'This employee was not found, or you don\'t have access to them.' : describeApiError(error),
              actionLabel: notFound ? null : 'Try again',
              onAction: notFound ? null : _load,
            ),
    );
  }
}
