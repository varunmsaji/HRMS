import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/auth/auth_types.dart';
import 'package:hrms_mobile/core/auth/permissions.dart';
import 'package:hrms_mobile/core/auth/token_storage.dart';
import 'package:hrms_mobile/core/router/app_router.dart';
import 'package:hrms_mobile/features/auth/data/auth_repository.dart';
import 'package:hrms_mobile/features/auth/presentation/profile_unavailable_screen.dart';
import 'package:hrms_mobile/features/auth/state/auth_controller.dart';
import 'package:hrms_mobile/features/auth/state/auth_state.dart';

/// MOB-003: a failed profile load at start-up used to leave the app "signed in" with no profile
/// and an empty dashboard until it was restarted. Now the router holds on a retry screen.
UserProfile _profile() => UserProfile(
      id: 'u-1',
      email: 'a@b.c',
      companyId: 'c-1',
      employeeId: 'e-1',
      permissions: const [attendancePunch],
      companyTimezone: 'Asia/Kolkata',
    );

class _Repo implements AuthRepository {
  _Repo(this.results);

  /// One entry per `me()` call: a profile, or an error to throw.
  final List<Object> results;
  int calls = 0;

  @override
  Future<UserProfile> me() async {
    final next = results[calls < results.length ? calls : results.length - 1];
    calls++;
    if (next is UserProfile) return next;
    throw next;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Future<void> _seedSession() => TokenStorage.instance.save(
      StoredSession(accessToken: 'a', companyId: 'c-1', companies: const [], expiresAt: DateTime.now().millisecondsSinceEpoch + 60000),
    );

Future<void> _settle() => Future<void>.delayed(Duration.zero);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() => FlutterSecureStorage.setMockInitialValues({}));

  group('appRedirect', () {
    final failed = const AuthState(status: AuthStatus.authenticated, profileLoadFailed: true);

    test('signed in with no profile goes to the retry screen, from anywhere', () {
      for (final path in ['/app/dashboard', '/app/home', '/app/attendance', '/splash', '/login']) {
        expect(appRedirect(failed, path), profileUnavailablePath, reason: path);
      }
    });
    test('the retry screen stays put while the profile is missing', () {
      expect(appRedirect(failed, profileUnavailablePath), isNull);
    });
    test('once the profile loads the retry screen hands over to the landing page', () {
      expect(appRedirect(AuthState(status: AuthStatus.authenticated, user: _profile()), profileUnavailablePath), '/app/home');
    });
    test('a signed-out person never sees the retry screen', () {
      expect(appRedirect(const AuthState(status: AuthStatus.unauthenticated), profileUnavailablePath), '/login');
    });
    test('email-link flows still open', () {
      expect(appRedirect(failed, '/reset-password/t'), isNull);
    });
  });

  group('AuthController', () {
    test('a failed profile load at start-up is flagged, and a retry recovers', () async {
      await _seedSession();
      final repo = _Repo([NetworkError(), _profile()]);
      final controller = AuthController(repo);
      await _settle();
      await _settle();

      expect(controller.state.status, AuthStatus.authenticated);
      expect(controller.state.user, isNull);
      expect(controller.state.profileLoadFailed, isTrue);

      final user = await controller.reloadProfile();
      expect(user, isNotNull);
      expect(controller.state.user, isNotNull);
      expect(controller.state.profileLoadFailed, isFalse);
      controller.dispose();
    });

    test('a retry that fails again keeps the flag', () async {
      await _seedSession();
      final controller = AuthController(_Repo([NetworkError()]));
      await _settle();
      await _settle();
      expect(await controller.reloadProfile(), isNull);
      expect(controller.state.profileLoadFailed, isTrue);
      controller.dispose();
    });

    test('a retry after the session was cleared does nothing', () async {
      await _seedSession();
      final controller = AuthController(_Repo([NetworkError()]));
      await _settle();
      await _settle();
      await TokenStorage.instance.clear();
      expect(await controller.reloadProfile(), isNull);
      controller.dispose();
    });
  });

  group('ProfileUnavailableScreen', () {
    testWidgets('says it cannot reach the server and Try again reloads the profile', (tester) async {
      await _seedSession();
      final repo = _Repo([NetworkError(), NetworkError(), _profile()]);
      late AuthController controller;
      await tester.pumpWidget(ProviderScope(
        overrides: [
          authControllerProvider.overrideWith((ref) => controller = AuthController(repo)),
        ],
        child: const MaterialApp(home: ProfileUnavailableScreen()),
      ));
      await tester.pumpAndSettle();
      // Force the provider to build and fail its start-up load.
      await tester.pumpAndSettle();

      expect(find.text('Can\'t reach the server'), findsOneWidget);
      expect(find.text('Try again'), findsOneWidget);
      expect(find.text('Sign out'), findsOneWidget);

      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();
      expect(find.text('Still no connection. Check your signal and try again.'), findsOneWidget);

      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();
      expect(controller.state.user, isNotNull);
      expect(repo.calls, 3);
    });
  });
}
