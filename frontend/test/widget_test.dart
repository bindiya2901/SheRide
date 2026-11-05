import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sheride_app/main.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  testWidgets('SheRide App boots cleanly and renders login screen', (WidgetTester tester) async {
    await tester.pumpWidget(const SheRideApp());
    await tester.pumpAndSettle();

    // Verify Brand Title and Subtitle
    expect(find.text('SheRide'), findsOneWidget);
    expect(find.text('Ride Safe. Move Confident.'), findsOneWidget);

    // Verify Form Inputs
    expect(find.byType(TextFormField), findsNWidgets(2));
    expect(find.text('Login to SheRide'), findsOneWidget);

    // Verify Quick Role Switchers for testing
    expect(find.text('Rider'), findsOneWidget);
    expect(find.text('Driver'), findsOneWidget);
    expect(find.text('Admin'), findsOneWidget);
  });
}
