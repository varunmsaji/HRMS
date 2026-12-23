import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/api/api_error.dart';
import '../../../core/auth/permissions.dart';
import '../../../core/diagnostics/app_diagnostics.dart';
import '../../../core/forms/form_spec.dart';
import '../../../core/forms/spec_form_screen.dart';
import '../../../core/format.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_widget.dart';
import '../../../core/time.dart';
import '../../../core/widgets/ui.dart';
import '../../attendance/domain/employee_analytics.dart' show tenureLabel;
import '../../attendance/presentation/employee_attendance_panel.dart';
import '../../auth/state/auth_controller.dart';
import '../../leave/data/leave_repository.dart';
import '../../profile/data/employee_repository.dart';
import '../../profile/presentation/employee_documents_panel.dart';
import '../../profile/presentation/employee_overview.dart' show ageOn;
import '../../profile/presentation/employee_record_sections.dart' show openAssignmentChange;
import '../../profile/presentation/profile_screen.dart' show employeeRepositoryProvider;
import '../domain/employee_directory.dart';
import '../domain/employee_forms.dart';
import 'employee_dialogs.dart';
import 'employee_full_record_screen.dart';

// The design's tokens (Krewoxa Mobile): light page, pure white cards with a 1 dp border.
const _page = Color(0xFFF8FAFC);
const _border = Color(0xFFE2E8F0);
const _borderSubtle = Color(0xFFF1F5F9);
const _ink = Color(0xFF0F172A);
const _inkSoft = Color(0xFF475569);

const _payBasisLabels = {'MONTHLY': 'Monthly', 'DAILY_WAGE': 'Daily wage'};
const _workLocationLabels = {'OFFICE': 'Office', 'WFH': 'Work from home', 'HYBRID': 'Hybrid', 'FIELD': 'Field'};

/// One employee. Opens on the Overview (five short cards, then the Full record), with Attendance
/// and Documents beside it. Every other section of the record is behind "Full record".
///
/// Also opened for a person's own record (Profile) and from onboarding, so the header, menu and
/// banners show only what the viewer's permissions allow.
class EmployeeDetailScreen extends ConsumerStatefulWidget {
  const EmployeeDetailScreen({super.key, required this.employee, this.now});
  final Employee employee;

  /// A fixed "now" for tests; the screen otherwise reads the clock.
  final DateTime? now;

  @override
  ConsumerState<EmployeeDetailScreen> createState() => _EmployeeDetailScreenState();
}

class _EmployeeDetailScreenState extends ConsumerState<EmployeeDetailScreen> {
  late Employee _employee = widget.employee;
  bool _busy = false;
  bool _offline = false;
  bool _personalOpen = false;

  EmployeeWorkSummary? _work;
  ApiError? _workError;
  bool _workLoading = true;
  List<LeaveBalance>? _balances;
  LeaveApplication? _nextLeave;

  EmployeeRepository get _repo => ref.read(employeeRepositoryProvider);
  DateTime get _now => widget.now ?? DateTime.now();
  String get _zone => ref.read(authControllerProvider).user?.companyTimezone ?? 'Asia/Kolkata';
  String get _who => _employee.fullName.isEmpty ? _employee.employeeCode : _employee.fullName;

  @override
  void initState() {
    super.initState();
    _loadAll();
  }

