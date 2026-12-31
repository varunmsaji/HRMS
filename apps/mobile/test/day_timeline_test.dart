import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/features/attendance/data/attendance_repository.dart';
import 'package:hrms_mobile/features/attendance/domain/day_timeline.dart';

/// Web `buildTimeline` / `punchesForDay` in `apps/web/src/lib/attendance/day-detail.test.ts`.

AttendanceDay _day({Map<String, dynamic> over = const {}}) => AttendanceDay.fromJson({
      'id': 'd-1',
      'employee_id': 'e-1',
      'attendance_date': '2026-08-10',
      'attendance_status': 'PRESENT',
      'scheduled_start': '2026-08-10T09:00:00Z',
      'scheduled_end': '2026-08-10T17:00:00Z',
      'is_locked': false,
      ...over,
    });

Punch _punch(String id, String at, String direction, [String source = 'WEB']) =>
    Punch(id: id, employeeId: 'e-1', punchTime: at, direction: direction, source: source);

void main() {
  test('orders punches and break events and labels sources', () {
    final items = buildTimeline(
      _day(),
      [_punch('2', '2026-08-10T17:20:00Z', 'OUT', 'MOBILE'), _punch('1', '2026-08-10T09:25:00Z', 'IN')],
      const [BreakEvent(id: 'b1', eventType: 'START', eventTime: '2026-08-10T13:00:00Z', breakName: 'Lunch', source: 'WEB')],
    );
    expect(items.map((i) => i.label), ['Punched in', 'Break started — Lunch', 'Punched out']);
    expect(items[2].source, 'Mobile app');
  });

  test('ends with a gap marker when the day is missing its punch-out', () {
    final items = buildTimeline(_day(over: {'missing_punch': true}), [_punch('1', '2026-08-10T09:25:00Z', 'IN')], const []);
    expect(items.last.kind, TimelineKind.missingOut);
    expect(items.last.label, 'Punch-out missing');
  });

  test('nothing is missing while the shift is still running', () {
    final running = _day(over: {'attendance_status': 'INCOMPLETE', 'missing_punch': true, 'timezone': 'UTC'});
    final now = DateTime.parse('2026-08-10T16:59:00Z');
    expect(isDayInProgress(running, now), isTrue);
    expect(isDayInProgress(running, now.add(const Duration(minutes: 2))), isFalse);
    expect(isDayInProgress(running, now.add(const Duration(days: 1))), isFalse);
    final items = buildTimeline(running, [_punch('1', '2026-08-10T09:25:00Z', 'IN')], const [], inProgress: true);
    expect(items.map((i) => i.kind), [TimelineKind.punchIn]);
  });

  test('no gap marker when the last punch is an out', () {
    final items = buildTimeline(
      _day(over: {'missing_punch': true}),
      [_punch('1', '2026-08-10T09:25:00Z', 'IN'), _punch('2', '2026-08-10T17:00:00Z', 'OUT')],
      const [],
    );
    expect(items.any((i) => i.kind == TimelineKind.missingOut), isFalse);
  });

  test('shows exactly the punches the backend owns for the day', () {
    final owned = _day(over: {
      'computation_snapshot': {
        'inputs': {
          'punch_ids': ['1', '3']
        }
      }
    });
    final kept = punchesForDay([
      _punch('1', '2026-08-10T09:00:00Z', 'IN'),
      _punch('2', '2026-08-10T12:00:00Z', 'IN'), // inside the old six-hour window, owned by another day
      _punch('3', '2026-08-11T05:30:00Z', 'OUT'), // 12.5 hours after shift end: owned, was hidden
    ], owned);
    expect(kept.map((p) => p.id), ['1', '3']);
  });

  test('a day with no owned punches shows none of the neighbouring ones', () {
    final offDay = _day(over: {
      'computation_snapshot': {'inputs': {'punch_ids': []}}
    });
    expect(punchesForDay([_punch('1', '2026-08-10T11:00:00Z', 'IN')], offDay), isEmpty);
  });

  test('an uncalculated day falls back to the list it was given', () {
    final kept = punchesForDay([_punch('1', '2026-08-10T09:00:00Z', 'IN')], _day());
    expect(kept.map((p) => p.id), ['1']);
  });

  test('skips a break event with no time and title-cases unknown sources', () {
    final items = buildTimeline(
      _day(),
      [_punch('1', '2026-08-10T09:25:00Z', 'IN', 'KIOSK')],
      const [BreakEvent(id: 'b1', eventType: 'END', eventTime: '', source: 'WEB')],
    );
    expect(items.map((i) => i.label), ['Punched in']);
    expect(items.single.source, 'Kiosk');
  });

  test('shows the site of each punch, and says when one has none', () {
    Punch at(String id, String time, String direction, String? site) =>
        Punch(id: id, employeeId: 'e-1', punchTime: time, direction: direction, source: 'WEB', workplaceName: site);
    final items = buildTimeline(
      _day(),
      [
        at('1', '2026-08-10T09:00:00Z', 'IN', 'Site A'),
        at('2', '2026-08-10T12:00:00Z', 'OUT', 'Site B'),
        at('3', '2026-08-10T13:00:00Z', 'IN', null),
      ],
      const [],
    );
    expect(items.map((i) => i.site), ['Site A', 'Site B', 'No site recorded']);
  });

  test('says nothing about sites on a day without location checks', () {
    final items = buildTimeline(_day(), [_punch('1', '2026-08-10T09:25:00Z', 'IN')], const []);
    expect(items.single.site, isNull);
  });
}
