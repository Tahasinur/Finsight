import 'package:intl/intl.dart';

// USD throughout, matching the web app (frontend/src/lib/format.ts).
final _money = NumberFormat.currency(locale: 'en_US', symbol: r'$');
final _moneyWhole = NumberFormat.currency(locale: 'en_US', symbol: r'$', decimalDigits: 0);
final _day = DateFormat('d MMM yyyy');
final _month = DateFormat('MMM yyyy');

String money(double? value, {bool whole = false}) =>
    value == null || value.isNaN ? '—' : (whole ? _moneyWhole : _money).format(value);

String moneyWhole(double? value) => money(value, whole: true);

String signedMoney(double value) => '${value >= 0 ? '+' : '−'}${money(value.abs())}';

String percent(double? ratio, {int digits = 1}) =>
    ratio == null || ratio.isNaN ? '—' : '${(ratio * 100).toStringAsFixed(digits)}%';

String number(double? value, {int digits = 0}) =>
    value == null || value.isNaN ? '—' : NumberFormat.decimalPatternDigits(locale: 'en_US', decimalDigits: digits).format(value);

String count(num value) => NumberFormat.decimalPattern('en_US').format(value);

DateTime? parseDay(String? iso) => iso == null || iso.length < 7 ? null : DateTime.tryParse(iso.length == 7 ? '$iso-01' : iso.substring(0, 10));

String day(DateTime? value) => value == null ? 'No date' : _day.format(value);

String shortDate(String? iso) {
  final parsed = parseDay(iso);
  return parsed == null ? '—' : _day.format(parsed);
}

String monthLabel(String? iso) {
  final parsed = parseDay(iso);
  return parsed == null ? (iso ?? '—') : _month.format(parsed);
}

String initials(String name) {
  final parts = name.trim().split(RegExp(r'\s+')).where((part) => part.isNotEmpty).toList();
  if (parts.isEmpty) return '?';
  return parts.take(2).map((part) => part[0].toUpperCase()).join();
}

const periodLabels = {'Month': 'This month', '30days': 'Last 30 days', 'Year': 'This year'};
