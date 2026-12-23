/// Where the signed-in employee may punch (`GET /attendance/workplaces/me`). The server works out
/// what applies today from the company's date; the app only shows it.
class MyWorkplaces {
  const MyWorkplaces({required this.mode, required this.workplaces});

  factory MyWorkplaces.fromJson(Map<String, dynamic> json) => MyWorkplaces(
        mode: json['mode'] as String,
        workplaces: [for (final w in json['workplaces'] as List) MyWorkplace.fromJson(w as Map<String, dynamic>)],
      );

  /// DISABLED, OPTIONAL or REQUIRED: whether being at one of [workplaces] matters.
  final String mode;
  final List<MyWorkplace> workplaces;
}

class MyWorkplace {
  const MyWorkplace({
    required this.branchId,
    required this.name,
    required this.isAssignedBranch,
    required this.status,
    required this.usable,
    this.city,
    this.addressLine1,
    this.effectiveFrom,
    this.effectiveTo,
  });

  factory MyWorkplace.fromJson(Map<String, dynamic> json) => MyWorkplace(
        branchId: json['branch_id'] as String,
        name: json['name'] as String,
        isAssignedBranch: json['is_assigned_branch'] as bool,
        status: json['status'] as String,
        usable: json['usable'] as bool,
        city: json['city'] as String?,
        addressLine1: json['address_line1'] as String?,
        effectiveFrom: json['effective_from'] as String?,
        effectiveTo: json['effective_to'] as String?,
      );

  final String branchId;
  final String name;

  /// The employee's own branch, allowed whatever the dates.
  final bool isAssignedBranch;

  /// ACTIVE or UPCOMING.
  final String status;

  /// False when the branch is switched off or has no location set, so nobody can punch there.
  final bool usable;
  final String? city;
  final String? addressLine1;
  final String? effectiveFrom;
  final String? effectiveTo;
}
