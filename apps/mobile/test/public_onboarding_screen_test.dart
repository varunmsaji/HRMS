import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/features/onboarding/data/public_onboarding_repository.dart';
import 'package:hrms_mobile/features/onboarding/presentation/public_onboarding_screen.dart';

PublicOnboardingCase _case({String status = 'INVITED', bool writable = true}) => PublicOnboardingCase(
      status: status,
      candidateFirstName: 'Asha',
      proposedJoiningDate: '2026-11-01',
      writable: writable,
      sections: {for (final n in PublicOnboardingCase.sectionNames) n: <String, dynamic>{}},
      reviews: const [],
    );

class _FakeRepo implements PublicOnboardingRepository {
  _FakeRepo(this.initial, {this.afterSave});
  final PublicOnboardingCase initial;
  final PublicOnboardingCase? afterSave;
  final saved = <String, Map<String, dynamic>>{};

  @override
  Future<PublicOnboardingCase> getCase(String token) async => initial;

  @override
  Future<List<OnboardingDocument>> listDocuments(String token) async => const [];

  @override
  Future<PublicOnboardingCase> saveSection(String token, String section, Map<String, dynamic> payload) async {
    saved[section] = payload;
    return afterSave ?? initial;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Future<void> _pump(WidgetTester tester, _FakeRepo repo) async {
  await tester.pumpWidget(ProviderScope(
    overrides: [publicOnboardingRepositoryProvider.overrideWithValue(repo)],
    child: const MaterialApp(home: PublicOnboardingScreen(token: 'tok')),
  ));
  await tester.pumpAndSettle();
}

/// What the server sends: only the first load carries the company.
Map<String, dynamic> _wire({String? logo, bool company = true, String status = 'IN_PROGRESS', bool writable = true}) => {
      'status': status,
      'candidate_first_name': 'Asha',
      'proposed_joining_date': '2026-11-01',
      'writable': writable,
      'role_summary': company ? {'company_name': 'Meridian Foods', 'company_logo': logo} : null,
    };

/// A 1x1 PNG.
const _logo = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';

void main() {
  testWidgets('the company name and logo stay after a save that leaves them out', (tester) async {
    final repo = _FakeRepo(PublicOnboardingCase.fromJson(_wire(logo: _logo)), afterSave: PublicOnboardingCase.fromJson(_wire(company: false)));
    await _pump(tester, repo);
    expect(find.text('Meridian Foods'), findsOneWidget);
    expect(find.byType(Image), findsOneWidget);

    await tester.tap(find.text('Get started'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField).first, 'Asha');
    await tester.tap(find.text('Save & continue'));
    await tester.pumpAndSettle();
    expect(repo.saved, contains('personal_info'));
    expect(find.text('Meridian Foods'), findsOneWidget);
    expect(find.byType(Image), findsOneWidget);
  });

  testWidgets('without a logo the company shows as initials, also once submitted', (tester) async {
    await _pump(tester, _FakeRepo(PublicOnboardingCase.fromJson(_wire(status: 'SUBMITTED', writable: false))));
    expect(find.text('Thanks, Asha!'), findsOneWidget);
    expect(find.text('Meridian Foods'), findsOneWidget);
    expect(find.text('MF'), findsOneWidget);
  });

  testWidgets('welcome screen greets the candidate', (tester) async {
    await _pump(tester, _FakeRepo(_case()));
    expect(find.textContaining('Hi Asha'), findsOneWidget);
    expect(find.text('Get started'), findsOneWidget);
  });

  testWidgets('a non-writable case shows the inactive terminal screen', (tester) async {
    await _pump(tester, _FakeRepo(_case(status: 'EXPIRED', writable: false)));
    expect(find.text('This link is no longer active'), findsOneWidget);
  });

  testWidgets('a submitted case shows the thank-you screen', (tester) async {
    await _pump(tester, _FakeRepo(_case(status: 'SUBMITTED', writable: false)));
    expect(find.text('Thanks, Asha!'), findsOneWidget);
  });

  testWidgets('personal info blocks on a missing first name, then saves and advances', (tester) async {
    final repo = _FakeRepo(_case());
    await _pump(tester, repo);
    await tester.tap(find.text('Get started'));
    await tester.pumpAndSettle();
    expect(find.text('Personal Info'), findsWidgets);

    await tester.tap(find.text('Save & continue'));
    await tester.pumpAndSettle();
    expect(find.text('First name is required.'), findsOneWidget);
    expect(repo.saved, isEmpty);

    await tester.enterText(find.byType(TextField).first, 'Asha');
    await tester.tap(find.text('Save & continue'));
    await tester.pumpAndSettle();
    expect(repo.saved['personal_info']?['first_name'], 'Asha');
    expect(find.text('Address'), findsWidgets);
  });
}
