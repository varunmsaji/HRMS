import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/providers.dart';
import 'package:hrms_mobile/features/organisation/domain/company_profile_form.dart';
import 'package:hrms_mobile/features/organisation/presentation/company_profile_screen.dart';

import 'support/fake_api_client.dart';
import 'support/fake_auth.dart';

final _profile = {
  'id': 'c1',
  'name': 'Acme',
  'legal_name': null,
  'registration_number': null,
  'industry_code': null,
  'company_size': '11-50',
  'country_code': 'IN',
  'currency': 'INR',
  'timezone': 'Asia/Kolkata',
  'status': 'TRIAL',
  'version': 4,
  'subdomain': 'acme',
  'onboarded_at': null,
  'trial_ends_at': null,
  'contact': {'email': 'hr@acme.test', 'phone': null, 'website': null},
  'address': {'line1': null, 'line2': null, 'city': 'Pune', 'state': null, 'postal_code': null, 'country_code': null},
  'locale': {'language_code': 'en-IN', 'date_format': 'DD/MM/YYYY'},
  'fiscal_year': {'start_month': 4},
  'working_days': [
    for (final d in ['MON', 'TUE', 'WED', 'THU', 'FRI']) {'day': d, 'is_working': true, 'is_alternate': false},
    for (final d in ['SAT', 'SUN']) {'day': d, 'is_working': false, 'is_alternate': false},
  ],
  'business_hours': {'start_time': '09:00', 'end_time': '18:00'},
  'branding': {'logo_url': null, 'theme': {'primary_color': '#4F46E5'}},
};

