import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_error.dart';
import '../../../core/auth/permissions.dart';
import '../../../core/diagnostics/app_diagnostics.dart';
import '../../../core/export/csv_export.dart';
import '../../../core/forms/spec_form_screen.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_set.dart';
import '../../../core/icons/app_icon_widget.dart';
import '../../../core/widgets/ui.dart';
import '../../auth/state/auth_controller.dart';
import '../../profile/data/employee_repository.dart';
import '../../profile/presentation/profile_screen.dart' show employeeRepositoryProvider;
import '../domain/employee_directory.dart';
import '../domain/employee_forms.dart';
import 'employee_detail_screen.dart';

export 'employee_detail_screen.dart' show EmployeeDetailScreen;

const _pageBg = Color(0xFFF8FAFC);
const _border = Color(0xFFE2E8F0);
const _ink = Color(0xFF0F172A);
const _inkSoft = Color(0xFF475569);

/// Employee directory — mirrors `apps/web/src/app/app/employees/page.tsx`, trimmed for a phone: a
/// search, one row of status chips, a quiet headline, and the people grouped by first letter.
class EmployeesScreen extends ConsumerStatefulWidget {
  const EmployeesScreen({super.key});

  @override
  ConsumerState<EmployeesScreen> createState() => _EmployeesScreenState();
}

class _EmployeesScreenState extends ConsumerState<EmployeesScreen> {
  final _search = TextEditingController();
  Timer? _debounce;
  List<Employee> _items = const [];
  bool _hasNext = false;
  bool _loading = true;
  bool _loadingMore = false;
  bool _exporting = false;
  ApiError? _error;
  int _page = 1;
  int _request = 0;

  /// Headline counts; null until loaded (and stays null if the summary fails, as on web).
  DirectorySummary? _summary;

  /// Designation, department, manager and shift for the loaded rows, by employee id.
  final Map<String, DirectoryRow> _details = {};

  DirectoryChip _chip = DirectoryChip.all;

  EmployeeRepository get _repo => ref.read(employeeRepositoryProvider);

  @override
  void initState() {
    super.initState();
    _load();
    _loadSummary();
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _search.dispose();
    super.dispose();
  }

  Future<void> _loadSummary() async {
    try {
      final summary = await _repo.directorySummary();
      if (mounted) setState(() => _summary = summary);
    } catch (e, s) {
      // The headline is extra context; the directory works without it (as on web).
      AppDiagnostics.instance.recordHandled(e, s);
    }
  }

  /// Fetches directory details for [rows] not already known. A failure leaves the subtitle at the
  /// employee code, as web leaves those cells blank.
  Future<void> _loadDetails(List<Employee> rows) async {
    final missing = [
      for (final e in rows)
        if (!_details.containsKey(e.id)) e.id,
    ];
    if (missing.isEmpty) return;
    try {
      final found = await _repo.directoryRows(missing);
      if (mounted) setState(() => _details.addAll(found));
    } catch (e, s) { AppDiagnostics.instance.recordHandled(e, s); }
  }

