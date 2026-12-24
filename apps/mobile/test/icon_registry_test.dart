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
      expect([for (final s in AppIconSize.values) s.px], [12, 16, 18, 20, 24, 32, 40]);
    });
    test('18 dp exists, sits between sm and md, and keeps the others', () {
      expect(AppIconSize.smPlus.px, 18);
      expect(AppIconSize.values.indexOf(AppIconSize.smPlus), AppIconSize.values.indexOf(AppIconSize.sm) + 1);
      expect([AppIconSize.xs.px, AppIconSize.sm.px, AppIconSize.md.px, AppIconSize.lg.px, AppIconSize.xl.px, AppIconSize.hero.px], [12, 16, 20, 24, 32, 40]);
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

  group('AppIconView sizing', () {
    double sizeOf(WidgetTester t) => t.widget<Icon>(find.byType(Icon)).size ?? -1;

    testWidgets('no size: the Icon gets null, so it inherits (default theme is 24)', (tester) async {
      await tester.pumpWidget(const MaterialApp(home: Center(child: AppIconView(AppIcon.add))));
      expect(tester.widget<Icon>(find.byType(Icon)).size, isNull);
      expect(tester.getSize(find.byType(Icon)), const Size(24, 24));
    });
    testWidgets('an IconTheme ancestor is respected', (tester) async {
      await tester.pumpWidget(const MaterialApp(home: Center(child: IconTheme(data: IconThemeData(size: 30), child: AppIconView(AppIcon.add)))));
      expect(tester.getSize(find.byType(Icon)), const Size(30, 30));
    });
    testWidgets('an explicit size beats the theme, for every size', (tester) async {
      for (final s in AppIconSize.values) {
        await tester.pumpWidget(MaterialApp(home: Center(child: IconTheme(data: const IconThemeData(size: 30), child: AppIconView(AppIcon.add, size: s)))));
        expect(sizeOf(tester), s.px, reason: '$s');
        expect(tester.getSize(find.byType(Icon)), Size(s.px, s.px), reason: '$s');
      }
    });
    testWidgets('chevronRight with no size still draws at 24 in the default theme (existing callers)', (tester) async {
      await tester.pumpWidget(const MaterialApp(home: Center(child: AppIconView(AppIcon.chevronRight))));
      expect(tester.getSize(find.byType(Icon)), const Size(24, 24));
    });
    testWidgets('button theme: icon sizes of FilledButton.icon / OutlinedButton.icon are inherited', (tester) async {
      await tester.pumpWidget(MaterialApp(
        home: Material(
          child: Column(children: [
            FilledButton.icon(onPressed: () {}, icon: const AppIconView(AppIcon.add), label: const Text('A')),
            OutlinedButton.icon(
              onPressed: () {},
              style: OutlinedButton.styleFrom(iconSize: 18),
              icon: const AppIconView(AppIcon.filter),
              label: const Text('B'),
            ),
          ]),
        ),
      ));
      final sizes = [for (final e in find.byType(Icon).evaluate()) IconTheme.of(e).size];
      expect(sizes, [18, 18]);
      // A bare Icon in the same button resolves to the same size (no behaviour change versus Icon).
      expect(tester.getSize(find.byType(Icon).first), const Size(18, 18));
      expect(tester.getSize(find.byType(Icon).last), const Size(18, 18));
    });
    testWidgets('list tile: leading/trailing use the tile theme size', (tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: ThemeData(listTileTheme: const ListTileThemeData(iconColor: Colors.green)),
        home: const Material(
          child: ListTile(leading: AppIconView(AppIcon.folder), title: Text('x'), trailing: AppIconView(AppIcon.selected)),
        ),
      ));
      for (final e in find.byType(Icon).evaluate()) {
        expect(tester.getSize(find.byWidget(e.widget)), const Size(24, 24));
      }
      expect(tester.widget<Icon>(find.byType(Icon).first).size, isNull);
    });
    testWidgets('inherited size and explicit size draw the same glyph as a bare Icon', (tester) async {
      await tester.pumpWidget(const MaterialApp(home: Column(children: [AppIconView(AppIcon.search), Icon(Icons.search_rounded)])));
      final icons = tester.widgetList<Icon>(find.byType(Icon)).toList();
      expect(icons[0].icon, icons[1].icon);
      expect(icons[0].size, icons[1].size);
    });
    testWidgets('decorative stays hidden and labelled is announced, with and without a size', (tester) async {
      final handle = tester.ensureSemantics();
      await tester.pumpWidget(const MaterialApp(home: Column(children: [
        AppIconView(AppIcon.add),
        AppIconView(AppIcon.edit, size: AppIconSize.smPlus),
        AppIconView(AppIcon.loadError, label: 'Load failed'),
        AppIconView(AppIcon.noResults, size: AppIconSize.lg, label: 'No results'),
      ])));
      expect(find.bySemanticsLabel('Load failed'), findsOneWidget);
      expect(find.bySemanticsLabel('No results'), findsOneWidget);
      expect(find.bySemanticsLabel(RegExp('^(?!Load failed|No results).+')), findsNothing);
      handle.dispose();
    });
  });

  group('Batch 1a glyphs are the ones the screens drew before', () {
    test('exact Material glyphs preserved', () {
      expect(AppIcon.selected.data(), Icons.check_rounded);
      expect(AppIcon.search.data(), Icons.search_rounded);
      expect(AppIcon.pickerExpand.data(), Icons.unfold_more_rounded);
      expect(AppIcon.filter.data(), Icons.tune_rounded);
      expect(AppIcon.dateRange.data(), Icons.date_range_rounded);
      expect(AppIcon.add.data(), Icons.add_rounded);
      expect(AppIcon.edit.data(), Icons.edit_outlined);
      expect(AppIcon.accessDenied.data(), Icons.lock_outline_rounded);
      expect(AppIcon.loadError.data(), Icons.cloud_off_rounded);
      expect(AppIcon.emptyList.data(), Icons.inbox_outlined);
      expect(AppIcon.noResults.data(), Icons.search_off_rounded);
      expect(AppIcon.folder.data(), Icons.folder_outlined);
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
