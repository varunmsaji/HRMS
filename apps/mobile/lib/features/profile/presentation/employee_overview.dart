import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/format.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_widget.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/time.dart';
import '../../../core/widgets/ui.dart';
import '../../attendance/domain/employee_analytics.dart' show tenureLabel;
import '../../attendance/presentation/employee_insights.dart';
import '../../auth/state/auth_controller.dart';
import '../../leave/data/leave_repository.dart';
import '../data/employee_repository.dart';
import '../../../core/diagnostics/app_diagnostics.dart';
import 'profile_screen.dart' show employeeRepositoryProvider;

const _workLocationLabels = {'OFFICE': 'Office', 'WFH': 'Work from home', 'HYBRID': 'Hybrid', 'FIELD': 'Field'};
const _payBasisLabels = {'MONTHLY': 'Monthly salaried', 'DAILY_WAGE': 'Daily wage'};

/// Whole years from [dateOfBirth] (`yyyy-mm-dd`) to [today]; null when unparseable or in the future.
int? ageOn(String dateOfBirth, DateTime today) {
  final d = DateTime.tryParse(dateOfBirth);
  if (d == null) return null;
  var age = today.year - d.year;
  if (today.month < d.month || (today.month == d.month && today.day < d.day)) age -= 1;
  return age >= 0 ? age : null;
}

/// What the manager view lets the viewer do from the Overview itself (web `OverviewActions`).
/// My Profile passes none: the employee's own read-only record gets no edit controls and no
/// attendance analytics.
class OverviewActions {
  const OverviewActions({
    this.canEditDetails = false,
    this.canChangeWork = false,
    this.canViewAttendance = false,
    required this.onEditDetails,
    required this.onChangeWork,
    required this.onOpenSection,
    this.openableSections = const [],
  });

  /// `EMPLOYEE.UPDATE`.
  final bool canEditDetails;

  /// `EMPLOYEE.TRANSFER` or `EMPLOYEE.PROMOTE`.
  final bool canChangeWork;

  /// `ATTENDANCE.VIEW`.
  final bool canViewAttendance;
  final VoidCallback onEditDetails;

  /// Opens the assignment form with [changeType] preselected (null leaves it to the user); true
  /// once saved, so the Overview reloads what it shows.
  final Future<bool> Function(String? changeType) onChangeWork;

  /// Switches to the tab with this title.
  final void Function(String section) onOpenSection;

  /// Titles of the record sections the viewer may open, for the "More to edit" links.
  final List<String> openableSections;
}

/// Web's section navigation (`EMPLOYEE_SECTION_GROUPS`): every section of the record, by area.
const _sectionGroups = [
  ('Work', ['Employment', 'Assignment', 'Attendance']),
  ('Pay', ['Compensation', 'Salary', 'Statutory', 'Banking']),
  ('Profile', ['Identity', 'Experience', 'Education', 'Dependents', 'Documents']),
];

/// The Overview of an employee record — shared by My Profile and the manager view. Mirrors
/// `apps/web/src/components/employee/employee-overview.tsx`.
class EmployeeOverview extends ConsumerStatefulWidget {
  const EmployeeOverview({super.key, required this.employee, this.actions = const [], this.overview, this.now});

  final Employee employee;

  /// Buttons shown under the name (edit, deactivate, …).
  final List<Widget> actions;

  /// Edit controls and attendance analytics; null on My Profile.
  final OverviewActions? overview;

  /// The current instant, for the age and the next-leave cut-off (tests pin it).
  final DateTime? now;

  @override
  ConsumerState<EmployeeOverview> createState() => _EmployeeOverviewState();
}

class _EmployeeOverviewState extends ConsumerState<EmployeeOverview> {
  EmployeeWorkSummary? _work;
  ApiError? _workError;
  bool _workLoading = true;
  List<LeaveBalance>? _balances;
  LeaveApplication? _nextLeave;
  List<EmployeeDocumentRow>? _documents;

  Employee get employee => widget.employee;
  List<Widget> get actions => widget.actions;
  OverviewActions? get _o => widget.overview;
  DateTime get _now => widget.now ?? DateTime.now();