  void _toast(String m) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(m)));

  String _explain(Object e) {
    if (e is ApiError) {
      if (e.code == 'STALE_RESOURCE') return 'This employee record was changed by someone else. Reload and try again.';
      if (e.status == 403) return "You don't have permission to do that.";
      return describeApiError(e);
    }
    return 'Something went wrong.';
  }

  /// Notes whether the server could be reached: any answer at all clears the offline notice.
  void _noteReach(Object? error) {
    if (!mounted) return;
    final offline = error is ApiError && error.status == 0;
    if (offline != _offline) setState(() => _offline = offline);
  }

  /// Each piece loads on its own and is left out when the viewer cannot read it, never shown empty.
  void _loadAll() {
    final id = _employee.id;
    final today = businessToday(_zone, now: _now);
    setState(() => _workLoading = true);
    _repo.workSummary(id).then((w) {
      if (mounted && id == _employee.id) setState(() { _work = w; _workError = null; _workLoading = false; });
      _noteReach(null);
    }).catchError((Object e) {
      if (mounted && id == _employee.id) setState(() { _work = null; _workError = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'); _workLoading = false; });
      _noteReach(e);
    });
    final leave = ref.read(leaveRepositoryProvider);
    leave.listLeaveBalances(id).then((b) {
      if (mounted && id == _employee.id) setState(() => _balances = b);
    }).catchError((Object e, StackTrace s) { AppDiagnostics.instance.recordHandled(e, s); });
    leave.listLeaveApplicationsPage(employeeId: id, dateFrom: today, status: 'APPROVED').then((env) {
      final upcoming = env.data.where((a) => a.endDate.compareTo(today) >= 0).toList()..sort((a, b) => a.startDate.compareTo(b.startDate));
      if (mounted && id == _employee.id) setState(() => _nextLeave = upcoming.firstOrNull);
    }).catchError((Object e, StackTrace s) { AppDiagnostics.instance.recordHandled(e, s); });
  }

  Future<void> _reload() async {
    try {
      final latest = await _repo.getEmployee(_employee.id);
      if (mounted) setState(() => _employee = latest);
      _noteReach(null);
    } catch (e, s) {
      AppDiagnostics.instance.recordHandled(e, s);
      _noteReach(e);
    }
    if (mounted) _loadAll();
  }

  Future<void> _edit(String title, FormSpec spec) async {
    final saved = await openSpecForm(
      context,
      title: title,
      spec: spec,
      initial: _employee.raw,
      onSubmit: (payload, changed) async {
        final updated = await _repo.updateEmployee(_employee.id, changed, version: _employee.version);
        if (mounted) setState(() => _employee = updated);
      },
    );
    if (saved && mounted) _toast('Employee saved.');
  }

  Future<void> _run(Future<Employee> Function() call, String done) async {
    setState(() => _busy = true);
    try {
      final updated = await call();
      if (mounted) setState(() => _employee = updated);
      _toast(done);
    } catch (e) {
      _toast(e is ApiError && e.status == 409 ? '${describeApiError(e)} Reloading.' : _explain(e));
      if (e is ApiError && e.status == 409) _reload();
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _deactivate() async {
    final choice = await showDeactivateDialog(context, name: _who, today: businessToday(_zone, now: _now), scheduledDate: _employee.scheduledDeactivationDate);
    if (choice == null || !mounted) return;
    final when = choice.effectiveDate;
    await _run(
      () => _repo.deactivateEmployee(_employee.id, version: _employee.version, effectiveDate: when),
      when == null ? 'Employee deactivated.' : 'Deactivation scheduled for ${formatFullDate(when)}.',
    );
  }

  Future<void> _cancelSchedule() async {
    final yes = await showConfirmDialog(
      context,
      title: 'Cancel the scheduled deactivation?',
      message: '$_who will carry on as an active employee.',
      confirmLabel: 'Cancel deactivation',
      cancelLabel: 'Keep it',
    );
    if (!yes || !mounted) return;
    await _run(() => _repo.cancelScheduledDeactivation(_employee.id, version: _employee.version), 'Scheduled deactivation cancelled.');
  }

  Future<void> _reactivate() async {
    final yes = await showConfirmDialog(context, title: 'Reactivate $_who?', message: 'They will become an active employee again.', confirmLabel: 'Reactivate');
    if (!yes || !mounted) return;
    await _run(() => _repo.updateEmployee(_employee.id, {'is_active': true}, version: _employee.version), 'Employee reactivated.');
  }

  Future<void> _confirmProbation() async {
    final yes = await showConfirmEmploymentDialog(context, name: _who, probationEnd: _work?.probationEndDate);
    if (!yes || !mounted) return;
    await _run(() => _repo.confirmEmployee(_employee.id, version: _employee.version), 'Employee confirmed.');
  }

  Future<void> _invite() async {
    setState(() => _busy = true);
    try {
      final r = await _repo.inviteEmployee(_employee.id);
      final url = r.inviteUrl;
      if (r.emailSent || url == null) {
        _toast(r.emailSent ? 'Invite sent to ${r.email}.' : 'Invite created for ${r.email}, but the email could not be delivered.');
      } else if (mounted) {
        await showInviteLinkDialog(context, name: _who, email: r.email, url: url, onCopied: _toast);
      }
    } on ApiError catch (e) {
      _toast(e.status == 409
          ? 'This employee already has a login account.'
          : e.status == 422
              ? "Can't invite this employee — add a personal email to their profile first."
              : describeApiError(e));
    } catch (_) {
      _toast('Something went wrong.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _launch(Uri uri) async {
    final ok = await launchUrl(uri, mode: LaunchMode.externalApplication).catchError((_) => false);
    if (!ok && mounted) _toast('No app on this phone can open that.');
  }

  Future<void> _changeWork(String? changeType) async {
    final saved = await openAssignmentChange(context, ref, employeeId: _employee.id, changeType: changeType);
    if (saved && mounted) _loadAll();
  }

  Future<void> _openFullRecord() async {
    await Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => EmployeeFullRecordScreen(employee: _employee, onChanged: () { if (mounted) _reload(); })));
  }

  @override
  Widget build(BuildContext context) {
    final permissions = ref.watch(authControllerProvider).user?.permissions ?? const <String>[];
    final e = _employee;
    final can = permissions.contains;
    final scheduled = e.isActive ? e.scheduledDeactivationDate : null;

    final menu = <(String, VoidCallback, {bool danger})>[
      if (can(employeeUpdate)) ('Edit details', () => _edit('Edit employee', employeeSpec), danger: false),
      if (can(employeeInvite)) ('Invite to log in', _invite, danger: false),
      if (can(employeeDeactivate) && !e.isActive) ('Reactivate', _reactivate, danger: false),
      if (can(employeeDeactivate) && e.isActive && scheduled != null) ('Change deactivation date', _deactivate, danger: false),
      if (can(employeeDeactivate) && e.isActive && scheduled != null) ('Cancel scheduled deactivation', _cancelSchedule, danger: false),
      if (can(employeeDeactivate) && e.isActive && scheduled == null) ('Deactivate employee', _deactivate, danger: true),
    ];

    final tabTitles = ['Overview', if (can(attendanceView)) 'Attendance', 'Documents'];
    return DefaultTabController(
      length: tabTitles.length,
      child: Scaffold(
        backgroundColor: _page,
        body: SafeArea(
          top: false,
          child: NestedScrollView(
            headerSliverBuilder: (context, _) => [
              SliverAppBar(
                pinned: true,
                title: Text(_who, maxLines: 1, overflow: TextOverflow.ellipsis),
                actions: [
                  if (menu.isNotEmpty)
                    PopupMenuButton<int>(
                      tooltip: 'More actions',
                      enabled: !_busy,
                      icon: const AppIconView(AppIcon.moreActions),
                      onSelected: (i) => menu[i].$2(),
                      itemBuilder: (_) => [
                        for (var i = 0; i < menu.length; i++)
                          PopupMenuItem<int>(value: i, child: Text(menu[i].$1, style: menu[i].danger ? TextStyle(color: Theme.of(context).colorScheme.error) : null)),
                      ],
                    ),
                ],
              ),
              if (_offline)
                SliverToBoxAdapter(
                  child: Container(
                    key: const Key('offline-notice'),
                    color: const Color(0xFF1E293B),
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                    child: const Row(children: [
                      Expanded(child: Text("You're offline · Showing saved details", style: TextStyle(color: Colors.white, fontSize: 12))),
                      AppIconView(AppIcon.offline, size: AppIconSize.sm, color: Colors.white),
                    ]),
                  ),
                ),
              SliverToBoxAdapter(child: _header(context, permissions)),
              SliverPersistentHeader(
                pinned: true,
                delegate: _TabsHeader(TabBar(tabs: [for (final t in tabTitles) Tab(text: t)])),
              ),
            ],
            body: TabBarView(
              children: [
                RefreshIndicator(onRefresh: _reload, child: _overview(context, permissions)),
                if (can(attendanceView)) EmployeeAttendancePanel(employeeId: e.id, employeeLabel: _who),
                EmployeeDocumentsPanel(employeeId: e.id),
              ],
            ),
          ),
        ),
      ),
    );
  }

  // ---------------------------------------------------------------- header

  Widget _header(BuildContext context, List<String> permissions) {
    final e = _employee;
    final work = _work;
    final role = [work?.designation, work?.department].where((p) => p != null && p.isNotEmpty).join(' · ');
    final tenure = work?.joiningDate == null ? null : tenureLabel(work!.joiningDate!, _now);
    final scheduled = e.isActive ? e.scheduledDeactivationDate : null;
    final photoUrl = e.raw['photo_url'] as String?;
    final mobile = e.personalMobile?.trim() ?? '';
    final email = e.personalEmail?.trim() ?? '';
    final wa = whatsappNumber(mobile);

    final (statusLabel, statusTone) = !e.isActive
        ? ('Inactive', Tone.neutral)
        : scheduled != null
            ? ('Deactivating', Tone.warning)
            : (humanize(e.status), toneForStatus(e.status));

    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Container(
          key: const Key('employee-hero'),
          clipBehavior: Clip.antiAlias,
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: _border)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            // The colour fills only the top band; grey once the record is inactive.
            Stack(clipBehavior: Clip.none, children: [
              Container(
                key: const Key('hero-banner'),
                height: 56,
                padding: const EdgeInsets.symmetric(horizontal: 16),
                alignment: Alignment.centerRight,
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: e.isActive ? const [Color(0xFF3B82F6), Color(0xFF60A5FA)] : const [Color(0xFF475569), Color(0xFF334155)],
                  ),
                ),
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
                  decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(6), border: Border.all(color: const Color(0xFFBFDBFE))),
                  child: Text(e.employeeCode, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF1D4ED8), fontFeatures: [FontFeature.tabularFigures()])),
                ),
              ),
              Positioned(
                left: 16,
                top: 28,
                child: Container(
                  padding: const EdgeInsets.all(2),
                  decoration: const BoxDecoration(color: Colors.white, shape: BoxShape.circle),
                  child: (photoUrl != null && photoUrl.isNotEmpty)
                      ? ClipOval(child: Image.network(photoUrl, width: 56, height: 56, fit: BoxFit.cover, errorBuilder: (_, __, ___) => InitialsAvatar(name: _who, size: 56)))
                      : InitialsAvatar(name: _who, size: 56),
                ),
              ),
            ]),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 14),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Padding(
                  padding: const EdgeInsets.only(left: 72),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(_who, maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: _ink, height: 1.25)),
                    if (role.isNotEmpty) Text(role, maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: _inkSoft)),
                  ]),
                ),
                const SizedBox(height: 12),
                const Divider(height: 1, color: _borderSubtle),
                const SizedBox(height: 10),
                Wrap(spacing: 6, runSpacing: 6, children: [
                  StatusChip(label: statusLabel, tone: statusTone),
                  if (work?.manager != null) _pill('Reports to ${work!.manager!.name}'),
                  if (work?.joiningDate != null) _pill(tenure == null ? 'Joined ${formatFullDate(work!.joiningDate!)}' : 'Joined ${formatFullDate(work!.joiningDate!)} · $tenure'),
                ]),
              ]),
            ),
          ]),
        ),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(child: _ContactButton(key: const Key('action-call'), icon: AppIcon.contactCall, label: 'Call', hint: 'No mobile number on record', onTap: mobile.isEmpty ? null : () => _launch(Uri(scheme: 'tel', path: mobile.replaceAll(' ', ''))))),
          const SizedBox(width: 8),
          Expanded(child: _ContactButton(key: const Key('action-whatsapp'), icon: AppIcon.contactChat, label: 'WhatsApp', hint: 'No mobile number on record', onTap: wa == null ? null : () => _launch(Uri.parse('https://wa.me/$wa')))),
          const SizedBox(width: 8),
          Expanded(child: _ContactButton(key: const Key('action-email'), icon: AppIcon.contactMail, label: 'Email', hint: 'No email on record', onTap: email.isEmpty ? null : () => _launch(Uri(scheme: 'mailto', path: email)))),
        ]),
        if (e.status == 'PROBATION' && e.isActive) ...[
          const SizedBox(height: 12),
          _banner(
            key: const Key('probation-banner'),
            text: _work?.probationEndDate == null ? 'On probation' : 'Probation ends ${formatFullDate(_work!.probationEndDate!)}',
            actions: [
              if (permissions.contains(employeeConfirm)) FilledButton(style: FilledButton.styleFrom(minimumSize: const Size(48, 48), backgroundColor: const Color(0xFFD97706)), onPressed: _busy ? null : _confirmProbation, child: const Text('Confirm employment')),
            ],
          ),
        ],
        if (scheduled != null) ...[
          const SizedBox(height: 12),
          _banner(
            key: const Key('deactivation-banner'),
            text: 'Deactivating on ${formatFullDate(scheduled)}',
            actions: [
              if (permissions.contains(employeeDeactivate)) ...[
                TextButton(style: TextButton.styleFrom(minimumSize: const Size(48, 48)), onPressed: _busy ? null : _deactivate, child: const Text('Change')),
                TextButton(style: TextButton.styleFrom(minimumSize: const Size(48, 48), foregroundColor: const Color(0xFFB91C1C)), onPressed: _busy ? null : _cancelSchedule, child: const Text('Cancel')),
              ],
            ],
          ),
        ],
      ]),
    );
  }

  Widget _pill(String text) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(999), border: Border.all(color: _border)),
        child: Text(text, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500, color: _ink)),
      );

  Widget _banner({required Key key, required String text, required List<Widget> actions}) => Container(
        key: key,
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(color: const Color(0xFFFFFBEB), borderRadius: BorderRadius.circular(8), border: Border.all(color: const Color(0xFFFCD34D))),
        child: Wrap(alignment: WrapAlignment.spaceBetween, crossAxisAlignment: WrapCrossAlignment.center, spacing: 8, children: [
          Text(text, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF451A03))),
          if (actions.isNotEmpty) Wrap(crossAxisAlignment: WrapCrossAlignment.center, children: actions),
        ]),
      );

  // -------------------------------------------------------------- overview

  Widget _overview(BuildContext context, List<String> permissions) {
    final canEdit = permissions.contains(employeeUpdate);
    final canChangeWork = permissions.contains(employeeTransfer) || permissions.contains(employeePromote);
    final records = fullRecordCount(permissions);
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
      children: [
        _workCard(context, canChangeWork),
        if (_balances != null) ...[const SizedBox(height: 12), _leaveCard(context)],
        const SizedBox(height: 12),
        _contactCard(context, canEdit),
        const SizedBox(height: 12),
        _emergencyCard(context, canEdit),
        const SizedBox(height: 12),
        _personalCard(context, canEdit),
        if (records > 0) ...[
          const SizedBox(height: 12),
          InkWell(
            key: const Key('full-record-card'),
            borderRadius: BorderRadius.circular(8),
            onTap: _openFullRecord,
            child: Container(
              constraints: const BoxConstraints(minHeight: 64),
              padding: const EdgeInsets.all(16),
              decoration: _cardDecoration(),
              child: Row(children: [
                AppIconView(AppIcon.folder, size: AppIconSize.lg, color: Theme.of(context).colorScheme.primary),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Text('Full record', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: _ink)),
                    Text('$records ${records == 1 ? 'section' : 'sections'} · Employment, Pay, Statutory, Identity', style: const TextStyle(fontSize: 12, color: _inkSoft)),
                  ]),
                ),
                const AppIconView(AppIcon.chevronRight, size: AppIconSize.lg, color: _inkSoft),
              ]),
            ),
          ),
        ],
      ],
    );
  }

  BoxDecoration _cardDecoration() => BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: _border));

  /// A white bordered card with an icon + title row (and an optional trailing widget).
  Widget _card(BuildContext context, {Key? key, required AppIcon icon, required String title, Widget? trailing, required Widget child, bool accentTop = false}) {
    return Container(
      key: key,
      clipBehavior: Clip.antiAlias,
      decoration: _cardDecoration(),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        // The accent is a strip inside the card: a border can't be one colour on one edge and round.
        if (accentTop) Container(height: 3, color: const Color(0xFF3B82F6)),
        Container(
          constraints: const BoxConstraints(minHeight: 48),
          padding: const EdgeInsets.fromLTRB(16, 4, 8, 4),
          decoration: const BoxDecoration(border: Border(bottom: BorderSide(color: _borderSubtle))),
          child: Row(children: [
            AppIconView(icon, size: AppIconSize.md, color: Theme.of(context).colorScheme.primary),
            const SizedBox(width: 8),
            Expanded(child: Text(title, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: _ink))),
            if (trailing != null) trailing,
          ]),
        ),
        child,
      ]),
    );
  }

  Widget _editButton(String label, VoidCallback onTap, {Key? key}) => Semantics(
        label: label,
        button: true,
        excludeSemantics: true,
        child: TextButton.icon(
          key: key,
          style: TextButton.styleFrom(minimumSize: const Size(48, 48), padding: const EdgeInsets.symmetric(horizontal: 12)),
          onPressed: _busy ? null : onTap,
          icon: const AppIconView(AppIcon.edit, size: AppIconSize.sm),
          label: const Text('Edit'),
        ),
      );

  Widget _kv(String label, String? value, {Widget? valueWidget}) {
    final has = value != null && value.trim().isNotEmpty;
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 10),
      decoration: const BoxDecoration(border: Border(bottom: BorderSide(color: _borderSubtle))),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Expanded(flex: 2, child: Text(label, style: const TextStyle(fontSize: 12, color: _inkSoft))),
        const SizedBox(width: 12),
        Expanded(
          flex: 3,
          child: Align(
            alignment: Alignment.centerRight,
            child: valueWidget ?? Text(has ? value : 'Not set', textAlign: TextAlign.right, style: TextStyle(fontSize: 14, fontWeight: has ? FontWeight.w600 : FontWeight.w400, color: has ? _ink : const Color(0xFF94A3B8))),
          ),
        ),
      ]),
    );
  }

  Widget _workCard(BuildContext context, bool canChangeWork) {
    final scheme = Theme.of(context).colorScheme;
    final work = _work;
    final payBasis = work?.payBasis;
    Widget body;
    if (_workLoading) {
      body = const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator(strokeWidth: 2, key: Key('overview-work-loading'))));
    } else if (_workError != null || work == null) {
      body = Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(
            _workError?.status == 403 ? "You do not have permission to view this employee's work information." : (_workError == null ? 'Could not load work information.' : describeApiError(_workError!)),
            key: const Key('overview-work-error'),
            style: TextStyle(color: scheme.error),
          ),
          if (_workError?.status != 403) TextButton(onPressed: _loadAll, child: const Text('Try again')),
        ]),
      );
    } else {
      final place = [work.branch, work.workLocationType == null ? null : (_workLocationLabels[work.workLocationType] ?? work.workLocationType)].where((p) => p != null && p.isNotEmpty).join(' · ');
      body = Column(key: const Key('overview-work'), children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16),
          child: Column(children: [
            _kv('Designation', work.designation),
            _kv('Department', work.department),
            _kv('Manager', work.manager?.name),
            _kv('Shift', work.shift),
            _kv('Branch & location', place),
            _kv('Joined', work.joiningDate == null ? null : formatFullDate(work.joiningDate!)),
          ]),
        ),
        if (work.employment == null)
          const Padding(
            padding: EdgeInsets.fromLTRB(16, 8, 16, 0),
            child: Text('This employee has no employment record yet. Add one from Full record.', key: Key('overview-no-employment'), style: TextStyle(fontSize: 12, color: _inkSoft)),
          ),
        if (canChangeWork)
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
            child: Row(children: [
              Expanded(child: OutlinedButton(key: const Key('overview-change-shift'), style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(48)), onPressed: _busy ? null : () => _changeWork('SHIFT_CHANGE'), child: const Text('Change shift', textAlign: TextAlign.center))),
              const SizedBox(width: 8),
              Expanded(child: FilledButton(key: const Key('overview-change-assignment'), style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)), onPressed: _busy ? null : () => _changeWork(null), child: const Text('Change assignment', textAlign: TextAlign.center))),
            ]),
          )
        else
          const SizedBox(height: 8),
      ]);
    }
    return _card(
      context,
      key: const Key('work-card'),
      icon: AppIcon.workRole,
      title: 'Work',
      accentTop: true,
      trailing: payBasis == null ? null : _pill(_payBasisLabels[payBasis] ?? humanize(payBasis)),
      child: body,
    );
  }

  Widget _leaveCard(BuildContext context) {
    final balances = _balances!;
    final next = _nextLeave;
    final pending = balances.fold<num>(0, (n, b) => n + b.reservedBalance);
    final shown = balances.take(4).toList();
    return _card(
      context,
      key: const Key('leave-card'),
      icon: AppIcon.eventAvailable,
      title: 'Leave',
      accentTop: true,
      trailing: pending > 0
          ? Container(
              margin: const EdgeInsets.only(right: 8),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
              decoration: BoxDecoration(color: const Color(0xFFFFFBEB), borderRadius: BorderRadius.circular(999), border: Border.all(color: const Color(0xFFFCD34D))),
              child: Text('${formatLeaveDays(pending)} pending', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF92400E))),
            )
          : null,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          if (balances.isEmpty)
            const Text('No balance-tracked leave types.', style: TextStyle(color: _inkSoft))
          else
            LayoutBuilder(builder: (context, c) {
              final w = (c.maxWidth - 12) / 2;
              return Wrap(spacing: 12, runSpacing: 12, children: [
                for (final b in shown)
                  Container(
                    width: w,
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(border: Border.all(color: _border), borderRadius: BorderRadius.circular(8)),
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(formatLeaveDays(b.balance), style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: _ink)),
                      Text(b.leaveTypeName, maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: _ink)),
                      if (b.reservedBalance > 0) Text('${formatLeaveDays(b.reservedBalance)} pending', style: const TextStyle(fontSize: 12, color: Color(0xFF92400E))),
                    ]),
                  ),
              ]);
            }),
          if (balances.length > shown.length) Padding(padding: const EdgeInsets.only(top: 8), child: Text('+${balances.length - shown.length} more leave types', style: const TextStyle(fontSize: 12, color: _inkSoft))),
          if (next != null) ...[
            const SizedBox(height: 12),
            const Divider(height: 1, color: _borderSubtle),
            const SizedBox(height: 10),
            Row(children: [
              const AppIconView(AppIcon.calendarMonth, size: AppIconSize.sm, color: _ink),
              const SizedBox(width: 6),
              const Expanded(child: Text('Next leave', style: TextStyle(fontSize: 12, color: _inkSoft))),
              Text(formatDateRange(next.startDate, next.endDate, now: _now, alwaysYear: true), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: _ink)),
            ]),
          ],
        ]),
      ),
    );
  }

  Widget _contactCard(BuildContext context, bool canEdit) {
    final e = _employee;
    final mobile = e.personalMobile?.trim() ?? '';
    final email = e.personalEmail?.trim() ?? '';
    final address = [e.presentAddressLine1, e.presentAddressLine2, e.presentCity, e.presentStateCode, e.presentPincode]
        .where((p) => p != null && p.trim().isNotEmpty)
        .map((p) => p!.trim())
        .join(', ');
    Widget row(AppIcon icon, String text, {VoidCallback? onTap, String? label}) => InkWell(
          onTap: onTap,
          child: Container(
            constraints: const BoxConstraints(minHeight: 48),
            padding: const EdgeInsets.symmetric(vertical: 10),
            decoration: const BoxDecoration(border: Border(bottom: BorderSide(color: _borderSubtle))),
            child: Row(children: [
              AppIconView(icon, size: AppIconSize.smPlus, color: _inkSoft),
              const SizedBox(width: 10),
              Expanded(child: Text(text, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: _ink))),
              if (onTap != null) const AppIconView(AppIcon.chevronRight, size: AppIconSize.smPlus, color: Color(0xFF94A3B8)),
            ]),
          ),
        );
    final nothing = mobile.isEmpty && email.isEmpty && address.isEmpty;
    return _card(
      context,
      key: const Key('contact-card'),
      icon: AppIcon.contactDetails,
      title: 'Contact',
      trailing: canEdit ? _editButton('Edit contact', () => _edit('Edit contact', employeeContactSpec), key: const Key('edit-contact')) : null,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16),
        child: nothing
            ? const Padding(padding: EdgeInsets.symmetric(vertical: 14), child: Text('Nothing added yet.', style: TextStyle(color: _inkSoft)))
            : Column(children: [
                if (mobile.isNotEmpty) row(AppIcon.contactCall, formatMobile(mobile), onTap: () => _launch(Uri(scheme: 'tel', path: mobile.replaceAll(' ', '')))),
                if (email.isNotEmpty) row(AppIcon.contactMail, email, onTap: () => _launch(Uri(scheme: 'mailto', path: email))),
                if (address.isNotEmpty) row(AppIcon.location, address, onTap: () => _launch(Uri.parse('geo:0,0?q=${Uri.encodeComponent(address)}'))),
              ]),
      ),
    );
  }

  Widget _emergencyCard(BuildContext context, bool canEdit) {
    final e = _employee;
    final name = e.emergencyContactName?.trim() ?? '';
    final rel = e.emergencyContactRelationship?.trim() ?? '';
    final phone = e.emergencyContactPhone?.trim() ?? '';
    return _card(
      context,
      key: const Key('emergency-card'),
      icon: AppIcon.emergencyContact,
      title: 'Emergency contact',
      trailing: canEdit ? _editButton('Edit emergency contact', () => _edit('Edit emergency contact', employeeEmergencySpec), key: const Key('edit-emergency')) : null,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: name.isEmpty && phone.isEmpty
            ? const Text('Nothing added yet.', style: TextStyle(color: _inkSoft))
            : Row(children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Wrap(spacing: 8, runSpacing: 4, crossAxisAlignment: WrapCrossAlignment.center, children: [
                      if (name.isNotEmpty) Text(name, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: _ink)),
                      if (rel.isNotEmpty) _pill(rel),
                    ]),
                    if (phone.isNotEmpty) Text(formatMobile(phone), style: const TextStyle(fontSize: 12, color: _inkSoft)),
                  ]),
                ),
                if (phone.isNotEmpty)
                  OutlinedButton.icon(
                    key: const Key('call-emergency'),
                    style: OutlinedButton.styleFrom(minimumSize: const Size(48, 48)),
                    onPressed: () => _launch(Uri(scheme: 'tel', path: phone.replaceAll(' ', ''))),
                    icon: const AppIconView(AppIcon.contactCall, size: AppIconSize.smPlus),
                    label: const Text('Call'),
                  ),
              ]),
      ),
    );
  }

  Widget _personalCard(BuildContext context, bool canEdit) {
    final e = _employee;
    final age = e.dateOfBirth == null ? null : ageOn(e.dateOfBirth!, _now);
    return Container(
      key: const Key('personal-card'),
      clipBehavior: Clip.antiAlias,
      decoration: _cardDecoration(),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        InkWell(
          key: const Key('personal-toggle'),
          onTap: () => setState(() => _personalOpen = !_personalOpen),
          child: Container(
            constraints: const BoxConstraints(minHeight: 56),
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: Row(children: [
              AppIconView(AppIcon.person, size: AppIconSize.md, color: Theme.of(context).colorScheme.primary),
              const SizedBox(width: 10),
              const Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('Personal', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: _ink)),
                  Text('Date of birth, blood group, nationality', style: TextStyle(fontSize: 12, color: _inkSoft)),
                ]),
              ),
              AppIconView(_personalOpen ? AppIcon.expandLess : AppIcon.expandMore, size: AppIconSize.lg, color: _inkSoft),
            ]),
          ),
        ),
        if (_personalOpen)
          Container(
            decoration: const BoxDecoration(border: Border(top: BorderSide(color: _borderSubtle))),
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Column(children: [
              if (canEdit) Align(alignment: Alignment.centerRight, child: _editButton('Edit personal details', () => _edit('Edit personal details', employeePersonalSpec), key: const Key('edit-personal'))),
              _kv('Date of birth', e.dateOfBirth == null ? null : (age == null ? formatFullDate(e.dateOfBirth!) : '${formatFullDate(e.dateOfBirth!)} (${age}y)')),
              _kv('Gender', e.gender),
              _kv('Marital status', e.maritalStatus),
              _kv('Blood group', e.bloodGroup),
              _kv('Nationality', e.nationality),
            ]),
          ),
      ]),
    );
  }
}