Future<FakeApiClient> _pump(WidgetTester tester, {Map<String, dynamic>? profile, List<String> permissions = const [orgCompanyManage], Object? failure}) async {
  tester.view.physicalSize = const Size(800, 4000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final api = FakeApiClient(objects: {'/companies/current': profile ?? _profile}, failing: {if (failure != null) '/companies/current': failure});
  await tester.pumpWidget(ProviderScope(overrides: [apiClientProvider.overrideWithValue(api), fakeAuth(permissions)], child: const MaterialApp(home: CompanyProfileScreen())));
  await tester.pumpAndSettle();
  return api;
}

void main() {
  test('an unchanged form produces no patch', () {
    final form = profileToForm(_profile);
    expect(buildProfilePatch(form, const {}), isEmpty);
  });

  test('a changed member sends its whole nested group, like the web', () {
    final form = {...profileToForm(_profile), 'address_city': 'Mumbai', 'wd_SAT': true, 'primary_color': '#000000'};
    final patch = buildProfilePatch(form, {'address_city': 'Mumbai', 'wd_SAT': true, 'primary_color': '#000000'});
    expect((patch['address'] as Map)['city'], 'Mumbai');
    expect((patch['address'] as Map).keys, containsAll(['line1', 'line2', 'state', 'postal_code', 'country_code']));
    expect((patch['working_days'] as List).length, 7);
    expect(((patch['working_days'] as List).firstWhere((d) => d['day'] == 'SAT') as Map)['is_working'], true);
    expect(patch['branding'], {'logo_url': null, 'theme': {'primary_color': '#000000'}});
    expect(patch.containsKey('contact'), isFalse);
  });

  test('the form needs one working day and a consistent pair of business hours', () {
    final spec = companyProfileSpec(currencyLocked: false);
    final none = {...profileToForm(_profile), for (final d in weekDays) 'wd_$d': false};
    expect(spec.extraValidate!(none), contains('wd_MON'));
    expect(spec.extraValidate!({...profileToForm(_profile), 'bh_end': '08:00'}), contains('bh_end'));
    expect(spec.extraValidate!(profileToForm(_profile)), isEmpty);
  });

  testWidgets('an uploaded logo is never shown as text and survives a colour change', (tester) async {
    const logo = 'data:image/png;base64,iVBORw0KGgo=';
    final api = await _pump(tester, profile: {..._profile, 'branding': {'logo_url': logo, 'theme': {'primary_color': '#4F46E5'}}});
    expect(find.text('Uploaded'), findsOneWidget);
    expect(find.textContaining('base64'), findsNothing);
    await tester.tap(find.byTooltip('Edit'));
    await tester.pumpAndSettle();
    expect(find.textContaining('base64'), findsNothing);
    await tester.enterText(find.widgetWithText(TextField, '#4F46E5'), '#000000');
    await tester.scrollUntilVisible(find.text('Save changes'), 400, scrollable: find.byType(Scrollable).first);
    await tester.tap(find.text('Save changes'));
    await tester.pumpAndSettle();
    expect(api.calls.singleWhere((c) => c.method == 'PATCH').body, {
      'branding': {'logo_url': logo, 'theme': {'primary_color': '#000000'}},
    });
  });

  testWidgets('shows every section of the profile', (tester) async {
    await _pump(tester);
    for (final t in ['Basic information', 'Contact information', 'Address', 'Localization', 'Working schedule', 'Business hours', 'Branding', 'Company metadata']) {
      expect(find.text(t.toUpperCase()), findsOneWidget);
    }
    expect(find.text('Monday, Tuesday, Wednesday, Thursday, Friday'), findsOneWidget);
    expect(find.text('09:00 – 18:00'), findsOneWidget);
    expect(find.text('April'), findsOneWidget);
    expect(find.text('#4F46E5'), findsOneWidget);
  });

  testWidgets('editing sends only the changed group, with the profile version as If-Match', (tester) async {
    final api = await _pump(tester);
    await tester.tap(find.byTooltip('Edit'));
    await tester.pumpAndSettle();
    await tester.enterText(find.widgetWithText(TextField, 'Pune'), 'Mumbai');
    await tester.scrollUntilVisible(find.text('Save changes'), 400, scrollable: find.byType(Scrollable).first);
    await tester.tap(find.text('Save changes'));
    await tester.pumpAndSettle();
    final call = api.calls.singleWhere((c) => c.method == 'PATCH');
    expect(call.path, '/companies/current');
    expect(call.ifMatch, '4');
    expect(call.body, {
      'address': {'line1': null, 'line2': null, 'city': 'Mumbai', 'state': null, 'postal_code': null, 'country_code': null},
    });
  });

  group('company login code', () {
    final withCode = {..._profile, 'login_code': 'ACME'};

    testWidgets('an authorised admin sees the full code and the explanation', (tester) async {
      await _pump(tester, profile: withCode);
      expect(find.byKey(const ValueKey('company_code_card')), findsOneWidget);
      expect(find.text('ACME'), findsOneWidget);
      expect(find.text('Company code'), findsOneWidget);
    });

    testWidgets('copy puts exactly the code on the clipboard and confirms', (tester) async {
      String? copied;
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(SystemChannels.platform, (call) async {
        if (call.method == 'Clipboard.setData') copied = (call.arguments as Map)['text'] as String?;
        return null;
      });
      addTearDown(() => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(SystemChannels.platform, null));
      await _pump(tester, profile: withCode);
      await tester.tap(find.byKey(const ValueKey('company_code_copy')));
      await tester.pump();
      expect(copied, 'ACME');
      expect(find.text('Company code copied'), findsOneWidget);
    });

    testWidgets('a null, empty or blank code shows no card', (tester) async {
      for (final value in [null, '', '   ']) {
        await _pump(tester, profile: {..._profile, 'login_code': value});
        expect(find.byKey(const ValueKey('company_code_card')), findsNothing, reason: 'login_code=$value');
        expect(find.text('BASIC INFORMATION'), findsOneWidget);
      }
    });

    testWidgets('a caller without ORG.COMPANY.MANAGE never sees the code', (tester) async {
      // The API answers 403 for them; and even if a body did arrive, the screen withholds the code.
      await _pump(tester, profile: withCode, permissions: const []);
      expect(find.byKey(const ValueKey('company_code_card')), findsNothing);
      expect(find.text('ACME'), findsNothing);
    });

    testWidgets('a refused load shows the permission message and no code', (tester) async {
      await _pump(tester, profile: withCode, permissions: const [], failure: ApiError(status: 403, code: 'FORBIDDEN', message: 'no'));
      expect(find.text('You do not have permission to view the company profile.'), findsOneWidget);
      expect(find.text('ACME'), findsNothing);
    });

    test('a profile update never carries login_code', () {
      final form = profileToForm(withCode);
      expect(form.containsKey('login_code'), isFalse);
      final patch = buildProfilePatch({...form, 'address_city': 'Mumbai', 'login_code': 'HACK'}, {'address_city': 'Mumbai', 'login_code': 'HACK'});
      expect(patch.containsKey('login_code'), isFalse);
      expect(patch.toString().contains('ACME'), isFalse);
    });

    testWidgets('saving an edit on a profile with a code omits login_code from the PATCH', (tester) async {
      final api = await _pump(tester, profile: withCode);
      await tester.tap(find.byTooltip('Edit'));
      await tester.pumpAndSettle();
      await tester.enterText(find.widgetWithText(TextField, 'Pune'), 'Mumbai');
      await tester.scrollUntilVisible(find.text('Save changes'), 400, scrollable: find.byType(Scrollable).first);
      await tester.tap(find.text('Save changes'));
      await tester.pumpAndSettle();
      final call = api.calls.singleWhere((c) => c.method == 'PATCH');
      expect((call.body as Map).containsKey('login_code'), isFalse);
    });
  });
}
