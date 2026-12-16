import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_client.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/auth/token_storage.dart';

/// MOB-002: a failed download used to come back as a "file" holding the JSON error, and a 401
/// never refreshed the token. These tests pin both behaviours.
class _StubAdapter implements HttpClientAdapter {
  _StubAdapter(this.handler);

  final ResponseBody Function(RequestOptions options) handler;
  final paths = <String>[];

  @override
  Future<ResponseBody> fetch(RequestOptions options, Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async {
    paths.add(options.path);
    return handler(options);
  }

  @override
  void close({bool force = false}) {}
}

ResponseBody _bytes(List<int> bytes, int status, {Map<String, List<String>>? headers}) =>
    ResponseBody.fromBytes(bytes, status, headers: headers ?? {});

ResponseBody _errorBody(int status, Map<String, Object?> error) => _bytes(
      utf8.encode(jsonEncode({'error': error})),
      status,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );

Future<void> _seedSession() => TokenStorage.instance.save(
      StoredSession(
        accessToken: 'old-access',
        companyId: 'c-1',
        companies: const [],
        expiresAt: DateTime.now().millisecondsSinceEpoch + 60000,
      ),
    );

(ApiClient, _StubAdapter) _client(ResponseBody Function(RequestOptions) handler) {
  final adapter = _StubAdapter(handler);
  final dio = Dio(BaseOptions(baseUrl: 'http://api.test/v1'))..httpClientAdapter = adapter;
  return (ApiClient.withDio(dio), adapter);
}

Future<Object> _failure(Future<dynamic> future) async {
  try {
    await future;
  } catch (error) {
    return error;
  }
  fail('expected a failure');
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() async {
    FlutterSecureStorage.setMockInitialValues({});
    await _seedSession();
  });

  test('a successful download returns the bytes and the filename', () async {
    final (client, _) = _client((o) => _bytes(
          [37, 80, 68, 70],
          200,
          headers: {
            'content-disposition': ['attachment; filename="statement.pdf"'],
          },
        ));
    final file = await client.download('/statement');
    expect(file.bytes, [37, 80, 68, 70]);
    expect(file.filename, 'statement.pdf');
  });

  for (final status in [403, 404, 422, 500]) {
    test('a $status on a download is an ApiError with the server code, not a file', () async {
      final (client, _) = _client((o) => _errorBody(status, {'code': 'SOME_CODE', 'message': 'Nope.', 'details': [], 'request_id': 'req_9'}));
      final error = await _failure(client.download('/statement'));
      expect(error, isA<ApiError>());
      error as ApiError;
      expect(error.status, status);
      expect(error.code, 'SOME_CODE');
      expect(error.message, 'Nope.');
    });
  }

  test('a failed download with a body that is not JSON is still an error, never a file', () async {
    final (client, _) = _client((o) => _bytes(utf8.encode('<html>Bad gateway</html>'), 502));
    final error = await _failure(client.download('/statement'));
    expect(error, isA<ApiError>());
    expect((error as ApiError).status, 502);
    expect(error.code, 'SERVICE_UNAVAILABLE');
  });

  test('a 401 on a download refreshes the token once and retries', () async {
    final (client, adapter) = _client((o) {
      if (o.path == '/auth/token/refresh') {
        return ResponseBody.fromString(
          jsonEncode({
            'data': {
              'access_token': 'new-access',
              'token_type': 'bearer',
              'expires_in_minutes': 15,
              'company_id': 'c-1',
              'companies': [
                {'id': 'c-1', 'name': 'Acme', 'is_primary': true},
              ],
            },
            'meta': {'request_id': 'req_2'},
          }),
          200,
          headers: {
            Headers.contentTypeHeader: [Headers.jsonContentType],
          },
        );
      }
      if (o.headers['Authorization'] == 'Bearer new-access') return _bytes([1, 2, 3], 200);
      return _errorBody(401, {'code': 'INVALID_TOKEN', 'message': 'Token expired', 'details': [], 'request_id': 'req_1'});
    });
    final file = await client.download('/statement');
    expect(file.bytes, [1, 2, 3]);
    expect(adapter.paths, ['/statement', '/auth/token/refresh', '/statement']);
  });
}
