import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile_interven_pro/app.dart';

void main() {
  testWidgets('IntervenPro smoke test', (WidgetTester tester) async {
    await tester.pumpWidget(const ProviderScope(child: IntervenProApp()));

    expect(find.text('APPLICATION TECHNICIEN'), findsOneWidget);
  });
}
