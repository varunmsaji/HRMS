import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/diagnostics/app_diagnostics.dart';
import '../../../core/format.dart';
import '../../../core/theme/employee_tokens.dart';
import '../../../core/widgets/employee/layout.dart';
import '../../../core/widgets/employee/status_map.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/widgets/ui.dart' show humanize, initialsOf;
import '../../attendance/domain/employee_analytics.dart' show tenureLabel;
import '../data/employee_repository.dart';
import 'employee_overview.dart' show ageOn;
import 'profile_screen.dart' show employeeRepositoryProvider;

const _workLocationLabels = {'OFFICE': 'Office', 'WFH': 'Work from home', 'HYBRID': 'Hybrid', 'FIELD': 'Field'};
const _payBasisLabels = {'MONTHLY': 'Monthly salaried', 'DAILY_WAGE': 'Daily wage'};

/// The employee record's lifecycle status as a chip (`PRE_JOINING` → `PROBATION` → `ACTIVE` →
/// `ON_NOTICE` → …).
EmployeeStatus employeeLifecycleStatus(String status) {
  final (kind, label) = switch (status.toUpperCase()) {
    'ACTIVE' => (StatusKind.success, 'Active'),
    'PROBATION' => (StatusKind.info, 'On probation'),
    'ON_NOTICE' => (StatusKind.warning, 'On notice'),
    'PRE_JOINING' => (StatusKind.neutral, 'Pre-joining'),
    _ => (StatusKind.neutral, humanize(status)),
  };
  return (kind: kind, label: label, glyph: glyphFor(kind));
}

/// A stored code (`FEMALE`, `O_POSITIVE`) reads as words; free text ("B+", "Indian") is left as typed.
String _readable(String value) => RegExp(r'^[A-Z][A-Z_]{2,}$').hasMatch(value) ? humanize(value) : value;

bool _has(String? v) => v != null && v.trim().isNotEmpty;

/// My Profile (spec S21): who I am at work, then personal and contact facts, then a way into the
/// longer record. Built from the employee components: one white group per section on the canvas,
/// label-left/value-right rows, and every empty value left out instead of "Not set".
///
/// The manager view keeps [EmployeeOverview]; this view is read-only and the employee's own.
class MyProfileView extends ConsumerStatefulWidget {
  const MyProfileView({super.key, required this.employee, required this.onOpenRecords, required this.onSignOut, this.now});

  final Employee employee;
  final VoidCallback onOpenRecords;
  final VoidCallback onSignOut;

  /// The current instant, for the age and time with the company (tests pin it).
  final DateTime? now;

  @override
  ConsumerState<MyProfileView> createState() => _MyProfileViewState();
}

class _MyProfileViewState extends ConsumerState<MyProfileView> {
  EmployeeWorkSummary? _work;
  bool _workLoading = true;

  Employee get _e => widget.employee;
  DateTime get _now => widget.now ?? DateTime.now();

  @override
  void initState() {
    super.initState();
    _loadWork();
  }

  @override
  void didUpdateWidget(MyProfileView old) {
    super.didUpdateWidget(old);
    // A pull-to-refresh hands in a new Employee; the work facts refresh with it.
    if (!identical(old.employee, widget.employee)) _loadWork();
  }

  /// Work facts are a bonus: if they cannot be read the section is left out, not shown as an error.
  void _loadWork() {
    final id = _e.id;
    setState(() => _workLoading = true);
    ref.read(employeeRepositoryProvider).workSummary(id).then((w) {
      if (mounted && id == _e.id) setState(() { _work = w; _workLoading = false; });
    }).catchError((Object e, StackTrace s) {
      AppDiagnostics.instance.recordHandled(e, s);
      if (mounted && id == _e.id) setState(() { _work = null; _workLoading = false; });
    });
  }

