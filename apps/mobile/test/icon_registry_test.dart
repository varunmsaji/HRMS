import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/icons/app_icon.dart';
import 'package:hrms_mobile/core/icons/app_icon_set.dart';
import 'package:hrms_mobile/core/icons/app_icon_widget.dart';
import 'package:hrms_mobile/core/icons/material_set.dart';
import 'package:hrms_mobile/core/nav/nav_entries.dart';
import 'package:hrms_mobile/core/widgets/employee/status_map.dart';

void main() {
  group('Material set', () {
    test('every AppIcon resolves in every style to a Material glyph', () {
      for (final icon in AppIcon.values) {
        for (final style in AppIconStyle.values) {
          final data = const MaterialIconSet().resolve(icon, style);
          expect(data.fontFamily, 'MaterialIcons', reason: '$icon/$style');
          expect(data.codePoint, isNonZero, reason: '$icon/$style');
        }
      }
    });

    test('the global set is the Material set and .data() uses it', () {
      expect(appIconSet, isA<MaterialIconSet>());
      expect(AppIcon.home.data(), Icons.home_outlined);
      expect(AppIcon.home.data(AppIconStyle.fill), Icons.home_rounded);
    });

    test('duotone falls back to the regular glyph, never another icon', () {
      for (final icon in AppIcon.values) {
        expect(appIconSet.resolve(icon, AppIconStyle.duotone), appIconSet.resolve(icon, AppIconStyle.regular), reason: '$icon');
      }
    });
  });

  group('sizes and styles', () {
    test('standard sizes are fixed and increasing', () {
      expect([for (final s in AppIconSize.values) s.px], [12, 16, 20, 24, 32, 40]);
    });
    test('supported styles', () {
      expect(AppIconStyle.values, [AppIconStyle.regular, AppIconStyle.fill, AppIconStyle.duotone]);
    });
  });

  group('AppIconView semantics', () {
    testWidgets('size, colour and style come through', (tester) async {
      await tester.pumpWidget(const MaterialApp(home: AppIconView(AppIcon.leave, size: AppIconSize.sm, style: AppIconStyle.fill, color: Colors.red)));
      final icon = tester.widget<Icon>(find.byType(Icon));
      expect(icon.icon, Icons.event_available_rounded);
      expect(icon.size, 16);
      expect(icon.color, Colors.red);
    });

    testWidgets('no label: decorative, adds nothing to the semantics tree', (tester) async {
      final handle = tester.ensureSemantics();
      await tester.pumpWidget(const MaterialApp(home: Center(child: AppIconView(AppIcon.chevronRight))));
      expect(find.bySemanticsLabel(RegExp('.+')), findsNothing);
      expect(find.descendant(of: find.byType(AppIconView), matching: find.byType(ExcludeSemantics)), findsWidgets);
      handle.dispose();
    });

    testWidgets('a label is announced', (tester) async {
      final handle = tester.ensureSemantics();
      await tester.pumpWidget(const MaterialApp(home: Center(child: AppIconView(AppIcon.statusDanger, label: 'Absent'))));
      expect(find.bySemanticsLabel('Absent'), findsOneWidget);
      handle.dispose();
    });
  });

  group('navigation icons', () {
    test('bottom-nav tabs resolve to the glyphs the shell shows today (idle outlined, selected rounded)', () {
      const idle = [AppIcon.home, AppIcon.attendance, AppIcon.leave, AppIcon.payslips, AppIcon.more];
      expect([for (final i in idle) i.data()], [Icons.home_outlined, Icons.schedule_outlined, Icons.event_available_outlined, Icons.receipt_long_outlined, Icons.more_horiz_rounded]);
      expect([for (final i in idle) i.data(AppIconStyle.fill)], [Icons.home_rounded, Icons.schedule_rounded, Icons.event_available_rounded, Icons.receipt_long_rounded, Icons.more_horiz_rounded]);
    });

    List<NavEntry> all() => [
          ...employeeNavEntries,
          ...navQuickLinks.items,
          for (final g in navSettingsGroups) ...g.items,
        ];

    test('every nav entry resolves through the registry', () {
      for (final e in all()) {
        expect(e.icon, e.appIcon.data(), reason: e.label);
      }
    });

    test('different concepts never share a glyph (Leave vs Shift Rosters, Holiday vs My Calendar)', () {
      final byGlyph = <IconData, AppIcon>{};
      for (final e in all()) {
        final seen = byGlyph[e.icon];
        if (seen != null) expect(seen, e.appIcon, reason: '${e.label} shares a glyph with a different concept ($seen)');
        byGlyph[e.icon] = e.appIcon;
      }
      expect(AppIcon.shiftRosters.data(), isNot(AppIcon.leave.data()));
      expect(AppIcon.shiftRosters.data(AppIconStyle.fill), isNot(AppIcon.leave.data(AppIconStyle.fill)));
    });

    test('a tab glyph appears in a menu only for the same concept (My Payslips)', () {
      final tabs = {for (final i in [AppIcon.home, AppIcon.attendance, AppIcon.leave, AppIcon.payslips, AppIcon.more]) i.data(): i};
      for (final e in all()) {
        final tab = tabs[e.icon];
        if (tab != null) expect(e.appIcon, tab, reason: e.label);
      }
    });
  });

  group('status glyphs', () {
    test('every status kind has its own glyph, so colour is never the only signal', () {
      final glyphs = [for (final k in StatusKind.values) glyphFor(k)];
      expect(glyphs.toSet().length, StatusKind.values.length);
    });
    test('glyphs kept from before', () {
      expect(glyphFor(StatusKind.success), Icons.check_rounded);
      expect(glyphFor(StatusKind.holiday), Icons.circle);
      expect(glyphFor(StatusKind.wfh), Icons.home_outlined);
    });
  });
}
