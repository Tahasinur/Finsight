import 'package:finsight_mobile/api/client.dart';
import 'package:finsight_mobile/screens/login_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  testWidgets('sign-in screen validates before calling the API', (tester) async {
    var signedIn = false;
    await tester.pumpWidget(MaterialApp(
      home: LoginScreen(api: ApiClient(), onSignedIn: (_) => signedIn = true),
    ));

    expect(find.text('FinSight'), findsOneWidget);
    expect(find.text('Server: ${ApiClient.defaultServer}'), findsOneWidget);

    await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.pump();

    expect(find.text('Enter your email address.'), findsOneWidget);
    expect(find.text('Enter your password.'), findsOneWidget);
    expect(signedIn, isFalse);
  });

  testWidgets('server field can be shown for a real phone', (tester) async {
    await tester.pumpWidget(MaterialApp(home: LoginScreen(api: ApiClient(), onSignedIn: (_) {})));
    await tester.tap(find.textContaining('Server:'));
    await tester.pump();
    expect(find.widgetWithText(TextFormField, 'Server address'), findsOneWidget);
  });

  testWidgets('register mode asks for a name and a matching password', (tester) async {
    await tester.pumpWidget(MaterialApp(home: LoginScreen(api: ApiClient(), onSignedIn: (_) {})));
    await tester.tap(find.text('New to FinSight? Create an account'));
    await tester.pump();
    expect(find.widgetWithText(TextFormField, 'Display name'), findsOneWidget);
    expect(find.widgetWithText(TextFormField, 'Confirm password'), findsOneWidget);

    await tester.enterText(find.widgetWithText(TextFormField, 'Password'), 'longpassword1');
    await tester.enterText(find.widgetWithText(TextFormField, 'Confirm password'), 'different');
    await tester.ensureVisible(find.widgetWithText(FilledButton, 'Create account'));
    await tester.tap(find.widgetWithText(FilledButton, 'Create account'));
    await tester.pump();
    expect(find.text('Enter a display name.'), findsOneWidget);
    expect(find.text('The two passwords do not match.'), findsOneWidget);
  });
}