  @override
  Widget build(BuildContext context) {
    final work = _work;
    final age = _e.dateOfBirth == null ? null : ageOn(_e.dateOfBirth!, _now);
    final legalName = [_e.firstName, _e.middleName, _e.lastName].where(_has).join(' ');
    final shownName = _e.fullName.isEmpty ? _e.employeeCode : _e.fullName;

    final workFacts = <(String, String?)>[
      if (work != null) ...[
        ('Manager', work.manager?.name),
        ('Shift', work.shift),
        ('Branch', work.branch),
        ('Work location', work.workLocationType == null ? null : (_workLocationLabels[work.workLocationType] ?? humanize(work.workLocationType!))),
        ('Joined', work.joiningDate == null ? null : formatFullDate(work.joiningDate!)),
        ('Time here', work.joiningDate == null ? null : tenureLabel(work.joiningDate!, _now)),
        // Only while it still matters: once confirmed, a past probation date is history.
        if (_e.status.toUpperCase() == 'PROBATION') ('Probation ends', work.probationEndDate == null ? null : formatFullDate(work.probationEndDate!)),
        ('Pay basis', work.payBasis == null ? null : (_payBasisLabels[work.payBasis] ?? humanize(work.payBasis!))),
      ],
    ];
    final personal = <(String, String?)>[
      if (legalName.isNotEmpty && legalName != shownName) ('Legal name', legalName),
      ('Date of birth', _e.dateOfBirth == null ? null : '${formatFullDate(_e.dateOfBirth!)}${age != null ? ' · $age yrs' : ''}'),
      ('Gender', _e.gender),
      ('Marital status', _e.maritalStatus),
      ('Blood group', _e.bloodGroup),
      ('Nationality', _e.nationality),
    ];
    final contact = <(String, String?)>[
      ('Mobile', _e.personalMobile),
      ('Email', _e.personalEmail),
    ];
    final address = [
      _e.presentAddressLine1,
      _e.presentAddressLine2,
      [_e.presentCity, _e.presentStateCode].where(_has).join(', '),
      [_e.presentPincode, _e.presentCountryCode].where(_has).join(' · '),
    ].where(_has).map((p) => p!.trim()).toList();
    final hasEmergency = _has(_e.emergencyContactName) || _has(_e.emergencyContactPhone);
    final emergencyCaption = [
      if (_has(_e.emergencyContactRelationship)) _readable(_e.emergencyContactRelationship!.trim()),
      if (_has(_e.emergencyContactName) && _has(_e.emergencyContactPhone)) _e.emergencyContactPhone!.trim(),
    ].join(' · ');

    return ListView(
      key: const Key('my-profile'),
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 32),
      children: [
        _IdentityCard(employee: _e, name: shownName, role: [work?.designation, work?.department].where(_has).join(' · ')),
        if (_workLoading) ...[
          const SizedBox(height: 16),
          const _SectionCard(title: 'Job details', children: [_RowSkeleton(), _RowSkeleton(), _RowSkeleton()]),
        ] else if (workFacts.any((f) => _has(f.$2))) ...[
          const SizedBox(height: 16),
          _SectionCard(key: const Key('my-profile-work'), title: 'Job details', children: [for (final f in workFacts) if (_has(f.$2)) _fact(f.$1, f.$2!.trim())]),
        ],
        if (personal.any((f) => _has(f.$2))) ...[
          const SizedBox(height: 16),
          _SectionCard(key: const Key('my-profile-personal'), title: 'Personal details', children: [for (final f in personal) if (_has(f.$2)) _fact(f.$1, f.$2!.trim())]),
        ],
        if (contact.any((f) => _has(f.$2)) || address.isNotEmpty) ...[
          const SizedBox(height: 16),
          _SectionCard(key: const Key('my-profile-contact'), title: 'Contact', children: [
            for (final f in contact)
              if (_has(f.$2)) _fact(f.$1, f.$2!.trim()),
            if (address.isNotEmpty) _AddressRow(lines: address),
          ]),
        ],
        if (hasEmergency) ...[
          const SizedBox(height: 16),
          _SectionCard(key: const Key('my-profile-emergency'), title: 'Emergency contact', children: [
            _fact(_has(_e.emergencyContactName) ? _e.emergencyContactName!.trim() : 'Phone', emergencyCaption.isEmpty ? (_has(_e.emergencyContactName) ? '' : _e.emergencyContactPhone!.trim()) : emergencyCaption),
          ]),
        ],
        Padding(
          padding: const EdgeInsets.fromLTRB(4, 12, 4, 0),
          child: Text(
            'Something missing or out of date? Ask HR to update your record.',
            key: const Key('my-profile-hr-note'),
            style: const TextStyle(fontSize: 12, color: Sp.slate500),
          ),
        ),
        const SizedBox(height: 16),
        _SectionCard(title: 'Records', children: [
          EmployeeListRow(
            key: const Key('my-profile-records'),
            leading: const _RowIcon(Icons.folder_open_outlined),
            title: 'Employment records',
            caption: 'Statutory, bank, documents, and history.',
            onTap: widget.onOpenRecords,
          ),
        ]),
        const SizedBox(height: 24),
        EmployeeListGroup(children: [
          _SignOutRow(onTap: widget.onSignOut),
        ]),
      ],
    );
  }

  /// Full width, so that at large text the stacked label and value sit at the left edge instead of
  /// being centred in the group.
  Widget _fact(String label, String value) => _FactRow(label: label, value: _readable(value));
}

/// Avatar, name, role line and status: a white sheet, no gradient (design system §6).
class _IdentityCard extends StatelessWidget {
  const _IdentityCard({required this.employee, required this.name, required this.role});

