import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/features/employees/domain/employee_directory.dart';
import 'package:hrms_mobile/features/employees/domain/employee_forms.dart';
import 'package:hrms_mobile/features/profile/data/employee_repository.dart';

Employee _e(String status, {bool active = true, String? scheduled}) => Employee.fromJson({
      'id': 'e',
      'employee_code': 'E-1',
      'first_name': 'A',
      'status': status,
      'is_active': active,
      'version': 1,
      if (scheduled != null) 'scheduled_deactivation_date': scheduled,
    });

void main() {
  group('DirectoryChip', () {
    final rows = [_e('ACTIVE'), _e('PROBATION'), _e('ON_NOTICE'), _e('ACTIVE', active: false), _e('PROBATION', active: false)];
    List<int> idx(DirectoryChip c) => [for (var i = 0; i < rows.length; i++) if (c.matches(rows[i])) i];

    test('each chip picks its own rows; Inactive is the record state, whatever the status', () {
      expect(idx(DirectoryChip.all), [0, 1, 2, 3, 4]);
      expect(idx(DirectoryChip.active), [0]);
      expect(idx(DirectoryChip.probation), [1]);
      expect(idx(DirectoryChip.onNotice), [2]);
      expect(idx(DirectoryChip.inactive), [3, 4]);
    });

    test('the chips read in the design order', () {
      expect([for (final c in DirectoryChip.values) c.label], ['All', 'Active', 'Probation', 'On notice', 'Inactive']);
    });
  });

  test('the headline names probation only when there is someone on it', () {
    DirectorySummary s(int total, int probation) => DirectorySummary(total: total, active: total, onProbation: probation, onNotice: 0, departmentCount: 0, departmentNames: const []);
    expect(directoryHeadline(s(42, 3)), '42 employees · 3 on probation');
    expect(directoryHeadline(s(42, 0)), '42 employees');
    expect(directoryHeadline(s(1, 0)), '1 employee');
  });

  group('WhatsApp number', () {
    test('a bare ten-digit number is taken as Indian', () => expect(whatsappNumber('98204 11290'), '919820411290'));
    test('+91, spaces and dashes are stripped', () => expect(whatsappNumber('+91 98204-11290'), '919820411290'));
    test('a leading zero is dropped', () => expect(whatsappNumber('09820411290'), '919820411290'));
    test('an international number is left as dialled', () => expect(whatsappNumber('+44 7700 900123'), '447700900123'));
    test('nothing to dial gives null', () {
      expect(whatsappNumber(null), isNull);
      expect(whatsappNumber('  '), isNull);
      expect(whatsappNumber('n/a'), isNull);
    });
  });

  test('Indian mobiles are shown as +91 xxxxx xxxxx; anything else as typed', () {
    expect(formatMobile('9820411290'), '+91 98204 11290');
    expect(formatMobile('+919820411290'), '+91 98204 11290');
    expect(formatMobile('020 2345 6789'), '020 2345 6789');
  });

  test('the scheduled deactivation date is read from the record, or null', () {
    expect(_e('ACTIVE', scheduled: '2026-12-31').scheduledDeactivationDate, '2026-12-31');
    expect(_e('ACTIVE').scheduledDeactivationDate, isNull);
  });

  test('the card edit forms hold only their own fields, with the same validation as the full form', () {
    expect([for (final f in employeeEmergencySpec.fields) f.key], ['emergency_contact_name', 'emergency_contact_relationship', 'emergency_contact_phone']);
    expect(employeeContactSpec.fields.map((f) => f.key), containsAll(['personal_email', 'personal_mobile', 'present_city']));
    expect(employeePersonalSpec.fields.map((f) => f.key), containsAll(['date_of_birth', 'blood_group', 'nationality']));
    final byKey = {for (final f in employeeSpec.fields) f.key: f};
    for (final f in employeeContactSpec.fields) {
      expect(f.kind, byKey[f.key]!.kind, reason: f.key);
    }
  });
}
