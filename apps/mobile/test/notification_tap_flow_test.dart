import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:hrms_mobile/core/api/envelope.dart';
import 'package:hrms_mobile/core/auth/auth_types.dart';
import 'package:hrms_mobile/features/auth/state/auth_controller.dart';
import 'package:hrms_mobile/features/auth/state/auth_state.dart';
import 'package:hrms_mobile/features/notifications/data/notification_repository.dart';
import 'package:hrms_mobile/features/notifications/domain/app_notification.dart';
import 'package:hrms_mobile/features/notifications/presentation/notification_popup_host.dart';
import 'package:hrms_mobile/features/notifications/push/push_messaging.dart';

/// What happens when the user taps a push (or the app is launched by one): the tap waits until
/// they are signed in, opens the mapped screen, marks the notification read, and an unusable
/// destination falls back to the notifications list. Logic and routing only: this runs in the
/// widget-test harness, not on a phone, and no real push message is involved.

class _Auth extends StateNotifier<AuthState> implements AuthController {
  _Auth(super.state);
  void signIn() => state = _signedIn();
  void signOut() => state = const AuthState(status: AuthStatus.unauthenticated);
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _Push implements PushMessaging {
  _Push({this.launch});
  PushTap? launch;
  final taps = StreamController<PushTap>.broadcast();
  @override
  bool get available => true;
  @override
  Future<bool> requestPermission() async => true;
  @override
  Future<String?> token() async => null;
  @override
  Stream<String> get onTokenRefresh => const Stream.empty();
  @override
  Stream<PushTap> get onTap => taps.stream;
  @override
  Future<PushTap?> launchTap() async => launch;
  @override
  Stream<void> get onForegroundMessage => const Stream.empty();
  @override
  Future<void> deleteToken() async {}
}

class _Repo implements NotificationRepository {
  final read = <String>[];
  @override
  Future<ListEnvelope<AppNotification>> list({int page = 1, int perPage = 20, bool unreadOnly = false}) =>
      Future.error(StateError('no server in this test'));
  @override
  Future<int> unreadCount() async => 0;
  @override
  Future<void> markRead(String id) async => read.add(id);
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

Widget _screen(String name) => Scaffold(body: Center(child: Text(name)));

GoRouter _router() => GoRouter(
      initialLocation: '/login',
      routes: [
        GoRoute(path: '/login', builder: (c, s) => _screen('login')),
        GoRoute(path: '/app/home', builder: (c, s) => _screen('home')),
        GoRoute(path: '/app/employees', builder: (c, s) => _screen('employee list')),
        GoRoute(path: '/app/employees/:id', builder: (c, s) => _screen('employee ${s.pathParameters['id']}')),
        GoRoute(path: '/app/regularizations/:id', builder: (c, s) => _screen('regularization ${s.pathParameters['id']}')),
        GoRoute(path: '/app/notifications', builder: (c, s) => _screen('notifications')),
      ],
    );

Future<({_Auth auth, _Push push, _Repo repo, GoRouter router})> _pump(
  WidgetTester tester, {
  required AuthState auth,
  PushTap? launch,
}) async {
  final authController = _Auth(auth);
  final push = _Push(launch: launch);
  final repo = _Repo();
  final router = _router();
  await tester.pumpWidget(ProviderScope(
    overrides: [
      authControllerProvider.overrideWith((ref) => authController),
      pushMessagingProvider.overrideWithValue(push),
      notificationRepositoryProvider.overrideWithValue(repo),
    ],
    child: MaterialApp.router(
      routerConfig: router,
      builder: (context, child) => NotificationPopupHost(router: router, child: child ?? const SizedBox.shrink()),
    ),
  ));
  await tester.pump();
  return (auth: authController, push: push, repo: repo, router: router);
}

const _signedOut = AuthState(status: AuthStatus.unauthenticated);
AuthState _signedIn() => AuthState(
      status: AuthStatus.authenticated,
      user: UserProfile(
        id: 'u-1',
        email: 'hr@example.com',
        companyId: 'c-1',
        employeeId: null,
        permissions: const ['EMPLOYEE.VIEW'],
        companyTimezone: 'Asia/Kolkata',
      ),
    );

void main() {
  testWidgets('a tap while signed out waits, then opens the screen and marks the notification read', (tester) async {
    final h = await _pump(tester, auth: _signedOut);
    h.push.taps.add(const PushTap(notificationId: 'n-1', actionUrl: '/app/regularizations/abc'));
    await tester.pumpAndSettle();
    expect(find.text('login'), findsOneWidget); // nothing opened for a signed-out user
    expect(h.repo.read, isEmpty);

    h.auth.signIn(); // the person signs in
    await tester.pumpAndSettle();
    expect(find.text('regularization abc'), findsOneWidget);
    expect(h.repo.read, ['n-1']);
  });

  testWidgets('a tap is used once: signing out and in again does not reopen it', (tester) async {
    final h = await _pump(tester, auth: _signedOut);
    h.push.taps.add(const PushTap(notificationId: 'n-1', actionUrl: '/app/regularizations/abc'));
    h.auth.signIn();
    await tester.pumpAndSettle();
    h.router.go('/app/home');
    await tester.pumpAndSettle();
    h.auth.signOut();
    await tester.pump();
    h.auth.signIn();
    await tester.pumpAndSettle();
    expect(find.text('home'), findsOneWidget);
    expect(h.repo.read, ['n-1']);
  });

  testWidgets('the push that launched the app (killed state) opens its screen once signed in', (tester) async {
    final h = await _pump(
      tester,
      auth: _signedOut,
      launch: const PushTap(notificationId: 'n-2', actionUrl: '/app/regularizations/xyz'),
    );
    await tester.pumpAndSettle();
    expect(find.text('login'), findsOneWidget);
    h.auth.signIn();
    await tester.pumpAndSettle();
    expect(find.text('regularization xyz'), findsOneWidget);
    expect(h.repo.read, ['n-2']);
  });

  testWidgets('already signed in, a tap opens the screen straight away', (tester) async {
    final h = await _pump(tester, auth: _signedIn());
    h.router.go('/app/home');
    await tester.pumpAndSettle();
    h.push.taps.add(const PushTap(notificationId: 'n-3', actionUrl: '/app/regularizations/now'));
    await tester.pumpAndSettle();
    expect(find.text('regularization now'), findsOneWidget);
  });

  testWidgets('the probation-ending notification opens that employee', (tester) async {
    final h = await _pump(tester, auth: _signedIn());
    h.push.taps.add(const PushTap(
      notificationId: 'n-4',
      actionUrl: '/app/employees/3f2a9c1e-0b7d-4c55-9a1e-2d6f8b7a1c44',
    ));
    await tester.pumpAndSettle();
    expect(find.text('employee 3f2a9c1e-0b7d-4c55-9a1e-2d6f8b7a1c44'), findsOneWidget);
    expect(h.repo.read, ['n-4']);
  });

  for (final url in <String?>[null, 'https://evil.example/app/employees/1', '//evil.example', 'javascript:alert(1)', '/not-an-app-path']) {
    testWidgets('an unusable destination ($url) falls back to the notifications list', (tester) async {
      final h = await _pump(tester, auth: _signedIn());
      h.push.taps.add(PushTap(notificationId: 'n-5', actionUrl: url));
      await tester.pumpAndSettle();
      expect(find.text('notifications'), findsOneWidget);
    });
  }

  testWidgets('a push with no notification id still opens its screen and marks nothing', (tester) async {
    final h = await _pump(tester, auth: _signedIn());
    h.push.taps.add(const PushTap(actionUrl: '/app/regularizations/abc'));
    await tester.pumpAndSettle();
    expect(find.text('regularization abc'), findsOneWidget);
    expect(h.repo.read, isEmpty);
  });
}