  final Employee employee;
  final String name;
  final String role;

  @override
  Widget build(BuildContext context) {
    final photoUrl = employee.raw['photo_url'] as String?;
    final avatar = Container(
      width: 64,
      height: 64,
      alignment: Alignment.center,
      decoration: const BoxDecoration(shape: BoxShape.circle, color: Color(0x1A2563EB)),
      child: Text(initialsOf(name), style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: Sp.primary, letterSpacing: -0.3)),
    );
    final status = employeeLifecycleStatus(employee.status);
    return Container(
      key: const Key('my-profile-identity'),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: Sp.border)),
      child: Row(children: [
        ExcludeSemantics(
          child: (photoUrl != null && photoUrl.isNotEmpty)
              ? ClipOval(child: Image.network(photoUrl, width: 64, height: 64, fit: BoxFit.cover, errorBuilder: (_, __, ___) => avatar))
              : avatar,
        ),
        const SizedBox(width: 16),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Expanded(child: Text(name, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: Sp.ink))),
              const SizedBox(width: 8),
              Wrap(spacing: 6, runSpacing: 6, children: [
                SpChip(label: status.label),
                if (!employee.isActive) const SpChip(label: 'Inactive'),
              ]),
            ]),
            if (role.isNotEmpty) ...[
              const SizedBox(height: 2),
              Text(role, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: Color(0xFF475569))),
            ],
            const SizedBox(height: 4),
            Text(employee.employeeCode, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: Sp.slate500)),
          ]),
        ),
      ]),
    );
  }
}

/// A white card with an uppercase band title and rows separated by hairlines (Stitch "My profile").
class _SectionCard extends StatelessWidget {
  const _SectionCard({super.key, required this.title, required this.children});
  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Container(
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: Sp.border)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            decoration: const BoxDecoration(color: Color(0xB3F8FAFC), border: Border(bottom: BorderSide(color: Sp.border))),
            child: Text(title.toUpperCase(), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 0.6, color: Color(0xFF334155))),
          ),
          for (var i = 0; i < children.length; i++) ...[if (i > 0) const Divider(height: 1, color: Sp.divider), children[i]],
        ]),
      );
}

class _FactRow extends StatelessWidget {
  const _FactRow({required this.label, required this.value});
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Semantics(
        container: true,
        label: '$label, $value',
        excludeSemantics: true,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 48),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
            child: Row(crossAxisAlignment: CrossAxisAlignment.center, children: [
              Flexible(flex: 2, child: Text(label, style: const TextStyle(fontSize: 14, color: Sp.slate500))),
              const SizedBox(width: 16),
              Expanded(flex: 3, child: Text(value, textAlign: TextAlign.right, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: Sp.ink))),
            ]),
          ),
        ),
      );
}

class _RowSkeleton extends StatelessWidget {
  const _RowSkeleton();
  @override
  Widget build(BuildContext context) => const Padding(
        padding: EdgeInsets.symmetric(horizontal: 16, vertical: 17),
        child: Row(children: [SkeletonBlock(width: 110), Spacer(), SkeletonBlock(width: 90)]),
      );
}

/// The address as one paragraph under its label, not six one-word fields.
class _AddressRow extends StatelessWidget {
  const _AddressRow({required this.lines});
  final List<String> lines;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      container: true,
      label: 'Address, ${lines.join(', ')}',
      excludeSemantics: true,
      child: Container(
        width: double.infinity,
        key: const Key('my-profile-address'),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Text('Address', style: TextStyle(fontSize: 14, color: Sp.slate500)),
          const SizedBox(height: 4),
          Text(lines.join('\n'), style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: Sp.ink, height: 1.45)),
        ]),
      ),
    );
  }
}

class _RowIcon extends StatelessWidget {
  const _RowIcon(this.icon);
  final IconData icon;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(child: Icon(icon, size: 22, color: EmployeeTokens.of(context).inkSecondary));
}

/// Sign out as a row in its own group, in the danger text colour (it asks to confirm).
class _SignOutRow extends StatelessWidget {
  const _SignOutRow({required this.onTap});
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final color = EmployeeTokens.of(context).dangerText;
    return Semantics(
      button: true,
      child: InkWell(
        key: const Key('my-profile-sign-out'),
        onTap: onTap,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 56),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            child: Row(children: [
              ExcludeSemantics(child: Icon(Icons.logout_rounded, size: 22, color: color)),
              const SizedBox(width: 12),
              Text('Sign out', style: Theme.of(context).textTheme.bodyLarge?.copyWith(color: color, fontWeight: FontWeight.w600)),
            ]),
          ),
        ),
      ),
    );
  }
}