  /// Loads page 1 for the current search; a slower, older answer never overwrites a newer one.
  Future<void> _load() async {
    final mine = ++_request;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final page = await _repo.listEmployeesPage(search: _search.text);
      if (!mounted || mine != _request) return;
      setState(() {
        _items = page.rows;
        _hasNext = page.hasNext;
        _page = 1;
      });
      unawaited(_loadDetails(page.rows));
    } catch (e) {
      if (!mounted || mine != _request) return;
      setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'));
    } finally {
      if (mounted && mine == _request) setState(() => _loading = false);
    }
  }

  Future<void> _refreshRow(String id) async {
    try {
      final fresh = await _repo.getEmployee(id);
      if (mounted) setState(() => _items = [for (final e in _items) e.id == id ? fresh : e]);
    } catch (e, s) { AppDiagnostics.instance.recordHandled(e, s); }
  }

  Future<void> _loadMore() async {
    if (_loadingMore || !_hasNext) return;
    final mine = _request;
    setState(() => _loadingMore = true);
    try {
      final page = await _repo.listEmployeesPage(search: _search.text, page: _page + 1);
      if (!mounted || mine != _request) return;
      setState(() {
        _items = [..._items, ...page.rows];
        _hasNext = page.hasNext;
        _page += 1;
      });
      unawaited(_loadDetails(page.rows));
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e is ApiError ? describeApiError(e) : 'Something went wrong.')));
    } finally {
      if (mounted) setState(() => _loadingMore = false);
    }
  }

  void _onSearchChanged(String _) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 350), _load);
  }

  List<Employee> get _shown => filterByChip(_items, _chip);

  /// Shares the rows on screen as `employees.csv`, with web's columns.
  Future<void> _export() async {
    final rows = _shown;
    setState(() => _exporting = true);
    try {
      await _loadDetails(rows);
      await ref.read(csvSharerProvider)('employees.csv', employeesCsv(rows, _details));
    } catch (_) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Could not export the list. Try again.')));
    } finally {
      if (mounted) setState(() => _exporting = false);
    }
  }

  Future<void> _create() async {
    final repo = _repo;
    final saved = await openSpecForm(
      context,
      title: 'New employee',
      spec: employeeSpec,
      onSubmit:
          (payload, _) async => repo.createEmployee({
            for (final e in payload.entries)
              if (e.value != null) e.key: e.value,
          }),
    );
    if (saved) {
      _load();
      _loadSummary();
    }
  }

  String _subtitle(Employee e) {
    final d = _details[e.id];
    return [e.employeeCode, d?.designation, d?.department].whereType<String>().where((p) => p.isNotEmpty).join(' · ');
  }

  void _clearFilters() {
    final hadSearch = _search.text.isNotEmpty;
    setState(() => _chip = DirectoryChip.all);
    if (hadSearch) {
      _search.clear();
      _load();
    }
  }

  Widget _chips(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return SizedBox(
      height: 48,
      child: ListView.separated(
        key: const Key('status-chips'),
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 16),
        itemCount: DirectoryChip.values.length,
        separatorBuilder: (_, __) => const SizedBox(width: 8),
        itemBuilder: (_, i) {
          final chip = DirectoryChip.values[i];
          final selected = chip == _chip;
          return Semantics(
            button: true,
            selected: selected,
            label: '${chip.label} employees',
            excludeSemantics: true,
            child: InkWell(
              key: Key('chip-${chip.name}'),
              borderRadius: BorderRadius.circular(999),
              onTap: () => setState(() => _chip = chip),
              child: Container(
                constraints: const BoxConstraints(minHeight: 48, minWidth: 48),
                alignment: Alignment.center,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
                  decoration: BoxDecoration(
                    color: selected ? scheme.primary : Colors.white,
                    borderRadius: BorderRadius.circular(999),
                    border: selected ? null : Border.all(color: _border),
                  ),
                  child: Text(chip.label, style: TextStyle(fontSize: 12, fontWeight: selected ? FontWeight.w600 : FontWeight.w500, color: selected ? scheme.onPrimary : _ink)),
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _row(BuildContext context, Employee employee) {
    final name = employeeDisplayName(employee);
    final scheduled = employee.isActive && employee.scheduledDeactivationDate != null;
    final chip = !employee.isActive
        ? const StatusChip(label: 'Inactive')
        : scheduled
            ? const StatusChip(label: 'Deactivating', tone: Tone.warning)
            : StatusChip.status(employee.status);
    return InkWell(
      key: Key('employee-${employee.id}'),
      onTap: () async {
        await Navigator.of(context).push(MaterialPageRoute(builder: (_) => EmployeeDetailScreen(employee: employee)));
        // Only the person opened is re-read, in place: the loaded pages and the scroll position
        // stay (audit MOB-UX-010).
        _refreshRow(employee.id);
        _loadSummary();
      },
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 64),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
          child: Row(children: [
            InitialsAvatar(name: name, size: 40),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(name, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: _ink)),
                Text(_subtitle(employee), maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12, color: _inkSoft)),
              ]),
            ),
            const SizedBox(width: 8),
            chip,
            const AppIconView(AppIcon.chevronRight, size: AppIconSize.md, color: Color(0xFF94A3B8)),
          ]),
        ),
      ),
    );
  }

  Widget _list(BuildContext context, List<Employee> shown) {
    final groups = <String, List<Employee>>{};
    for (final e in shown) {
      final n = employeeDisplayName(e).trim();
      final k = n.isEmpty ? '#' : n[0].toUpperCase();
      (groups[k] ??= []).add(e);
    }
    final keys = groups.keys.toList()..sort();
    final headline = _summary == null ? null : directoryHeadline(_summary!);
    final filtered = _chip != DirectoryChip.all;
    return CustomScrollView(
      physics: const AlwaysScrollableScrollPhysics(),
      slivers: [
        if (headline != null || (filtered && _hasNext))
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 4, 16, 0),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                if (headline != null) Text(headline, key: const Key('directory-headline'), style: const TextStyle(fontSize: 12, color: _inkSoft, fontFeatures: [FontFeature.tabularFigures()])),
                if (filtered && _hasNext) Padding(padding: const EdgeInsets.only(top: 4), child: Text('Filters apply to the ${_items.length} employees loaded so far.', style: const TextStyle(fontSize: 12, color: _inkSoft))),
              ]),
            ),
          ),
        if (shown.isEmpty)
          SliverToBoxAdapter(child: _noResults(context)),
        for (final k in keys)
          SliverMainAxisGroup(slivers: [
            SliverPersistentHeader(pinned: true, delegate: _LetterHeader(k, MediaQuery.textScalerOf(context).scale(28))),
            SliverToBoxAdapter(
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 16),
                child: Container(
                  clipBehavior: Clip.antiAlias,
                  decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: _border)),
                  child: Column(children: [
                    for (var i = 0; i < groups[k]!.length; i++) ...[
                      if (i > 0) const Divider(height: 1, color: _border),
                      _row(context, groups[k]![i]),
                    ],
                  ]),
                ),
              ),
            ),
          ]),
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
            child: _hasNext ? Center(child: _loadingMore ? const Padding(padding: EdgeInsets.all(12), child: CircularProgressIndicator()) : TextButton(onPressed: _loadMore, child: const Text('Load more'))) : null,
          ),
        ),
      ],
    );
  }

  Widget _noResults(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(16, 24, 16, 0),
        child: Container(
          padding: const EdgeInsets.all(24),
          decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: _border)),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            const AppIconView(AppIcon.noResults, size: AppIconSize.xl, color: _inkSoft),
            const SizedBox(height: 12),
            const Text('No matching employees', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: _ink)),
            const SizedBox(height: 4),
            Text(_search.text.trim().isEmpty ? 'Nothing matches the status you picked.' : 'Nothing matches "${_search.text.trim()}". Check the spelling or clear the filters.', textAlign: TextAlign.center, style: const TextStyle(color: _inkSoft)),
            const SizedBox(height: 12),
            OutlinedButton(key: const Key('clear-filters'), style: OutlinedButton.styleFrom(minimumSize: const Size(48, 48)), onPressed: _clearFilters, child: const Text('Clear filters')),
          ]),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final canCreate = (ref.watch(authControllerProvider).user?.permissions ?? const <String>[]).contains(employeeCreate);
    final searching = _search.text.trim().isNotEmpty;
    final shown = _shown;
    Widget body;
    if (_loading && _items.isEmpty) {
      body = const ListSkeleton();
    } else if (_error != null) {
      final forbidden = _error!.status == 403;
      body = StateMessage(
        icon: forbidden ? AppIcon.accessDenied.data() : AppIcon.loadError.data(),
        tone: forbidden ? Tone.warning : Tone.danger,
        title: forbidden ? "You don't have access" : "Couldn't load employees",
        message: forbidden ? 'Ask your HR administrator if you need permission to view the employee directory.' : describeApiError(_error!),
        actionLabel: forbidden ? null : 'Retry',
        onAction: _load,
      );
    } else if (_items.isEmpty) {
      body = searching
          ? _scrollable(_noResults(context))
          : StateMessage(
              icon: AppIcon.emptyList.data(),
              title: 'No employees yet',
              message: canCreate ? 'Tap + New employee below to add your first team member.' : null,
            );
    } else {
      body = _list(context, shown);
    }
    return Scaffold(
      backgroundColor: _pageBg,
      appBar: AppBar(
        title: const Text('Employees'),
        actions: [
          if (_items.isNotEmpty && _error == null)
            PopupMenuButton<String>(
              tooltip: 'More options',
              icon: const AppIconView(AppIcon.moreActions),
              onSelected: (_) => _export(),
              itemBuilder: (_) => [
                PopupMenuItem<String>(
                  value: 'export',
                  enabled: !_exporting && shown.isNotEmpty,
                  child: const Row(children: [AppIconView(AppIcon.download, size: AppIconSize.smPlus, color: _inkSoft), SizedBox(width: 10), Text('Export CSV')]),
                ),
              ],
            ),
        ],
      ),
      body: Column(
        children: [
          Padding(padding: const EdgeInsets.fromLTRB(16, 4, 16, 0), child: AppSearchField(hint: 'Search name, code, email or mobile', controller: _search, onChanged: _onSearchChanged)),
          if (_items.isNotEmpty || _chip != DirectoryChip.all) _chips(context),
          Expanded(
            child: RefreshIndicator(
              onRefresh: () async {
                await Future.wait([_load(), _loadSummary()]);
              },
              child: body,
            ),
          ),
        ],
      ),
      floatingActionButton: canCreate ? FloatingActionButton.extended(onPressed: _create, icon: const AppIconView(AppIcon.add), label: const Text('New employee')) : null,
    );
  }

  Widget _scrollable(Widget child) => ListView(physics: const AlwaysScrollableScrollPhysics(), children: [child]);
}

/// The letter that starts a group, kept at the top while that group scrolls under it.
class _LetterHeader extends SliverPersistentHeaderDelegate {
  _LetterHeader(this.letter, this.height);
  final String letter;
  final double height;

  @override
  double get minExtent => height;
  @override
  double get maxExtent => height;

  @override
  Widget build(BuildContext context, double shrinkOffset, bool overlapsContent) => Container(
        color: _pageBg,
        alignment: Alignment.centerLeft,
        padding: const EdgeInsets.symmetric(horizontal: 20),
        child: Text(letter, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 0.8, color: _inkSoft)),
      );

  @override
  bool shouldRebuild(covariant _LetterHeader old) => old.letter != letter || old.height != height;
}