  @override
  void initState() {
    super.initState();
    _loadAll();
  }

  @override
  void didUpdateWidget(EmployeeOverview old) {
    super.didUpdateWidget(old);
    if (old.employee.id != widget.employee.id) _loadAll();
  }

  /// Each piece loads on its own and is left out when the viewer cannot read it, never shown
  /// empty (web `EmployeeSideCards`); the work card shows its error instead.
  void _loadAll() {
    final id = employee.id;
    final repo = ref.read(employeeRepositoryProvider);
    final leave = ref.read(leaveRepositoryProvider);
    final zone = ref.read(authControllerProvider).user?.companyTimezone ?? 'Asia/Kolkata';
    final today = businessToday(zone, now: _now);
    setState(() => _workLoading = true);
    repo.workSummary(id).then((w) {
      if (mounted && id == employee.id) setState(() { _work = w; _workError = null; _workLoading = false; });
    }).catchError((Object e) {
      if (mounted && id == employee.id) setState(() { _work = null; _workError = (e is ApiError ? e : null) ?? ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'); _workLoading = false; });
    });
    leave.listLeaveBalances(id).then((b) {
      if (mounted && id == employee.id) setState(() => _balances = b);
    }).catchError((Object e, StackTrace s) { AppDiagnostics.instance.recordHandled(e, s); });
    leave.listLeaveApplicationsPage(employeeId: id, dateFrom: today, status: 'APPROVED').then((env) {
      final upcoming = env.data.where((a) => a.endDate.compareTo(today) >= 0).toList()..sort((a, b) => a.startDate.compareTo(b.startDate));
      if (mounted && id == employee.id) setState(() => _nextLeave = upcoming.firstOrNull);
    }).catchError((Object e, StackTrace s) { AppDiagnostics.instance.recordHandled(e, s); });
    repo.listDocuments(id).then((d) {
      if (mounted && id == employee.id) setState(() => _documents = d);
    }).catchError((Object e, StackTrace s) { AppDiagnostics.instance.recordHandled(e, s); });
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final name = employee.fullName.isEmpty ? employee.employeeCode : employee.fullName;
    final work = _work;
    final role = [work?.designation, work?.department].where((p) => p != null && p.isNotEmpty).join(' · ');
    final legalName = [employee.firstName, employee.middleName, employee.lastName].where((p) => p != null && p.trim().isNotEmpty).join(' ');
    final displayName = employee.displayName?.trim() ?? '';
    final age = employee.dateOfBirth == null ? null : ageOn(employee.dateOfBirth!, _now);
    final photoUrl = employee.raw['photo_url'] as String?;
    final tenure = work?.joiningDate == null ? null : tenureLabel(work!.joiningDate!, _now);
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
      children: [
        Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(AppRadii.card + 4),
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFF2563EB), Color(0xFF1D4ED8)],
            ),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(2.5),
                    decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: Colors.white.withValues(alpha: 0.35), width: 1.5)),
                    child: (photoUrl != null && photoUrl.isNotEmpty)
                        ? ClipOval(child: Image.network(photoUrl, width: 56, height: 56, fit: BoxFit.cover, errorBuilder: (_, __, ___) => InitialsAvatar(name: name, size: 56)))
                        : InitialsAvatar(name: name, size: 56),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          name,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: theme.textTheme.headlineMedium?.copyWith(color: Colors.white, fontWeight: FontWeight.w700),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          role.isEmpty ? employee.employeeCode : '${employee.employeeCode} · $role',
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(color: Colors.white.withValues(alpha: 0.7), fontSize: 13),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              // Only the facts worth a glance; shift, branch and the rest sit in "Work and role".
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  _HeroPill(label: humanize(employee.status)),
                  if (!employee.isActive) const _HeroPill(label: 'Inactive'),
                  if (work?.manager != null) _HeroPill(label: 'Reports to ${work!.manager!.name}'),
                  if (work?.joiningDate != null) _HeroPill(label: tenure == null ? 'Joined ${formatFullDate(work!.joiningDate!)}' : 'Joined ${formatFullDate(work!.joiningDate!)} · $tenure'),
                ],
              ),
            ],
          ),
        ),
        if (actions.isNotEmpty) ...[
          const SizedBox(height: 12),
          // One line that scrolls sideways, not a block of wrapped buttons.
          SingleChildScrollView(
            key: const Key('overview-actions'),
            scrollDirection: Axis.horizontal,
            child: Row(children: [for (var i = 0; i < actions.length; i++) ...[if (i > 0) const SizedBox(width: 8), actions[i]]]),
          ),
        ],
        if (_o != null) ...[const SizedBox(height: 14), _quickAccess(context)],
        const SizedBox(height: 14),
        if (_o?.canViewAttendance == true) ...[
          EmployeeInsights(employeeId: employee.id, shiftName: work?.shift, now: widget.now, live: widget.now == null),
          const SizedBox(height: 10),
        ],
        _currentWork(context),
        const SizedBox(height: 10),
        _personalDetails(context, legalName: legalName, displayName: displayName, age: age),
        const SizedBox(height: 10),
        _OverviewSection(
          key: const Key('overview-address'),
          title: 'Present address',
          icon: Icons.home_outlined,
          fields: [
            _OverviewField('Address', employee.presentAddressLine1),
            _OverviewField('Address line 2', employee.presentAddressLine2),
            _OverviewField('City', employee.presentCity),
            _OverviewField('State', employee.presentStateCode),
            _OverviewField('Pincode', employee.presentPincode),
            _OverviewField('Country', employee.presentCountryCode),
          ],
          summaryOf: (filled) => [employee.presentCity, employee.presentStateCode].where((v) => v != null && v.trim().isNotEmpty).join(', '),
        ),
        const SizedBox(height: 10),
        _OverviewSection(
          key: const Key('overview-emergency'),
          title: 'Emergency contact',
          icon: Icons.emergency_outlined,
          fields: [
            _OverviewField('Name', employee.emergencyContactName),
            _OverviewField('Relationship', employee.emergencyContactRelationship),
            _OverviewField('Phone', employee.emergencyContactPhone),
          ],
          summaryOf: (filled) => [employee.emergencyContactName, employee.emergencyContactPhone].where((v) => v != null && v.trim().isNotEmpty).join(' · '),
        ),
        if (_balances != null) ...[const SizedBox(height: 10), _leaveBalancesCard(context)],
        if (_documents != null) ...[const SizedBox(height: 10), _documentsCard(context)],
      ],
    );
  }

  /// Quick access: every section of the record one tap from the top, in a single row that scrolls
  /// sideways (Work, Pay, Profile order, as web's section navigation). It used to be the last card
  /// on the page, below ten others (MOB-UX-045). What the viewer can change inside a section
  /// depends on their access.
  Widget _quickAccess(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final o = _o!;
    final titles = [
      for (final (_, group) in _sectionGroups)
        for (final t in group)
          if (o.openableSections.contains(t)) t,
    ];
    if (titles.isEmpty) return const SizedBox.shrink();
    return Column(
      key: const Key('overview-more-to-edit'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(left: 2, bottom: 8),
          child: Text('Quick access', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 0.4, color: scheme.onSurfaceVariant)),
        ),
        SizedBox(
          // Tile padding + icon circle + gap + one line of label, which grows with the text size.
          height: 64 + MediaQuery.textScalerOf(context).scale(11) * 1.5,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            itemCount: titles.length,
            separatorBuilder: (_, __) => const SizedBox(width: 8),
            itemBuilder: (_, i) => _QuickTile(title: titles[i], icon: _sectionIcons[titles[i]] ?? AppIcon.chevronRight, onTap: () => o.onOpenSection(titles[i])),
          ),
        ),
      ],
    );
  }

  /// Web's "Personal details": only what is filled in, with the contact inside it, and what is
  /// missing listed once instead of a column of "Not set".
  Widget _personalDetails(BuildContext context, {required String legalName, required String displayName, required int? age}) {
    final scheme = Theme.of(context).colorScheme;
    final facts = <(String, String?)>[
      ('Legal name', legalName),
      if (displayName.isNotEmpty && displayName != legalName) ('Display name', displayName),
      ('Date of birth', employee.dateOfBirth == null ? null : '${employee.dateOfBirth}${age != null ? ' ($age yrs)' : ''}'),
      ('Gender', employee.gender),
      ('Marital status', employee.maritalStatus),
      ('Blood group', employee.bloodGroup),
      ('Nationality', employee.nationality),
      ('Personal email', employee.personalEmail),
      ('Personal mobile', employee.personalMobile),
    ];
    bool has(String? v) => v != null && v.trim().isNotEmpty;
    final filled = [for (final f in facts) if (has(f.$2)) f];
    final missing = [for (final f in facts) if (!has(f.$2)) f.$1];
    final width = (MediaQuery.of(context).size.width - 32 - 32 - 12) / 2;
    final o = _o;
    return _FoldCard(
      key: const Key('overview-personal'),
      title: 'Personal details',
      icon: Icons.person_outline_rounded,
      summary: missing.isEmpty ? 'All ${facts.length} details added' : '${filled.length} of ${facts.length} added',
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        if (o?.canEditDetails == true)
          Align(alignment: Alignment.centerRight, child: OutlinedButton.icon(onPressed: o!.onEditDetails, icon: const Icon(Icons.edit_outlined, size: 16), label: const Text('Edit'))),
        const SizedBox(height: 6),
        Wrap(spacing: 12, runSpacing: 12, children: [
          for (final f in filled)
            SizedBox(
              width: width,
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(f.$1, style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant)),
                const SizedBox(height: 2),
                Text(f.$2!, style: const TextStyle(fontWeight: FontWeight.w600)),
              ]),
            ),
        ]),
        if (missing.isNotEmpty) ...[
          const SizedBox(height: 12),
          Container(
            key: const Key('overview-not-added'),
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            decoration: BoxDecoration(border: Border.all(color: scheme.outlineVariant), borderRadius: BorderRadius.circular(12)),
            // The button sits under the list: beside it, large text left the list no room.
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text.rich(TextSpan(children: [const TextSpan(text: 'Not added yet: ', style: TextStyle(fontWeight: FontWeight.w600)), TextSpan(text: missing.join(', '))]), style: const TextStyle(fontSize: 12)),
              if (o?.canEditDetails == true) Align(alignment: Alignment.centerRight, child: TextButton(onPressed: o!.onEditDetails, child: const Text('Add details'))),
            ]),
          ),
        ],
      ]),
    );
  }

  /// One labelled value on its own line, with a pencil at the end when the viewer may change it.
  Widget _row(BuildContext context, String label, String? value, {VoidCallback? onEdit}) {
    final scheme = Theme.of(context).colorScheme;
    final has = value != null && value.trim().isNotEmpty;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2),
      child: Row(children: [
        SizedBox(width: 130, child: Text(label, style: TextStyle(color: scheme.onSurfaceVariant))),
        Expanded(child: Text(has ? value : 'Not set', style: TextStyle(fontWeight: has ? FontWeight.w600 : FontWeight.w400, color: has ? scheme.onSurface : scheme.onSurfaceVariant.withValues(alpha: 0.6)))),
        if (onEdit != null) IconButton(tooltip: 'Edit ${label.toLowerCase()}', visualDensity: VisualDensity.compact, icon: Icon(Icons.edit_outlined, size: 18, color: scheme.onSurfaceVariant), onPressed: onEdit),
      ]),
    );
  }

  Widget _subHeading(BuildContext context, String text, {Widget? trailing}) {
    final scheme = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.only(top: 12, bottom: 2),
      // A Wrap, so a long action drops under the heading on a narrow phone with large text.
      child: Wrap(alignment: WrapAlignment.spaceBetween, crossAxisAlignment: WrapCrossAlignment.center, children: [
        Text(text.toUpperCase(), style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, letterSpacing: 0.6, color: scheme.onSurfaceVariant)),
        if (trailing != null) trailing,
      ]),
    );
  }

  Future<void> _changeWork(String? changeType) async {
    if (await _o!.onChangeWork(changeType) && mounted) _loadAll();
  }

  /// Web's "Work and role" card: where they sit, who they report to and when they work, grouped as
  /// Role, Place and time, and Employment, with the controls to change them when the viewer may.
  Widget _currentWork(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final work = _work;
    final o = _o;
    final canChange = o?.canChangeWork == true;
    VoidCallback? change(String type) => canChange ? () => _changeWork(type) : null;
    VoidCallback? employment = o == null ? null : () => o.onOpenSection('Employment');
    Widget body;
    if (_workLoading) {
      body = const Padding(padding: EdgeInsets.all(12), child: Center(child: CircularProgressIndicator(strokeWidth: 2, key: Key('overview-work-loading'))));
    } else if (_workError != null || work == null) {
      body = Text(
        _workError?.status == 403 ? "You do not have permission to view this employee's work information." : describeError(_workError, 'Could not load work information.'),
        key: const Key('overview-work-error'),
        style: TextStyle(color: scheme.error),
      );
    } else {
      body = Column(key: const Key('overview-work'), crossAxisAlignment: CrossAxisAlignment.start, children: [
        _subHeading(context, 'Role'),
        _row(context, 'Designation', work.designation, onEdit: change('PROMOTION')),
        _row(context, 'Department', work.department, onEdit: change('TRANSFER')),
        _row(context, 'Reporting manager', work.manager?.name, onEdit: change('MANAGER_CHANGE')),
        _subHeading(context, 'Place and time'),
        _row(context, 'Branch', work.branch, onEdit: change('TRANSFER')),
        _row(context, 'Work location', work.workLocationType == null ? null : (_workLocationLabels[work.workLocationType] ?? work.workLocationType), onEdit: change('TRANSFER')),
        _row(context, 'Shift', work.shift, onEdit: change('SHIFT_CHANGE')),
        _subHeading(context, 'Employment', trailing: employment == null ? null : TextButton.icon(key: const Key('overview-edit-employment'), onPressed: employment, icon: const Icon(Icons.description_outlined, size: 16), label: const Text('Edit employment'))),
        _row(context, 'Company', work.company),
        _row(context, 'Joining date', work.joiningDate == null ? null : formatFullDate(work.joiningDate!), onEdit: employment),
        _row(context, 'Probation ends', work.probationEndDate == null ? null : formatFullDate(work.probationEndDate!), onEdit: employment),
        _row(context, 'Pay basis', work.payBasis == null ? null : (_payBasisLabels[work.payBasis] ?? work.payBasis), onEdit: employment),
        if (work.employment == null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text('This employee has no employment record yet. Add one from the Employment section.', key: const Key('overview-no-employment'), style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant)),
          ),
      ]);
    }
    return _FoldCard(
      key: const Key('overview-work-card'),
      title: 'Work and role',
      icon: Icons.work_outline_rounded,
      summary: [work?.designation, work?.department].where((p) => p != null && p.isNotEmpty).join(' · '),
      initiallyExpanded: true,
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        if (canChange)
          Wrap(spacing: 8, runSpacing: 8, children: [
            OutlinedButton(key: const Key('overview-change-shift'), onPressed: () => _changeWork('SHIFT_CHANGE'), child: const Text('Change shift')),
            FilledButton(key: const Key('overview-change-assignment'), onPressed: () => _changeWork(null), child: const Text('Change assignment')),
          ]),
        body,
      ]),
    );
  }

  Widget _sideCard(BuildContext context, {required Key key, required String title, required IconData icon, required String summary, required List<Widget> children}) {
    return _FoldCard(
      key: key,
      title: title,
      icon: icon,
      summary: summary,
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: children),
    );
  }

  Widget _leaveBalancesCard(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final balances = _balances!;
    final next = _nextLeave;
    final leaveSummary = balances.isEmpty
        ? 'No balance-tracked leave types'
        : balances.take(3).map((b) => '${b.leaveTypeCode} ${formatDayCount(b.balance)}').join(' · ') + (balances.length > 3 ? ' · +${balances.length - 3} more' : '');
    return _sideCard(context, key: const Key('overview-leave-balances'), title: 'Leave balances', icon: Icons.event_available_outlined, summary: next == null ? leaveSummary : '$leaveSummary · leave booked', children: [
        if (balances.isEmpty)
          Text('No balance-tracked leave types.', style: TextStyle(color: scheme.onSurfaceVariant))
        else
          for (final b in balances)
            Padding(
              padding: const EdgeInsets.only(bottom: 10),
              // A Wrap, so the days drop under the leave type on a narrow phone with large text.
              child: SizedBox(
                width: double.infinity,
                child: Wrap(alignment: WrapAlignment.spaceBetween, crossAxisAlignment: WrapCrossAlignment.center, spacing: 12, children: [
                  Text('${b.leaveTypeName} (${b.leaveTypeCode})', style: TextStyle(color: scheme.onSurfaceVariant)),
                  Wrap(crossAxisAlignment: WrapCrossAlignment.center, children: [
                    Text(formatDayCount(b.balance), style: const TextStyle(fontWeight: FontWeight.w700)),
                    if (b.reservedBalance > 0) Text(' (${formatLeaveDays(b.reservedBalance)} pending)', style: TextStyle(color: scheme.tertiary, fontSize: 12)),
                  ]),
                ]),
              ),
            ),
        if (next != null)
          Container(
            key: const Key('overview-next-leave'),
            width: double.infinity,
            margin: const EdgeInsets.only(top: 4),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: scheme.primaryContainer.withValues(alpha: 0.4), borderRadius: BorderRadius.circular(12)),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('Next approved leave', style: TextStyle(fontWeight: FontWeight.w700)),
              const SizedBox(height: 2),
              Text('${next.endDate == next.startDate ? formatFullDate(next.startDate) : '${formatFullDate(next.startDate)} – ${formatFullDate(next.endDate)}'}'
                  '${next.totalDays == null ? '' : ' (${formatDayCount(next.totalDays!)})'}'),
            ]),
          ),
    ]);
  }

  Widget _documentsCard(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final docs = _documents!;
    final verified = docs.where((d) => d.status == 'VERIFIED').length;
    return _sideCard(context, key: const Key('overview-documents'), title: 'Documents', icon: Icons.folder_open_outlined, summary: docs.isEmpty ? 'None uploaded' : '$verified of ${docs.length} verified', children: [
        if (docs.isEmpty) Text('No documents uploaded.', style: TextStyle(color: scheme.onSurfaceVariant)),
        for (final d in docs.take(5))
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Row(children: [
              Icon(Icons.description_outlined, size: 18, color: scheme.onSurfaceVariant),
              const SizedBox(width: 10),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(d.originalFilename, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600)),
                  Text(d.documentType.replaceAll('_', ' ').toLowerCase(), style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant)),
                ]),
              ),
              Icon(
                d.status == 'VERIFIED' ? Icons.check_circle_rounded : d.status == 'REJECTED' ? Icons.cancel_rounded : Icons.hourglass_bottom_rounded,
                size: 18,
                semanticLabel: d.status == 'VERIFIED' ? 'Verified' : d.status == 'REJECTED' ? 'Rejected' : 'Pending verification',
                color: d.status == 'VERIFIED' ? scheme.primary : d.status == 'REJECTED' ? scheme.error : scheme.tertiary,
              ),
            ]),
          ),
        if (docs.length > 5) Text('Showing 5 of ${docs.length}. See the Documents tab.', style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant)),
    ]);
  }
}

