// Dev tool, not a regression test: renders every routed screen of the real app (real router, real
// theme, real shell) against a fake API and writes one PNG per screen, so they can be put next to
// the Stitch designs.
//
//   RENDER_OUT=/some/dir flutter test test/tool/render_all_test.dart
//
// RENDER_WIDTH and RENDER_HEIGHT (logical px, default 390 x 844) change the viewport, e.g. a tall
// height to capture a whole scrolling screen in one image.
//
// Skipped unless RENDER_OUT is set. Screens with no fixture below show their empty or error state.
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_client.dart';
import 'package:hrms_mobile/core/api/envelope.dart';
import 'package:hrms_mobile/core/auth/auth_types.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/core/router/app_router.dart';
import 'package:hrms_mobile/core/auth/surface.dart';
import 'package:hrms_mobile/core/theme/theme_selection.dart';
import 'package:hrms_mobile/features/auth/state/auth_controller.dart';
import 'package:hrms_mobile/features/auth/state/auth_state.dart';

import '../support/fake_api_client.dart';
import '../support/test_themes.dart';
import 'render_fixtures.dart';

final _out = Platform.environment['RENDER_OUT'];

class _WriteComparator extends GoldenFileComparator {
  _WriteComparator(this.dir);
  final String dir;
  @override
  Future<bool> compare(Uint8List imageBytes, Uri golden) async {
    File('$dir/${golden.pathSegments.last}').writeAsBytesSync(imageBytes);
    return true;
  }

  @override
  Future<void> update(Uri golden, Uint8List imageBytes) async => compare(imageBytes, golden);
}

Future<bool> _loadFonts() async {
  ByteData bytes(String f) => ByteData.view(File('test/fonts/$f').readAsBytesSync().buffer);
  // google_fonts asks for each weight by name; the heavier/lighter ones are aliased to the nearest file.
  const families = {'IBMPlexSans_regular': 'IBMPlexSans-Regular.ttf', 'IBMPlexSans_300': 'IBMPlexSans-Regular.ttf', 'IBMPlexSans_500': 'IBMPlexSans-Medium.ttf', 'IBMPlexSans_600': 'IBMPlexSans-SemiBold.ttf', 'IBMPlexSans_700': 'IBMPlexSans-Bold.ttf', 'IBMPlexSans_800': 'IBMPlexSans-Bold.ttf', 'IBMPlexSans_900': 'IBMPlexSans-Bold.ttf'};
  for (final e in families.entries) {
    await (FontLoader(e.key)..addFont(Future.value(bytes(e.value)))).load();
  }
  final root = Platform.environment['FLUTTER_ROOT'] ?? '${Platform.environment['HOME']}/flutter';
  final icons = File('$root/bin/cache/artifacts/material_fonts/MaterialIcons-Regular.otf');
  if (!icons.existsSync()) return false;
  await (FontLoader('MaterialIcons')..addFont(Future.value(ByteData.view(icons.readAsBytesSync().buffer)))).load();
  return true;
}

class _LoggingApi extends FakeApiClient {
  _LoggingApi({super.lists, super.objects});
  static final seen = <String, Set<String>>{};
  static String current = '';
  void _log(String kind, String path) => (seen[current] ??= {}).add('$kind ${path.split('?').first}');
  @override
  Future<ListEnvelope<T>> getList<T>(String path, {required T Function(dynamic) parseItem, PageQuery? query, Map<String, dynamic>? filters, bool authenticated = true}) {
    _log('LIST', path);
    return super.getList(path, parseItem: parseItem, query: query, filters: filters, authenticated: authenticated);
  }

  @override
  Future<T> get<T>(String path, {required T Function(dynamic) parse, bool authenticated = true}) {
    _log('GET', path);
    return super.get(path, parse: parse, authenticated: authenticated);
  }
}

