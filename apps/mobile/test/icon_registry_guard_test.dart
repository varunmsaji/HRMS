import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// Static guard for the icon registry migration. Direct `Icons.*` references are allowed only in
/// `lib/core/icons/` and in the files listed (with a ceiling) in `test/icon_registry_baseline.txt`.
/// The count may fall as modules are migrated, but it may not grow, and no new file may start using
/// `Icons.*`. When you migrate a file, lower or delete its line in the baseline.
void main() {
  test('no new direct Material icon references outside lib/core/icons', () {
    final baseline = <String, int>{};
    for (final line in File('test/icon_registry_baseline.txt').readAsLinesSync()) {
      final t = line.trim();
      if (t.isEmpty || t.startsWith('#')) continue;
      final i = t.lastIndexOf(' ');
      baseline[t.substring(0, i)] = int.parse(t.substring(i + 1));
    }
    final pattern = RegExp(r'\bIcons\.[a-z]');
    final over = <String>[];
    final stale = <String>[];
    final actual = <String, int>{};
    for (final f in Directory('lib').listSync(recursive: true).whereType<File>()) {
      final path = f.path.replaceAll('\\', '/');
      if (!path.endsWith('.dart') || path.startsWith('lib/core/icons/')) continue;
      final n = pattern.allMatches(f.readAsStringSync()).length;
      if (n == 0) continue;
      actual[path] = n;
      final allowed = baseline[path] ?? 0;
      if (n > allowed) over.add('$path: $n direct Icons.* references, baseline allows $allowed. Use an AppIcon (lib/core/icons).');
    }
    for (final e in baseline.entries) {
      if ((actual[e.key] ?? 0) < e.value) stale.add('${e.key}: ${actual[e.key] ?? 0} (baseline ${e.value})');
    }
    expect(over, isEmpty, reason: over.join('\n'));
    // Not a failure: a reminder to lower the ceiling so it keeps ratcheting down.
    if (stale.isNotEmpty) {
      // ignore: avoid_print
      print('icon baseline can be lowered:\n${stale.join('\n')}');
    }
  });

  test('the registry itself is the only place that imports the Material icon table by name', () {
    final material = File('lib/core/icons/material_set.dart').readAsStringSync();
    expect(material.contains('Icons.'), isTrue);
    for (final f in Directory('lib/core/icons').listSync().whereType<File>()) {
      if (f.path.endsWith('material_set.dart')) continue;
      expect(RegExp(r'\bIcons\.[a-z]').hasMatch(f.readAsStringSync()), isFalse, reason: f.path);
    }
  });
}
