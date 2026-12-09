import 'package:finsight_mobile/api/client.dart';
import 'package:finsight_mobile/api/json.dart';
import 'package:finsight_mobile/api/models.dart';
import 'package:finsight_mobile/format.dart';
import 'package:finsight_mobile/nav.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('server address gets a scheme and loses trailing slashes', () {
    expect(ApiClient.normalizeServer('192.168.0.10:8000/'), 'http://192.168.0.10:8000');
    expect(ApiClient.normalizeServer('https://finsight.example.com//'), 'https://finsight.example.com');
    expect(ApiClient.normalizeServer('  '), ApiClient.defaultServer);
  });

  test('FastAPI error details become readable messages', () {
    expect(ApiClient.messageFrom({'detail': 'Sign in to continue.'}, 'x'), 'Sign in to continue.');
    expect(
      ApiClient.messageFrom({
        'detail': [
          {'loc': ['body', 'amount'], 'msg': 'must be greater than 0'}
        ]
      }, 'x'),
      'amount: must be greater than 0',
    );
    expect(ApiClient.messageFrom(null, 'fallback'), 'fallback');
  });

  test('new transactions send ISO dates', () {
    final json = NewTransaction(
      date: DateTime(2026, 3, 7),
      type: 'expense',
      category: 'Food',
      amount: 12.5,
      description: 'Lunch',
    ).toJson();
    expect(json['date'], '2026-03-07');
  });

  test('JSON helpers tolerate nulls and wrong types', () {
    expect(asMap(null), isEmpty);
    expect(asMaps([{'a': 1}, 'x', null]), hasLength(1));
    expect(asStrings(null), isEmpty);
    expect(numOrNull(null), isNull);
    expect(numOr('3'), 0);
    expect(intOr(4.7), 4);
    expect(titleCase('debt_payment'), 'Debt Payment');
  });

  test('formatting matches the web app', () {
    expect(money(1234.5), r'$1,234.50');
    expect(moneyWhole(1234.5), r'$1,235');
    expect(percent(0.256), '25.6%');
    expect(percent(null), '—');
    expect(monthLabel('2026-03'), 'Mar 2026');
  });

  test('admin pages are hidden from regular users', () {
    List<String> slugs(bool admin) => [for (final (_, pages) in navSections(isAdmin: admin)) ...pages.map((p) => p.slug)];
    expect(slugs(false), isNot(contains('admin')));
    expect(slugs(false), isNot(contains('model-evaluation')));
    expect(slugs(true), containsAll(['admin', 'model-evaluation']));
    expect(slugs(true), hasLength(16));
    expect(pageBySlug('nope').slug, 'overview');
  });
}
