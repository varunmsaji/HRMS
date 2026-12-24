import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/time.dart';

// Phase 1, item 3: one formatter, following the device's 12/24-hour setting, with the company
// zone (never the device zone) deciding which wall clock is shown.
void main() {
  tearDown(() => deviceUses24HourClock = false);

  group('12-hour device', () {
    test('midnight, noon and ordinary hours', () {
      expect(formatHourMinute(0, 0), '12:00 am');
      expect(formatHourMinute(0, 5), '12:05 am');
      expect(formatHourMinute(12, 0), '12:00 pm');
      expect(formatHourMinute(13, 45), '1:45 pm');
      expect(formatHourMinute(23, 59), '11:59 pm');
    });
  });

  group('24-hour device', () {
    setUp(() => deviceUses24HourClock = true);

    test('midnight, noon and ordinary hours', () {
      expect(formatHourMinute(0, 0), '00:00');
      expect(formatHourMinute(12, 0), '12:00');
      expect(formatHourMinute(13, 45), '13:45');
      expect(formatHourMinute(23, 59), '23:59');
    });

    test('every clock time follows the setting, in the company zone', () {
      // 03:30 UTC is 09:00 in Kolkata.
      expect(formatClockTime('2026-10-01T03:30:00Z', 'Asia/Kolkata'), '09:00 IST');
      expect(formatClockTime('2026-10-01T03:30:00Z', 'Asia/Kolkata', withZone: false), '09:00');
      expect(formatDateTime('2026-10-01T15:05:00Z', 'Asia/Kolkata'), '1 Oct 2026, 20:35 IST');
      expect(formatHhmm12('09:30:00'), '09:30');
      expect(formatHhmm12('18:30'), '18:30');
    });

    test('a night shift keeps its date, and midnight is 00:xx not 24:xx', () {
      // 18:30 UTC on 30 Sep is 00:00 on 1 Oct in Kolkata.
      expect(formatClockOnDay('2026-09-30T18:30:00Z', 'Asia/Kolkata', '2026-09-30'), '1 Oct, 00:00');
      expect(formatClockOnDay('2026-09-30T18:30:00Z', 'Asia/Kolkata', '2026-10-01'), '00:00');
    });
  });

  test('an explicit use24Hour overrides the device either way', () {
    deviceUses24HourClock = true;
    expect(formatClockTime('2026-10-01T03:30:00Z', 'Asia/Kolkata', use24Hour: false), '9:00 am IST');
    deviceUses24HourClock = false;
    expect(formatClockTime('2026-10-01T03:30:00Z', 'Asia/Kolkata', use24Hour: true), '09:00 IST');
    expect(formatClock24('2026-10-01T03:30:00Z', 'Asia/Kolkata'), '09:00');
  });

  test('the same instant is shown on the company wall clock whatever the device zone', () {
    // A device in London and one in Kolkata hold the same instant; only the company zone decides.
    const instant = '2026-07-01T22:45:00Z';
    expect(formatClockTime(instant, 'Asia/Kolkata', withZone: false), '4:15 am');
    expect(formatClockTime(instant, 'Europe/London', withZone: false), '11:45 pm');
    expect(dateInZone(instant, 'Asia/Kolkata'), '2026-07-02'); // the business date crosses midnight
    expect(dateInZone(instant, 'Europe/London'), '2026-07-01');
  });

  test('overnight shift hours are written, not recomputed', () {
    expect(formatHhmm12('22:00'), '10:00 pm');
    expect(formatHhmm12('06:00'), '6:00 am');
  });

  test('missing or invalid times show a dash or null, never a made-up time', () {
    expect(formatClockTime(null, 'Asia/Kolkata'), '—');
    expect(formatClockTime('', 'Asia/Kolkata'), '—');
    expect(formatClockTime('not a time', 'Asia/Kolkata'), '—');
    expect(formatDateTime('nope', 'Asia/Kolkata'), '—');
    expect(formatHhmm12(null), isNull);
    expect(formatHhmm12('24:00'), isNull);
    expect(formatHhmm12('09:75'), isNull);
    expect(formatHhmm12('soon'), isNull);
  });
}
