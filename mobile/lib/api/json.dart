// Null-safe readers for the API's JSON (numbers may arrive as int or double, and
// pandas output uses null for missing values).

typedef Json = Map<String, dynamic>;

Json asMap(Object? value) => value is Json ? value : const {};

List<Map<String, dynamic>> asMaps(Object? value) =>
    value is List ? value.whereType<Map<String, dynamic>>().toList() : const [];

List<String> asStrings(Object? value) => value is List ? value.map((item) => '$item').toList() : const [];

double? numOrNull(Object? value) => value is num ? value.toDouble() : null;

double numOr(Object? value, [double fallback = 0]) => value is num ? value.toDouble() : fallback;

int intOr(Object? value, [int fallback = 0]) => value is num ? value.toInt() : fallback;

String? strOrNull(Object? value) => value == null ? null : '$value';

String isoDate(DateTime date) =>
    '${date.year.toString().padLeft(4, '0')}-${date.month.toString().padLeft(2, '0')}-${date.day.toString().padLeft(2, '0')}';

/// "housing" / "debt_payment" → "Housing" / "Debt Payment".
String titleCase(String text) => text
    .replaceAll('_', ' ')
    .split(' ')
    .where((word) => word.isNotEmpty)
    .map((word) => word[0].toUpperCase() + word.substring(1))
    .join(' ');
