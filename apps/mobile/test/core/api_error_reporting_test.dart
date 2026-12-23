import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/api/api_error.dart';
import 'package:hrms_mobile/core/diagnostics/app_diagnostics.dart';

void main() {
  final sent = <DiagnosticEntry>[];
  setUp(() {
    AppDiagnostics.instance.clear();
    sent.clear();
    AppDiagnostics.instance.sink = sent.add;
  });
  tearDown(AppDiagnostics.instance.clear);

  ApiError failure() => ApiError(status: 500, code: 'INTERNAL_ERROR', message: 'm', reference: 'ERR-1A2B3C4D');

  test('the same failure on two endpoints is two reports', () {
    AppDiagnostics.instance.recordFailedRequest(failure(), method: 'GET', path: '/payslips');
    AppDiagnostics.instance.recordFailedRequest(failure(), method: 'POST', path: '/punches');
    expect(sent.map((e) => e.toReport()['api_path']), ['/payslips', '/punches']);
  });

  test('ids, tokens and the query never leave the phone', () {
    AppDiagnostics.instance.recordFailedRequest(failure(),
        method: 'GET', path: '/employees/3f2a9c10-aaaa-bbbb-cccc-000000000001/documents?q=priya');
    expect(sent.single.toReport()['api_path'], '/employees/:id/documents');
  });

  test('an unexpected error shown as a generic line is recorded once', () {
    final error = StateError('salary 9999999');
    expect(describeApiError(error), describeApiError(error));
    expect(AppDiagnostics.instance.entries, hasLength(1));
    expect(AppDiagnostics.instance.summary(), isNot(contains('9999999')));
  });

  test('a failed report is not reported', () {
    AppDiagnostics.instance.recordFailedRequest(failure(), method: 'POST', path: '/client-errors');
    expect(sent, isEmpty);
  });
}