class _FakeAuth extends StateNotifier<AuthState> implements AuthController {
  _FakeAuth(super.state);
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

AuthState _signedIn(List<String> permissions, {String? employeeId}) => AuthState(
      status: AuthStatus.authenticated,
      user: UserProfile(id: 'u-1', email: 'hr@example.com', companyId: 'c-1', employeeId: employeeId, permissions: permissions, companyTimezone: 'Asia/Kolkata'),
    );

List<String> _allPermissions() {
  final re = RegExp(r"= '([A-Z][A-Z0-9_]*\.[A-Z0-9_.]+)'");
  final codes = <String>{};
  for (final f in Directory('lib').listSync(recursive: true).whereType<File>().where((f) => f.path.endsWith('permissions.dart'))) {
    codes.addAll(re.allMatches(f.readAsStringSync()).map((m) => m.group(1)!));
  }
  return codes.toList();
}

void main() {
  setUpAll(primeThemes);
  final out = _out;

  Future<void> shoot(WidgetTester tester, String name, String path, AuthState auth, {double? w, double? h}) async {
    w ??= double.tryParse(Platform.environment['RENDER_WIDTH'] ?? '') ?? 390;
    h ??= double.tryParse(Platform.environment['RENDER_HEIGHT'] ?? '') ?? 844;
    tester.view.physicalSize = Size(w, h);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    _LoggingApi.current = name;
    final api = _LoggingApi(lists: renderLists(), objects: renderObjects());
    final container = ProviderContainer(overrides: [apiClientProvider.overrideWithValue(api), authControllerProvider.overrideWith((ref) => _FakeAuth(auth))]);
    addTearDown(container.dispose);
    final router = container.read(appRouterProvider);
    final employee = usesEmployeeSurface(auth.user);
    final selection = themeSelectionFor(employee ? auth.user : null);
    await tester.pumpWidget(UncontrolledProviderScope(
      container: container,
      child: MaterialApp.router(debugShowCheckedModeBanner: false, theme: selection.theme, routerConfig: router),
    ));
    await tester.pump();
    router.go(path);
    // Spinners never settle; give futures time then pin a frame.
    for (var i = 0; i < 8; i++) {
      await tester.pump(const Duration(milliseconds: 150));
    }
    tester.takeException();
    await expectLater(find.byType(MaterialApp), matchesGoldenFile('$name.png'));
    File('$_out/paths.txt').writeAsStringSync('${_LoggingApi.seen.entries.map((e) => '${e.key}: ${(e.value.toList()..sort()).join(' | ')}').join('\n')}\n');
  }

  final employee = _signedIn(const ['ATTENDANCE.PUNCH', 'ATTENDANCE.VIEW', 'PAYROLL.PAYSLIP_VIEW_OWN', 'LEAVE.BALANCE_VIEW'], employeeId: 'e-1');
  final admin = _signedIn(_allPermissions() + const ['DASHBOARD.COMPANY.VIEW'], employeeId: null);
  final unauth = const AuthState(status: AuthStatus.unauthenticated);

  final routes = <(String, String, String)>[
    // (persona, file name, path)
    ('emp', 'employee_home', '/app/home'),
    ('emp', 'my_attendance', '/app/attendance'),
    ('emp', 'my_leave_applications', '/app/leave-applications'),
    ('emp', 'my_profile', '/app/me'),
    ('emp', 'my_payslips', '/app/me/payslips'),
    ('emp', 'payslip', '/app/me/payslips/run-1'),
    ('emp', 'my_calendar', '/app/me/calendar'),
    ('emp', 'more_employee', '/app/more'),
    ('emp', 'notifications', '/app/notifications'),
    ('emp', 'face_setup', '/app/attendance/face-setup'),
    ('emp', 'weekly_schedule', '/app/schedule'),
    ('emp', 'shift_swaps', '/app/shift-swaps'),
    ('emp', 'leave_balances', '/app/leave-balances'),
    ('emp', 'leave_application_detail', '/app/leave-applications/l-1'),
    ('adm', 'hr_dashboard', '/app/dashboard'),
    ('adm', 'approvals', '/app/approvals'),
    ('adm', 'employees', '/app/employees'),
    ('adm', 'team_attendance', '/app/team-attendance'),
    ('adm', 'attendance_calendar', '/app/attendance/calendar'),
    ('adm', 'attendance_insights', '/app/attendance-insights'),
    ('adm', 'face_enrollment', '/app/attendance/face-enrollment'),
    ('adm', 'geofences', '/app/attendance-geofences'),
    ('adm', 'rosters', '/app/rosters'),
    ('adm', 'shift_board', '/app/rosters/board'),
    ('adm', 'workforce_roster', '/app/rosters/grid'),
    ('adm', 'roster_calendar', '/app/roster-calendar'),
    ('adm', 'attendance_periods', '/app/attendance-periods'),
    ('adm', 'policy_assignments', '/app/policy-assignments'),
    ('adm', 'policy_resolution', '/app/policy-resolution'),
    ('adm', 'attendance_policies', '/app/attendance-policies'),
    ('adm', 'leave_year_setting', '/app/leave-year-setting'),
    ('adm', 'regularizations', '/app/regularizations'),
    ('adm', 'pay_runs', '/app/payroll/pay-runs'),
    ('adm', 'statutory_rates', '/app/payroll/statutory-rates'),
    ('adm', 'onboarding_cases', '/app/onboarding'),
    ('adm', 'onboarding_case_detail', '/app/onboarding/oc-1'),
    ('adm', 'setup', '/app/setup'),
    ('adm', 'users', '/app/users'),
    ('adm', 'company_profile', '/app/company'),
    ('adm', 'work_calendar_setup', '/app/work-calendars/setup'),
    ('adm', 'more_admin', '/app/more'),
    ('adm', 'leave_decision_center', '/app/leave-applications'),
    ('un', 'login', '/login'),
    ('un', 'register', '/register'),
    ('un', 'forgot_password', '/forgot-password'),
    ('un', 'reset_password', '/reset-password/tok'),
    ('un', 'verify_email', '/verify-email/tok'),
    ('un', 'accept_invite', '/accept-invite/tok'),
    ('un', 'public_onboarding', '/onboarding/tok'),
  ];

  for (final (who, name, path) in routes) {
    testWidgets('render $name', (tester) async {
      if (out == null) {
        markTestSkipped('Set RENDER_OUT to render.');
        return;
      }
      Directory(out).createSync(recursive: true);
      goldenFileComparator = _WriteComparator(out);
      if (!await tester.runAsync(_loadFonts).then((ok) => ok ?? false)) {
        markTestSkipped('fonts missing');
        return;
      }
      await shoot(tester, name, path, switch (who) { 'emp' => employee, 'adm' => admin, _ => unauth });
    });
  }
}
