import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_client.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/api/server_reachability.dart';

void main() {
  final tracker = ServerReachabilityTracker.instance;
  setUp(tracker.reset);

  test('nothing is claimed before any request: unknown, and no last-updated time', () {
    expect(tracker.status.value, ServerReachability.unknown);
    expect(tracker.lastSuccessAt, isNull);
  });

  test('a 2xx records a real timestamp and marks the server reachable', () {
    final at = DateTime(2026, 12, 20, 10, 15);
    tracker.recordResponse(success: true, now: at);
    expect(tracker.status.value, ServerReachability.reachable);
    expect(tracker.lastSuccessAt, at);
  });

  test('an error response from a reachable server is not "offline" and does not touch last-updated', () {
    final at = DateTime(2026, 12, 20, 10, 15);
    tracker.recordResponse(success: true, now: at);
    tracker.recordResponse(success: false); // e.g. a 500
    expect(tracker.status.value, ServerReachability.reachable);
    expect(tracker.lastSuccessAt, at);
  });

  test('no response flips to unreachable and keeps the last real success; reconnection flips back', () {
    final at = DateTime(2026, 12, 20, 10, 15);
    tracker.recordResponse(success: true, now: at);
    tracker.recordNoResponse();
    expect(tracker.status.value, ServerReachability.unreachable);
    expect(tracker.lastSuccessAt, at);
    tracker.recordResponse(success: true, now: at.add(const Duration(minutes: 5)));
    expect(tracker.status.value, ServerReachability.reachable);
    expect(tracker.lastSuccessAt, at.add(const Duration(minutes: 5)));
  });

  test('listeners hear only about changes of state, not every request', () {
    var notified = 0;
    tracker.status.addListener(() => notified++);
    for (var i = 0; i < 5; i++) {
      tracker.recordResponse(success: true);
    }
    expect(notified, 1);
    tracker.recordNoResponse();
    tracker.recordNoResponse();
    expect(notified, 2);
  });

  group('the real client reports what actually happened', () {
    ApiClient clientWith(Future<ResponseBody> Function() answer) => ApiClient.withDio(Dio(BaseOptions(baseUrl: 'http://x.test'))..httpClientAdapter = _Adapter(answer));
    ResponseBody json(int status, String body) => ResponseBody.fromString(body, status, headers: {Headers.contentTypeHeader: ['application/json']});

    test('2xx: reachable, with a timestamp', () async {
      final c = clientWith(() async => json(200, '{"data":{}}'));
      await c.get<void>('/ping', parse: (_) {}, authenticated: false);
      expect(tracker.status.value, ServerReachability.reachable);
      expect(tracker.lastSuccessAt, isNotNull);
    });

    test('a 500 is an error from a reachable server, not "offline"', () async {
      final c = clientWith(() async => json(500, '{"error":{"code":"X","message":"boom"}}'));
      await expectLater(c.get<void>('/ping', parse: (_) {}, authenticated: false), throwsA(isA<ApiError>()));
      expect(tracker.status.value, ServerReachability.reachable);
      expect(tracker.lastSuccessAt, isNull, reason: 'a failed request is not a "last updated"');
    });

    test('no response at all is unreachable', () async {
      final c = clientWith(() async => throw DioException.connectionError(requestOptions: RequestOptions(path: '/ping'), reason: 'no route'));
      await expectLater(c.get<void>('/ping', parse: (_) {}, authenticated: false), throwsA(isA<NetworkError>()));
      expect(tracker.status.value, ServerReachability.unreachable);
    });
  });
}

class _Adapter implements HttpClientAdapter {
  _Adapter(this.answer);
  final Future<ResponseBody> Function() answer;
  @override
  Future<ResponseBody> fetch(RequestOptions options, Stream<Uint8List>? requestStream, Future<void>? cancelFuture) => answer();
  @override
  void close({bool force = false}) {}
}