class _HeroPill extends StatelessWidget {
  const _HeroPill({required this.label});
  final String label;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(AppRadii.full),
          border: Border.all(color: Colors.white.withValues(alpha: 0.18)),
        ),
        child: Text(label, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Colors.white.withValues(alpha: 0.92))),
      );
}

class _OverviewField {
  const _OverviewField(this.label, this.value);
  final String label;
  final String? value;
}

/// Icons for the quick-access tiles, by section title.
const _sectionIcons = <String, AppIcon>{
  'Employment': AppIcon.recordEmployment,
  'Assignment': AppIcon.recordAssignment,
  'Attendance': AppIcon.recordAttendance,
  'Compensation': AppIcon.recordCompensation,
  'Salary': AppIcon.recordSalary,
  'Statutory': AppIcon.recordStatutory,
  'Banking': AppIcon.recordBanking,
  'Identity': AppIcon.recordIdentity,
  'Experience': AppIcon.recordExperience,
  'Education': AppIcon.recordEducation,
  'Dependents': AppIcon.recordDependents,
  'Documents': AppIcon.recordDocuments,
};

class _QuickTile extends StatelessWidget {
  const _QuickTile({required this.title, required this.icon, required this.onTap});
  final String title;
  final AppIcon icon;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Semantics(
      button: true,
      label: 'Open $title',
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: onTap,
        child: Container(
          width: 76,
          padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 4),
          decoration: BoxDecoration(
            color: scheme.surfaceContainerLowest,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: scheme.outlineVariant.withValues(alpha: 0.6)),
          ),
          child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
            Container(
              width: 36,
              height: 36,
              decoration: BoxDecoration(color: scheme.primaryContainer.withValues(alpha: 0.55), shape: BoxShape.circle),
              child: AppIconView(icon, size: AppIconSize.md, color: scheme.primary),
            ),
            const SizedBox(height: 6),
            Text(title, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600)),
          ]),
        ),
      ),
    );
  }
}

