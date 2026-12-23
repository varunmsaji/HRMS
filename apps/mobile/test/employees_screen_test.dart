import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_client.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/api/envelope.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/export/csv_export.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/features/employees/presentation/employees_screen.dart';

import 'package:hrms_mobile/features/employees/presentation/employee_full_record_screen.dart';
import 'package:hrms_mobile/features/profile/data/employee_repository.dart';

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';

Map<String, dynamic> _employee(int n, String first, {String status = 'ACTIVE', bool active = true}) => {
      'id': 'e$n',
      'employee_code': 'E-$n',
      'first_name': first,
      'last_name': 'Test',
      'personal_email': '${first.toLowerCase()}@example.com',
      'status': status,
      'is_active': active,
      'version': 1,
    };

/// `GET /employees/directory/summary`, as the API's `DirectorySummary` serialises it.
const _summary = {
  'total': 42,
  'active': 40,
  'on_probation': 5,
  'on_notice': 2,
  'department_count': 3,
  'department_names': ['Sales', 'Ops', 'Finance'],
};

/// A server that filters by `q` and serves two pages: the first holds [firstPage] rows.
class _DirectoryApi extends FakeApiClient {
  _DirectoryApi(this.all, {super.objects});
  final List<Map<String, dynamic>> all;
  static const firstPage = 2;
  final searches = <String?>[];
  final pages = <int?>[];
  final rowRequests = <String>[];
  Object? summaryError;

  @override
  Future<T> get<T>(String path, {required T Function(dynamic) parse, bool authenticated = true}) async {
    if (path == '/employees/directory/summary') {
      if (summaryError != null) throw summaryError!;
      return parse(_summary);
    }
    if (path.startsWith('/employees/directory/rows?')) {
      rowRequests.add(path);
      final ids = Uri.parse(path).queryParametersAll['ids'] ?? const [];
      return parse([
        for (final id in ids)
          {'employee_id': id, 'designation': 'Engineer', 'department': id == 'e1' ? 'Sales, East' : 'Ops', 'branch': null, 'manager_name': 'Mo "Boss" Lee', 'shift_name': null},
      ]);
    }
    return super.get(path, parse: parse, authenticated: authenticated);
  }

  @override
  Future<ListEnvelope<T>> getList<T>(String path, {required T Function(dynamic) parseItem, PageQuery? query, Map<String, dynamic>? filters, bool authenticated = true}) async {
    if (path.split('?').first != '/employees') return super.getList(path, parseItem: parseItem, query: query, filters: filters, authenticated: authenticated);
    final q = filters?['q'] as String?;
    searches.add(q);
    pages.add(query?.page);
    final matching = [for (final e in all) if (q == null || (e['first_name'] as String).toLowerCase().contains(q.toLowerCase())) e];
    final page = query?.page ?? 1;
    final rows = page == 1 ? matching.take(firstPage).toList() : matching.skip(firstPage).toList();
    final totalPages = matching.length > firstPage ? 2 : 1;
    return ListEnvelope(
      data: rows.map(parseItem).toList(),
      pagination: PaginationMeta(page: page, perPage: firstPage, total: matching.length, totalPages: totalPages),
      meta: ResponseMeta(requestId: 'r'),
    );
  }
}

Future<void> _pump(WidgetTester tester, FakeApiClient api, {CsvSharer? sharer}) async {
  tester.view.physicalSize = const Size(800, 2000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    overrides: [apiClientProvider.overrideWithValue(api), fakeAuth([employeeViewAll]), if (sharer != null) csvSharerProvider.overrideWithValue(sharer)],
    child: const MaterialApp(home: EmployeesScreen()),
  ));
  await tester.pumpAndSettle();
}

/// Records the raw path of each DELETE, query string included: [FakeApiClient] strips it.
class _DetailApi extends FakeApiClient {
  _DetailApi({super.objects});
  final rawDeletes = <String>[];