/// One of the three contact actions: icon over label, so all three fit side by side on a 320 dp
/// phone at large text. Disabled, with a spoken reason, when the number or address is missing.
class _ContactButton extends StatelessWidget {
  const _ContactButton({super.key, required this.icon, required this.label, required this.hint, required this.onTap});
  final AppIcon icon;
  final String label;
  final String hint;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final enabled = onTap != null;
    final color = enabled ? _ink : const Color(0xFF94A3B8);
    return Semantics(
      button: true,
      enabled: enabled,
      label: enabled ? label : '$label. $hint',
      excludeSemantics: true,
      child: Tooltip(
        message: enabled ? '' : hint,
        child: Material(
          color: Colors.white,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8), side: const BorderSide(color: _border)),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: onTap,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 56),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 6),
                child: Column(mainAxisSize: MainAxisSize.min, mainAxisAlignment: MainAxisAlignment.center, children: [
                  AppIconView(icon, size: AppIconSize.md, color: enabled ? Theme.of(context).colorScheme.primary : color),
                  const SizedBox(height: 2),
                  FittedBox(fit: BoxFit.scaleDown, child: Text(label, maxLines: 1, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: color))),
                ]),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _TabsHeader extends SliverPersistentHeaderDelegate {
  _TabsHeader(this.tabs);
  final TabBar tabs;

  @override
  double get minExtent => tabs.preferredSize.height;
  @override
  double get maxExtent => tabs.preferredSize.height;

  @override
  Widget build(BuildContext context, double shrinkOffset, bool overlapsContent) => Container(
        decoration: const BoxDecoration(color: Colors.white, border: Border.symmetric(horizontal: BorderSide(color: _border))),
        child: tabs,
      );

  @override
  bool shouldRebuild(covariant _TabsHeader old) => true;
}
