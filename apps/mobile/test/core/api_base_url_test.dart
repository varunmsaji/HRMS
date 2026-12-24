import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_client.dart';

/// MOB-001: a release build must talk to the API over https.
void main() {
  test('a release build accepts an https address', () {
    expect(apiBaseUrlProblem('https://api.krewoxa.com', release: true), isNull);
  });

  test('a release build refuses the localhost default and any http address', () {
    for (final url in ['http://localhost:8000', 'http://10.0.2.2:8000', 'http://api.krewoxa.com', '']) {
      final problem = apiBaseUrlProblem(url, release: true);
      expect(problem, isNotNull, reason: url);
      expect(problem, contains('https://api.krewoxa.com'));
    }
  });

  test('debug and test builds may use any address', () {
    expect(apiBaseUrlProblem('http://localhost:8000', release: false), isNull);
    expect(apiBaseUrlProblem('http://10.0.2.2:8000', release: false), isNull);
  });
}