/// A card that shows its title and a one-line summary and opens to the detail on tap, so the page
/// reads as a short list of areas instead of a wall of fields. The detail stays one tap away.
class _FoldCard extends StatefulWidget {
  const _FoldCard({super.key, required this.title, required this.icon, required this.summary, required this.child, this.initiallyExpanded = false});

  final String title;
  final IconData icon;
  final String summary;
  final Widget child;
  final bool initiallyExpanded;

  @override
  State<_FoldCard> createState() => _FoldCardState();
}

class _FoldCardState extends State<_FoldCard> {
  late bool _open = widget.initiallyExpanded;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return AppCard(
      padding: EdgeInsets.zero,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Semantics(
          button: true,
          expanded: _open,
          label: widget.title,
          child: InkWell(
            borderRadius: BorderRadius.circular(AppRadii.card),
            onTap: () => setState(() => _open = !_open),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              child: Row(children: [
                IconBadge(icon: widget.icon, size: 32),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(widget.title, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                    if (widget.summary.isNotEmpty) Text(widget.summary, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant)),
                  ]),
                ),
                AnimatedRotation(turns: _open ? 0.5 : 0, duration: const Duration(milliseconds: 180), child: AppIconView(AppIcon.expandMore, color: scheme.onSurfaceVariant)),
              ]),
            ),
          ),
        ),
        AnimatedSize(
          duration: const Duration(milliseconds: 180),
          curve: Curves.easeOut,
          alignment: Alignment.topCenter,
          child: _open ? Padding(padding: const EdgeInsets.fromLTRB(14, 0, 14, 14), child: widget.child) : const SizedBox(width: double.infinity),
        ),
      ]),
    );
  }
}

class _OverviewSection extends StatelessWidget {
  const _OverviewSection({super.key, required this.title, required this.icon, required this.fields, required this.summaryOf});

  final String title;
  final IconData icon;
  final List<_OverviewField> fields;

  /// The line under the title while folded.
  final String Function(List<_OverviewField> filled) summaryOf;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final width = (MediaQuery.of(context).size.width - 32 - 28 - 12) / 2;
    final filled = [for (final f in fields) if (f.value != null && f.value!.trim().isNotEmpty) f];
    final summary = summaryOf(filled);
    return _FoldCard(
      title: title,
      icon: icon,
      summary: filled.isEmpty ? 'Not added yet' : summary,
      child: filled.isEmpty
          ? Text('Nothing added yet.', style: TextStyle(color: scheme.onSurfaceVariant))
          : Wrap(spacing: 12, runSpacing: 14, children: [
              for (final field in filled)
                SizedBox(
                  width: width,
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(field.label, style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant)),
                    const SizedBox(height: 2),
                    Text(field.value!, style: const TextStyle(fontWeight: FontWeight.w600)),
                  ]),
                ),
            ]),
    );
  }
}