  @override
  Future<T> delete<T>(String path, {required T Function(dynamic) parse, String? ifMatch, bool authenticated = true}) {
    rawDeletes.add(path);
    return super.delete(path, parse: parse, ifMatch: ifMatch, authenticated: authenticated);
  }
}

final _now = DateTime.utc(2026, 12, 21, 5);

Future<void> _openDetail(
  WidgetTester tester,
  List<String> permissions, {
  Map<String, dynamic>? employee,
  FakeApiClient? api,
  Size size = const Size(800, 3000),
  double textScale = 1,
}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    overrides: [apiClientProvider.overrideWithValue(api ?? FakeApiClient()), fakeAuth(permissions)],
    child: MaterialApp(
      builder: (context, child) => MediaQuery(data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear(textScale)), child: child!),
      home: EmployeeDetailScreen(employee: Employee.fromJson(employee ?? _employee(1, 'Asha')), now: _now),
    ),
  ));
  await tester.pumpAndSettle();
}

VoidCallback? _onTapOf(WidgetTester tester, String key) => tester.widget<InkWell>(find.descendant(of: find.byKey(Key(key)), matching: find.byType(InkWell))).onTap;

void main() {
  final people = [_employee(1, 'Asha'), _employee(2, 'Ben'), _employee(3, 'Bianca'), _employee(4, 'Cy')];

  group('detail', () {
    testWidgets('three tabs, not thirteen: Overview, Attendance, Documents', (tester) async {
      await _openDetail(tester, [employeeViewAll, attendanceView]);
      final tabs = find.descendant(of: find.byType(TabBar), matching: find.byType(Tab));
      expect([for (final t in tester.widgetList<Tab>(tabs)) t.text], ['Overview', 'Attendance', 'Documents']);
    });

    testWidgets('without attendance access the Attendance tab is left out', (tester) async {
      await _openDetail(tester, [employeeViewAll]);
      final tabs = find.descendant(of: find.byType(TabBar), matching: find.byType(Tab));
      expect([for (final t in tester.widgetList<Tab>(tabs)) t.text], ['Overview', 'Documents']);
    });

    testWidgets('the Overview is five cards then Full record, with no Quick access strip', (tester) async {
      await _openDetail(tester, [employeeViewAll, employeeUpdate]);
      expect(find.text('Quick access'), findsNothing);
      final order = ['work-card', 'contact-card', 'emergency-card', 'personal-card', 'full-record-card'];
      var last = -1.0;
      for (final k in order) {
        final y = tester.getTopLeft(find.byKey(Key(k))).dy;
        expect(y, greaterThan(last), reason: k);
        last = y;
      }
    });

    testWidgets('Call and WhatsApp are disabled with no mobile number; Email works with an address', (tester) async {
      await _openDetail(tester, [employeeViewAll]);
      expect(_onTapOf(tester, 'action-call'), isNull);
      expect(_onTapOf(tester, 'action-whatsapp'), isNull);
      expect(_onTapOf(tester, 'action-email'), isNotNull);
    });

    testWidgets('with a mobile number Call and WhatsApp are enabled', (tester) async {
      await _openDetail(tester, [employeeViewAll], employee: {..._employee(1, 'Asha'), 'personal_mobile': '98204 11290'});
      expect(_onTapOf(tester, 'action-call'), isNotNull);
      expect(_onTapOf(tester, 'action-whatsapp'), isNotNull);
    });

    testWidgets('the hero shows the employee code and status; Inactive has no deactivate action', (tester) async {
      await _openDetail(tester, [employeeViewAll, employeeDeactivate], employee: _employee(1, 'Asha', active: false));
      expect(find.text('E-1'), findsOneWidget);
      expect(find.text('Inactive'), findsOneWidget);
      await tester.tap(find.byTooltip('More actions'));
      await tester.pumpAndSettle();
      expect(find.text('Reactivate'), findsOneWidget);
      expect(find.text('Deactivate employee'), findsNothing);
    });

    testWidgets('a probation banner offers Confirm employment, and confirming posts with the version', (tester) async {
      final api = FakeApiClient(objects: {'/employees/e1/confirm': _employee(1, 'Asha')});
      await _openDetail(tester, [employeeViewAll, employeeConfirm], employee: _employee(1, 'Asha', status: 'PROBATION'), api: api);
      expect(find.byKey(const Key('probation-banner')), findsOneWidget);
      await tester.tap(find.text('Confirm employment'));
      await tester.pumpAndSettle();
      expect(find.text("Confirm Asha Test's employment?"), findsOneWidget);
      await tester.tap(find.byKey(const Key('confirm-employment-yes')));
      await tester.pumpAndSettle();
      expect(api.calls.single.method, 'POST');
      expect(api.calls.single.path, '/employees/e1/confirm');
      expect(api.calls.single.ifMatch, '1');
    });

    testWidgets('no probation banner for an active employee', (tester) async {
      await _openDetail(tester, [employeeViewAll, employeeConfirm]);
      expect(find.byKey(const Key('probation-banner')), findsNothing);
    });

    testWidgets('Deactivate "today" sends no effective_date', (tester) async {
      final api = _DetailApi(objects: {'/employees/e1': _employee(1, 'Asha', active: false)});
      await _openDetail(tester, [employeeViewAll, employeeDeactivate], api: api);
      await tester.tap(find.byTooltip('More actions'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Deactivate employee'));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('deactivate-dialog')), findsOneWidget);
      await tester.tap(find.byKey(const Key('deactivate-confirm')));
      await tester.pumpAndSettle();
      expect(api.rawDeletes, ['/employees/e1']);
      expect(api.calls.single.ifMatch, '1');
    });

    testWidgets('Scheduling sends effective_date, and the banner then offers Change and Cancel', (tester) async {
      final api = _DetailApi(objects: {'/employees/e1': {..._employee(1, 'Asha'), 'scheduled_deactivation_date': '2026-12-22'}});
      await _openDetail(tester, [employeeViewAll, employeeDeactivate], api: api);
      await tester.tap(find.byTooltip('More actions'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Deactivate employee'));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('deactivate-schedule')));
      await tester.pumpAndSettle();
      expect(find.text('22 Dec 2026'), findsOneWidget, reason: 'defaults to tomorrow in the company zone');
      await tester.tap(find.byKey(const Key('deactivate-confirm')));
      await tester.pumpAndSettle();
      expect(api.rawDeletes, ['/employees/e1?effective_date=2026-12-22']);
      final banner = find.byKey(const Key('deactivation-banner'));
      expect(find.descendant(of: banner, matching: find.text('Deactivating on 22 Dec 2026')), findsOneWidget);
      expect(find.descendant(of: banner, matching: find.text('Change')), findsOneWidget);
      expect(find.descendant(of: banner, matching: find.text('Cancel')), findsOneWidget);
      expect(find.text('Deactivating'), findsOneWidget, reason: 'the status chip');
    });

    testWidgets('Cancel on the banner calls the cancel endpoint with the version', (tester) async {
      final scheduled = {..._employee(1, 'Asha'), 'scheduled_deactivation_date': '2026-12-31'};
      final api = _DetailApi(objects: {'/employees/e1/scheduled-deactivation': _employee(1, 'Asha')});
      await _openDetail(tester, [employeeViewAll, employeeDeactivate], employee: scheduled, api: api);
      await tester.tap(find.descendant(of: find.byKey(const Key('deactivation-banner')), matching: find.text('Cancel')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Cancel deactivation'));
      await tester.pumpAndSettle();
      expect(api.rawDeletes, ['/employees/e1/scheduled-deactivation']);
      expect(api.calls.single.ifMatch, '1');
      expect(find.byKey(const Key('deactivation-banner')), findsNothing);
    });

    testWidgets('the banner is read-only without the deactivate permission', (tester) async {
      final scheduled = {..._employee(1, 'Asha'), 'scheduled_deactivation_date': '2026-12-31'};
      await _openDetail(tester, [employeeViewAll], employee: scheduled);
      final banner = find.byKey(const Key('deactivation-banner'));
      expect(find.descendant(of: banner, matching: find.text('Deactivating on 31 Dec 2026')), findsOneWidget);
      expect(find.descendant(of: banner, matching: find.text('Cancel')), findsNothing);
    });

    testWidgets('a failed invite email hands over the link to copy', (tester) async {
      final api = FakeApiClient(objects: {'/employees/e1/invite': {'email': 'asha@example.com', 'email_sent': false, 'invite_url': 'https://app.example/invite/abc'}});
      await _openDetail(tester, [employeeViewAll, employeeInvite], api: api);
      await tester.tap(find.byTooltip('More actions'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Invite to log in'));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('employee-invite-link')), findsOneWidget);
      expect(find.text('Copy invite link'), findsOneWidget);
    });

    testWidgets('no actions and no menu for a viewer with no rights over the record', (tester) async {
      await _openDetail(tester, [employeeViewAll]);
      expect(find.byTooltip('More actions'), findsNothing);
      expect(find.byKey(const Key('edit-contact')), findsNothing);
      expect(find.byKey(const Key('overview-change-shift')), findsNothing);
    });

    testWidgets('edit pencils appear on the cards for someone who may update', (tester) async {
      await _openDetail(tester, [employeeViewAll, employeeUpdate]);
      expect(find.byKey(const Key('edit-contact')), findsOneWidget);
      expect(find.byKey(const Key('edit-emergency')), findsOneWidget);
      await tester.tap(find.byKey(const Key('personal-toggle')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('edit-personal')), findsOneWidget);
    });

    testWidgets('when the server cannot be reached the saved-details notice shows, and Try again is offered', (tester) async {
      final api = FakeApiClient(failing: {'/employees/e1/employments': NetworkError()});
      await _openDetail(tester, [employeeViewAll], api: api);
      expect(find.text("You're offline · Showing saved details"), findsOneWidget);
      expect(find.text('Try again'), findsOneWidget);
      expect(find.text('Asha Test'), findsWidgets, reason: 'the header still shows what was passed in');
    });

    testWidgets('no overflow at 320 dp with 1.3x text, header buttons side by side', (tester) async {
      await _openDetail(
        tester,
        [employeeViewAll, employeeUpdate, employeeDeactivate, employeeConfirm, employeeInvite, employeeTransfer, attendanceView],
        employee: {..._employee(1, 'Asha-Lakshmi Venkataraghavan', status: 'PROBATION'), 'personal_mobile': '9820411290', 'scheduled_deactivation_date': '2026-12-31', 'emergency_contact_name': 'Suresh Sharma', 'emergency_contact_phone': '9820477812'},
        size: const Size(320, 3000),
        textScale: 1.3,
      );
      expect(tester.takeException(), isNull);
      final call = tester.getRect(find.byKey(const Key('action-call')));
      final wa = tester.getRect(find.byKey(const Key('action-whatsapp')));
      final mail = tester.getRect(find.byKey(const Key('action-email')));
      expect(call.top, wa.top);
      expect(wa.top, mail.top);
      expect(call.height, greaterThanOrEqualTo(48));
      for (final k in ['full-record-card', 'personal-card']) {
        await tester.ensureVisible(find.byKey(Key(k)));
      }
      await tester.tap(find.byKey(const Key('personal-toggle')));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });
  });

  group('full record', () {
    testWidgets('opens from the Overview card and lists the sections the viewer may open', (tester) async {
      await _openDetail(tester, [employeeViewAll, employeeViewCompensation]);
      await tester.ensureVisible(find.byKey(const Key('full-record-card')));
      await tester.tap(find.byKey(const Key('full-record-card')));
      await tester.pumpAndSettle();
      expect(find.text('Full record · Asha Test'), findsOneWidget);
      for (final t in ['Employment', 'Assignment', 'Compensation', 'Salary']) {
        expect(find.byKey(Key('record-$t')), findsOneWidget, reason: t);
      }
      expect(find.byKey(const Key('record-Banking')), findsNothing, reason: 'no banking permission');
      await tester.tap(find.byKey(const Key('record-Compensation')));
      await tester.pumpAndSettle();
      expect(find.textContaining('Compensation ·'), findsOneWidget);
      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(find.text('Full record · Asha Test'), findsOneWidget);
    });

    test('rows and whole groups are hidden without permission', () {
      expect([for (final g in fullRecordGroups(const <String>[])) g.$1], ['Work']);
      final all = fullRecordGroups([employeeViewCompensation, employeeViewStatutory, employeeViewBanking, employeeViewSensitive, employeeViewExperience, employeeViewNominee]);
      expect([for (final g in all) g.$1], ['Work', 'Pay', 'Profile']);
      expect([for (final r in all[1].$2) r.title], ['Compensation', 'Salary', 'Statutory', 'Banking']);
      expect([for (final g in all) for (final r in g.$2) if (r.locked) r.title], ['Compensation', 'Salary', 'Statutory', 'Banking', 'Identity']);
      expect(fullRecordCount(const <String>[]), 2);
    });
  });

  group('list', () {
    testWidgets('shows the first page and loads the next on demand', (tester) async {
      final api = _DirectoryApi(people);
      await _pump(tester, api);
      expect(find.text('Asha Test'), findsOneWidget);
      expect(find.text('Bianca Test'), findsNothing, reason: 'it is on page 2');
      await tester.tap(find.text('Load more'));
      await tester.pumpAndSettle();
      expect(find.text('Bianca Test'), findsOneWidget);
      expect(find.text('Cy Test'), findsOneWidget);
      expect(find.text('Load more'), findsNothing);
      expect(api.pages, [1, 2]);
    });

    testWidgets('search goes to the server, so someone on a later page is found', (tester) async {
      final api = _DirectoryApi(people);
      await _pump(tester, api);
      await tester.enterText(find.byType(TextField), 'bian');
      await tester.pump(const Duration(milliseconds: 100));
      expect(api.searches, [null], reason: 'typing is debounced, not sent on every key');
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pumpAndSettle();
      expect(api.searches.last, 'bian');
      expect(find.text('Bianca Test'), findsOneWidget);
      expect(find.text('Asha Test'), findsNothing);
    });

    testWidgets('a search with no result says so, and Clear filters brings the list back', (tester) async {
      final api = _DirectoryApi(people);
      await _pump(tester, api);
      await tester.enterText(find.byType(TextField), 'zzz');
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pumpAndSettle();
      expect(find.text('No matching employees'), findsOneWidget);
      await tester.tap(find.byKey(const Key('clear-filters')));
      await tester.pumpAndSettle();
      expect(find.text('Asha Test'), findsOneWidget);
    });

    testWidgets('shows one quiet headline from the summary, not a grid of tiles', (tester) async {
      await _pump(tester, _DirectoryApi(people));
      expect(find.byKey(const Key('directory-headline')), findsOneWidget);
      expect(find.text('42 employees · 5 on probation'), findsOneWidget);
      expect(find.text('Total employees'), findsNothing);
      expect(find.text('All statuses'), findsNothing, reason: 'the dropdowns are gone');
    });

    testWidgets('a failed summary leaves the directory working, without the headline', (tester) async {
      final api = _DirectoryApi(people)..summaryError = ApiError(status: 500, code: 'X', message: 'boom');
      await _pump(tester, api);
      expect(find.byKey(const Key('directory-headline')), findsNothing);
      expect(find.text('Asha Test'), findsOneWidget);
    });

    testWidgets('each row shows designation and department, fetched in one batch per page', (tester) async {
      final api = _DirectoryApi(people);
      await _pump(tester, api);
      expect(find.text('E-1 · Engineer · Sales, East'), findsOneWidget);
      expect(api.rowRequests, hasLength(1));
      expect(Uri.parse(api.rowRequests.single).queryParametersAll['ids'], ['e1', 'e2']);
    });

    testWidgets('status chips narrow the loaded rows; Inactive shows records that are switched off', (tester) async {
      final api = _DirectoryApi([
        _employee(1, 'Asha'),
        _employee(2, 'Ben', status: 'PROBATION'),
        _employee(3, 'Cy', active: false),
      ]);
      await _pump(tester, api);
      await tester.tap(find.text('Load more'));
      await tester.pumpAndSettle();
      expect(find.text('Cy Test'), findsOneWidget);
      await tester.tap(find.byKey(const Key('chip-probation')));
      await tester.pumpAndSettle();
      expect(find.text('Ben Test'), findsOneWidget);
      expect(find.text('Asha Test'), findsNothing);

      await tester.tap(find.byKey(const Key('chip-inactive')));
      await tester.pumpAndSettle();
      expect(find.text('Cy Test'), findsOneWidget);
      expect(find.text('Ben Test'), findsNothing);

      await tester.tap(find.byKey(const Key('chip-onNotice')));
      await tester.pumpAndSettle();
      expect(find.text('No matching employees'), findsOneWidget);
      await tester.tap(find.byKey(const Key('clear-filters')));
      await tester.pumpAndSettle();
      expect(find.text('Asha Test'), findsOneWidget);
      expect(find.text('Ben Test'), findsOneWidget);
    });

    testWidgets('filtering with more pages on the server says it covers only the loaded rows', (tester) async {
      await _pump(tester, _DirectoryApi(people));
      await tester.tap(find.byKey(const Key('chip-active')));
      await tester.pumpAndSettle();
      expect(find.text('Filters apply to the 2 employees loaded so far.'), findsOneWidget);
    });

    testWidgets('Export CSV, from the overflow menu, shares the rows on screen with web columns', (tester) async {
      final shared = <(String, String)>[];
      final api = _DirectoryApi([
        _employee(1, 'Asha'),
        _employee(2, 'Ben', status: 'PROBATION'),
      ]);
      await _pump(tester, api, sharer: (name, csv) async => shared.add((name, csv)));
      await tester.tap(find.byKey(const Key('chip-active')));
      await tester.pumpAndSettle();

      await tester.tap(find.byTooltip('More options'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Export CSV'));
      await tester.pumpAndSettle();
      expect(shared, hasLength(1));
      expect(shared.single.$1, 'employees.csv');
      expect(shared.single.$2.split('\n'), [
        'Employee code,Name,Email,Mobile,Status,Designation,Department,Reporting manager,Shift',
        'E-1,Asha Test,asha@example.com,,ACTIVE,Engineer,"Sales, East","Mo ""Boss"" Lee",',
      ]);
    });

    testWidgets('a failed share says so instead of failing silently', (tester) async {
      await _pump(tester, _DirectoryApi(people), sharer: (_, __) async => throw Exception('no share sheet'));
      await tester.tap(find.byTooltip('More options'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Export CSV'));
      await tester.pumpAndSettle();
      expect(find.text('Could not export the list. Try again.'), findsOneWidget);
    });

    testWidgets('a scheduled deactivation and an inactive record are marked in the row', (tester) async {
      final api = _DirectoryApi([
        {..._employee(1, 'Asha'), 'scheduled_deactivation_date': '2026-12-31'},
        _employee(2, 'Ben', active: false),
      ]);
      await _pump(tester, api);
      expect(find.text('Deactivating'), findsOneWidget);
      expect(find.text('Inactive'), findsWidgets);
    });

    testWidgets('opening a person re-reads only that row', (tester) async {
      final api = _DirectoryApi([_employee(1, 'Asha'), _employee(2, 'Ben')], objects: {'/employees/e1': {..._employee(1, 'Asha'), 'first_name': 'Ashika'}});
      await _pump(tester, api);
      await tester.tap(find.byKey(const Key('employee-e1')));
      await tester.pumpAndSettle();
      expect(find.byType(EmployeeDetailScreen), findsOneWidget);
      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(find.text('Ashika Test'), findsOneWidget);
      expect(api.pages, [1], reason: 'the list was not reloaded');
    });
  });
}
