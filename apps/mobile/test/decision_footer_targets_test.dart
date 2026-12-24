import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hrms_mobile/core/requests/decision_center_view.dart';
import 'package:hrms_mobile/core/theme/app_theme.dart';

import 'support/test_themes.dart';

// Phase 1, item 5: Approve and Reject on a decision card are at least 48 dp tall, at every width
// and text size, without changing what they do.
Future<void> _pump(WidgetTester tester, {required double width, double scale = 1.0, VoidCallback? onDecline, VoidCallback? onApprove}) async {
  tester.view.physicalSize = Size(width, 800) * 3;
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(MaterialApp(
    theme: AppTheme.employee,
    builder: (c, child) => MediaQuery(data: MediaQuery.of(c).copyWith(textScaler: TextScaler.linear(scale)), child: child!),
    home: Scaffold(
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: DecisionCardFooter(detailsLabel: 'View full details', onDetails: () {}, approveLabel: 'Approve leave', onDecline: onDecline, onApprove: onApprove),
      ),
    ),
  ));
  await tester.pumpAndSettle();
}

void main() {
  setUpAll(primeThemes);

  for (final w in [320.0, 360.0, 412.0]) {
    for (final scale in [1.0, 1.3, 2.0]) {
      testWidgets('Approve and Reject are >= 48 dp at ${w.toInt()}dp, text x$scale, with no overflow', (tester) async {
        await _pump(tester, width: w, scale: scale, onDecline: () {}, onApprove: () {});
        expect(tester.takeException(), isNull);
        expect(tester.getSize(find.widgetWithText(FilledButton, 'Approve leave')).height, greaterThanOrEqualTo(48));
        expect(tester.getSize(find.widgetWithText(OutlinedButton, 'Reject')).height, greaterThanOrEqualTo(48));
      });
    }
  }

  testWidgets('each button calls its own callback once per tap', (tester) async {
    var approved = 0, rejected = 0;
    await _pump(tester, width: 360, onDecline: () => rejected++, onApprove: () => approved++);
    await tester.tap(find.text('Approve leave'));
    expect((approved, rejected), (1, 0));
    await tester.tap(find.text('Reject'));
    expect((approved, rejected), (1, 1));
  });

  testWidgets('no decision permission (no callbacks): no Approve or Reject, details stay', (tester) async {
    await _pump(tester, width: 360);
    expect(find.text('Approve leave'), findsNothing);
    expect(find.text('Reject'), findsNothing);
    expect(find.text('View full details'), findsOneWidget);
  });

  testWidgets('the two buttons stay distinct: Reject is outlined red, Approve is filled', (tester) async {
    await _pump(tester, width: 360, onDecline: () {}, onApprove: () {});
    expect(find.widgetWithText(OutlinedButton, 'Reject'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Approve leave'), findsOneWidget);
  });

  testWidgets('screen readers get both as buttons with their labels', (tester) async {
    await _pump(tester, width: 360, onDecline: () {}, onApprove: () {});
    expect(find.bySemanticsLabel(RegExp('Approve leave')), findsWidgets);
    expect(find.bySemanticsLabel(RegExp('Reject')), findsWidgets);
  });
}
