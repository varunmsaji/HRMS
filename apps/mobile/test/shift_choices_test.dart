import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/forms/choice_sources.dart';

import 'support/fake_api_client.dart';

/// Shift pick-lists: inactive shifts are left out, and a shift that has never been published says
/// so, because the server refuses it for an assignment or a roster entry (same as the web forms).
void main() {
  test('shift choices hide inactive shifts and flag never-published ones', () async {
    final api = FakeApiClient(lists: {
      '/shifts': [
        {'id': 'day', 'name': 'Day', 'is_active': true, 'current_version_id': 'v1'},
        {'id': 'old', 'name': 'Old', 'is_active': false, 'current_version_id': 'v2'},
        {'id': 'new', 'name': 'New', 'is_active': true, 'current_version_id': null},
        {'id': 'bare', 'name': 'Bare', 'is_active': true},
      ],
    });
    final shifts = (await loadChoices(api, const ['shifts']))['shifts']!;
    expect({for (final c in shifts) c.value: c.label}, {
      'day': 'Day',
      'new': 'New · no published schedule',
      'bare': 'Bare',
    });
  });
}
