// Renders every page against real API payloads captured from the FastAPI app
// (test/fixtures/api_pages.json: an empty ledger, then the demo ledger with the
// planners run once). Catches JSON-shape mistakes and phone-width overflows.

import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:finsight_mobile/api/client.dart';
import 'package:finsight_mobile/api/models.dart';
import 'package:finsight_mobile/app_scope.dart';
import 'package:finsight_mobile/nav.dart';
import 'package:finsight_mobile/theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class FixtureApi extends ApiClient {
  FixtureApi(this.payloads);

  final Map<String, dynamic> payloads;
  final requests = <String>[];

  Json _lookup(String key) {
    requests.add(key);
    final value = payloads[key];
    if (value is Map<String, dynamic>) return value;
    if (value == null && key.startsWith('GET ')) throw StateError('No fixture for $key');
    return const {};
  }

  @override
  Future<Json> get(String path) async => _lookup('GET $path');

  @override
  Future<Json> post(String path, [Json? body]) async => _lookup('POST $path');

  @override
  Future<Json> put(String path, Json body) async => _lookup('PUT $path');

  @override
  Future<Json> patch(String path, Json body) async => _lookup('PATCH $path');

  @override
  Future<Json> delete(String path) async => _lookup('DELETE $path');

  @override
  Future<Ledger> transactions() async => Ledger.fromJson(await get('/transactions'));

  @override
  Future<Uint8List> download(String path) async => Uint8List(0);
}

final _admin = User(userId: 'fixture', email: 'admin@finsight.test', displayName: 'Fixture Admin', role: 'admin');

Map<String, dynamic> _state(String name) {
  final all = jsonDecode(File('test/fixtures/api_pages.json').readAsStringSync()) as Map<String, dynamic>;
  final state = all[name] as Map<String, dynamic>;
  // Fixture keys are plain paths for GETs and "POST /path" for posts.
  return {for (final e in state.entries) e.key.startsWith('/') ? 'GET ${e.key}' : e.key: e.value};
}

Future<FixtureApi> _pumpPage(WidgetTester tester, NavPage page, Map<String, dynamic> payloads, {bool dark = false}) async {
  // A phone-width viewport tall enough for the ListView to build every section.
  tester.view.devicePixelRatio = 3;
  tester.view.physicalSize = const Size(400 * 3, 24000 * 3);
  addTearDown(tester.view.reset);

  final api = FixtureApi(payloads);
  await tester.pumpWidget(MaterialApp(
    theme: ThemeData(brightness: dark ? Brightness.dark : Brightness.light),
    home: Scaffold(
      body: AppScope(
        api: api,
        user: _admin,
        onError: (error) => 'Error: $error',
        open: (_) {},
        dataChanged: () {},
        userChanged: () {},
        dataVersion: 0,
        child: Builder(builder: page.builder),
      ),
    ),
  ));
  for (var i = 0; i < 5; i++) {
    await tester.pump(const Duration(milliseconds: 50));
  }
  return api;
}

void main() {
  for (final state in ['empty', 'demo']) {
    group('$state ledger', () {
      for (final page in navPages) {
        testWidgets('${page.label} renders', (tester) async {
          await _pumpPage(tester, page, _state(state));
          expect(tester.takeException(), isNull);
          expect(find.text('Try again'), findsNothing, reason: '${page.label} showed its error view');
          expect(find.textContaining('Error: '), findsNothing);
          expect(find.byType(CircularProgressIndicator), findsNothing, reason: '${page.label} is still loading');
        });
      }
    });
  }

  group('demo ledger, dark theme', () {
    for (final page in navPages) {
      testWidgets('${page.label} renders', (tester) async {
        await _pumpPage(tester, page, _state('demo'), dark: true);
        expect(tester.takeException(), isNull);
        expect(find.text('Try again'), findsNothing);
      });
    }
  });

  testWidgets('Settings switches the app theme', (tester) async {
    addTearDown(() => themeController.value = ThemeMode.system);
    await _pumpPage(tester, pageBySlug('settings'), _state('demo'));
    expect(find.text('Appearance'), findsOneWidget);
    await tester.tap(find.text('Dark'));
    await tester.pump();
    expect(themeController.value, ThemeMode.dark);
    await tester.tap(find.text('Light'));
    await tester.pump();
    expect(themeController.value, ThemeMode.light);
    expect(tester.takeException(), isNull);
  });

  testWidgets('Overview switches period', (tester) async {
    final api = await _pumpPage(tester, pageBySlug('overview'), _state('demo'));
    await tester.tap(find.text('Month'));
    for (var i = 0; i < 5; i++) {
      await tester.pump(const Duration(milliseconds: 50));
    }
    expect(api.requests, contains('GET /overview?period=Month'));
    expect(find.textContaining('Try the Year view'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('Risk Score shows the engineered inputs', (tester) async {
    final api = await _pumpPage(tester, pageBySlug('risk'), _state('demo'));
    await tester.tap(find.text('Build model inputs'));
    for (var i = 0; i < 5; i++) {
      await tester.pump(const Duration(milliseconds: 50));
    }
    expect(api.requests, contains('POST /insights/risk/features'));
    expect(find.text('What the model would read'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('demo Overview shows real figures', (tester) async {
    await _pumpPage(tester, pageBySlug('overview'), _state('demo'));
    expect(find.text('Cash flow'), findsOneWidget);
    expect(find.text('Recent transactions'), findsOneWidget);
    expect(find.text('New laptop'), findsOneWidget);
  });
}
