// Overview (frontend/src/pages/Overview.tsx): period switcher, cash flow,
// balance and category split, savings trend, weekday activity, insight,
// recent transactions and goal progress.

import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../api/models.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/charts.dart';
import '../widgets/transaction_tile.dart';
import '../widgets/ui.dart';

const _fallbackWord = {'Month': 'this month', '30days': 'in the last 30 days', 'Year': 'this year'};
const _showingWord = {'Month': 'this month', '30days': 'the last 30 days', 'Year': 'the year to date'};
const _periodWord = {'Month': 'month', '30days': '30 days', 'Year': 'year'};
const _income = Color(0xFF10B981);
const _spending = Color(0xFFEC4899);

class OverviewPage extends StatefulWidget {
  const OverviewPage({super.key});

  @override
  State<OverviewPage> createState() => _OverviewPageState();
}

class _OverviewPageState extends State<OverviewPage> {
  String? _period; // null = the account's saved default

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      key: ValueKey(_period),
      loadingLabel: 'Loading your overview…',
      load: (api) => api.get(_period == null ? '/overview' : '/overview?period=$_period'),
      builder: (context, data, reload) => _body(context, data),
    );
  }

  List<Widget> _body(BuildContext context, Json data) {
    final scope = AppScope.of(context);
    final theme = Theme.of(context);
    final period = '${data['period'] ?? 'Month'}';
    final word = _periodWord[period] ?? 'period';
    final income = numOr(data['income']);
    final expenses = numOr(data['expenses']);
    final net = income - expenses;
    final previous = asMap(data['previous']);
    final ledgerRows = intOr(data['ledger_rows']);
    final periodRows = intOr(data['period_rows']);
    final previousRows = intOr(data['previous_rows']);
    final latest = shortDate(strOrNull(data['latest_transaction']));
    final fallback = strOrNull(data['fallback_from']);
    final weekday = asMaps(data['weekday']);
    final perDay = expenses / math.max(1, _daysBetween(data['start'], data['end']));
    final previousPerDay = numOr(previous['expenses']) / math.max(1, _daysBetween(data['previous_start'], data['previous_end']));
    final insight = asMap(data['insight']);
    final savingsRate = numOrNull(data['savings_rate']);
    final busiest = _peakDay(weekday, 'count');
    final costliest = _peakDay(weekday, 'spending');

    return [
      SegmentedButton<String>(
        segments: const [
          ButtonSegment(value: 'Month', label: Text('Month')),
          ButtonSegment(value: '30days', label: Text('30 days')),
          ButtonSegment(value: 'Year', label: Text('Year')),
        ],
        selected: {period},
        showSelectedIcon: false,
        onSelectionChanged: (selection) => setState(() => _period = selection.first),
      ),
      const Gap(),
      if (ledgerRows == 0)
        Notice(
          'Your ledger is empty.',
          child: Wrap(crossAxisAlignment: WrapCrossAlignment.center, children: [
            const Text('Your ledger is empty.'),
            TextButton(onPressed: () => scope.open('transactions'), child: const Text('Add or import transactions')),
            const Text('or load the example data from'),
            TextButton(onPressed: () => scope.open('settings'), child: const Text('Settings')),
          ]),
        ),
      if (fallback != null && periodRows > 0)
        Notice('Nothing recorded ${_fallbackWord[fallback]} yet, so this shows ${_showingWord[period]}. Your latest transaction is from $latest.'),
      if (ledgerRows > 0 && periodRows == 0)
        Notice('No transactions fall in this period. Your latest transaction is from $latest. Try the Year view.', kind: NoticeKind.warning),

      InfoCard(
        title: 'Cash flow',
        action: Muted(asMap(data['cash_flow'])['kind'] == 'monthly' ? 'By month' : 'Running totals', small: true),
        children: [
          MetricGrid(children: [
            _Stat(label: 'Income', value: moneyWhole(income), swatch: _income, delta: _Delta(current: income, previous: numOr(previous['income']))),
            _Stat(
              label: 'Spending',
              value: moneyWhole(expenses),
              swatch: _spending,
              delta: _Delta(current: expenses, previous: numOr(previous['expenses']), goodWhenUp: false),
            ),
            _Stat(label: 'Net flow', value: signedMoney(net), note: 'Income minus spending'),
            _Stat(label: 'Savings rate', value: percent(savingsRate), note: 'Share of income kept'),
          ]),
          const Gap(16),
          _CashFlowChart(data: data),
        ],
      ),

      InfoCard(
        title: 'Balance',
        children: [
          Text(money(numOr(data['balance'])), style: theme.textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w700)),
          const Gap(4),
          Muted(
            'Starting balance ${moneyWhole(numOr(data['initial_balance']))} plus all recorded flows'
            '${periodRows > 0 ? ' · ${signedMoney(net)} this $word' : ''}',
            small: true,
          ),
          const Divider(height: 28),
          if (asMaps(data['spending']).isEmpty)
            const Muted('No spending recorded in this period.')
          else
            HorizontalBars(rows: [for (final row in asMaps(data['spending'])) ('${row['category']}', numOr(row['amount']))]),
        ],
      ),

      InfoCard(
        title: 'Savings rate',
        subtitle: 'Share of income kept · last 6 recorded months',
        children: [_SavingsTrend(trend: asMaps(data['trend']))],
      ),

      if (weekday.isNotEmpty) ...[
        InfoCard(
          title: 'Transactions',
          action: busiest == null ? null : Muted('Busiest: $busiest', small: true),
          children: [
            WeekdayDots(days: [for (final d in weekday) '${d['day']}'], values: [for (final d in weekday) numOr(d['count'])], color: _income),
            const Gap(),
            Muted(
              '$periodRows this $word · vs previous period: '
              '${previousRows > 0 ? '${periodRows - previousRows >= 0 ? '+' : '−'}${(periodRows - previousRows).abs()}' : '—'}',
              small: true,
            ),
          ],
        ),
        InfoCard(
          title: 'Daily spend',
          action: costliest == null ? null : Muted('Highest: $costliest', small: true),
          children: [
            WeekdayDots(
              days: [for (final d in weekday) '${d['day']}'],
              values: [for (final d in weekday) numOr(d['spending'])],
              color: const Color(0xFF3B82F6),
            ),
            const Gap(),
            Muted('${money(perDay)} per day · vs previous: ${numOr(previous['expenses']) > 0 ? signedMoney(perDay - previousPerDay) : '—'}', small: true),
          ],
        ),
      ],

      InfoCard(
        color: theme.colorScheme.primaryContainer,
        children: [
          Row(children: [
            Icon(Icons.auto_awesome, size: 16, color: theme.colorScheme.onPrimaryContainer),
            const SizedBox(width: 6),
            Text('Insights', style: TextStyle(fontWeight: FontWeight.w700, color: theme.colorScheme.onPrimaryContainer)),
          ]),
          const Gap(8),
          Text(
            savingsRate == null ? 'No income recorded in this period yet.' : '${percent(savingsRate)} of your income stayed with you this $word.',
            style: theme.textTheme.titleMedium?.copyWith(color: theme.colorScheme.onPrimaryContainer),
          ),
          if (insight.isNotEmpty) ...[
            const Gap(8),
            Text('${insight['title']}: ${insight['text']}', style: TextStyle(color: theme.colorScheme.onPrimaryContainer)),
          ],
        ],
      ),

      InfoCard(
        title: 'Recent transactions',
        action: TextButton(onPressed: () => scope.open('transactions'), child: const Text('View all')),
        children: [
          if (asMaps(data['recent']).isEmpty)
            const Muted('No transactions yet.')
          else
            for (final row in asMaps(data['recent'])) TransactionTile(transaction: Transaction.fromJson(row)),
        ],
      ),

      InfoCard(
        title: 'Goals',
        action: TextButton(onPressed: () => scope.open('goals'), child: const Text('Plan a goal')),
        children: [
          if (asMaps(data['goals']).isEmpty)
            const Muted('No active goals yet. Plan one on the Goals page to track it here.')
          else
            for (final goal in asMaps(data['goals'])) _GoalProgress(goal: goal),
        ],
      ),
    ];
  }

  static int _daysBetween(Object? start, Object? end) {
    final a = parseDay(strOrNull(start));
    final b = parseDay(strOrNull(end));
    if (a == null || b == null) return 1;
    return b.difference(a).inDays + 1;
  }

  static String? _peakDay(List<Json> weekday, String key) {
    Json? best;
    for (final day in weekday) {
      if (best == null || numOr(day[key]) > numOr(best[key])) best = day;
    }
    return best == null || numOr(best[key]) <= 0 ? null : '${best['day']}';
  }
}

class _Stat extends StatelessWidget {
  const _Stat({required this.label, required this.value, this.swatch, this.delta, this.note});

  final String label;
  final String value;
  final Color? swatch;
  final Widget? delta;
  final String? note;

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          if (swatch != null) ...[
            Container(width: 8, height: 8, decoration: BoxDecoration(color: swatch, shape: BoxShape.circle)),
            const SizedBox(width: 6),
          ],
          Muted(label, small: true),
        ]),
        const SizedBox(height: 2),
        Text(value, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        ?delta,
        if (note != null) Muted(note!, small: true),
      ]);
}

class _Delta extends StatelessWidget {
  const _Delta({required this.current, required this.previous, this.goodWhenUp = true});

  final double current;
  final double previous;
  final bool goodWhenUp;

  @override
  Widget build(BuildContext context) {
    if (previous <= 0) return const Muted('No earlier data', small: true);
    final change = (current - previous) / previous;
    final up = change >= 0;
    return Text(
      '${up ? '▲' : '▼'} ${(change.abs() * 100).toStringAsFixed(1)}%',
      style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: up == goodWhenUp ? Colors.green.shade700 : Colors.red.shade700),
    );
  }
}

class _CashFlowChart extends StatelessWidget {
  const _CashFlowChart({required this.data});

  final Json data;

  /// At most [limit] points: the latest months, or evenly sampled running totals ending on the last one.
  static List<Json> _fit(List<Json> points, {required bool monthly, int limit = 7}) {
    if (points.length <= limit) return points;
    if (monthly) return points.sublist(points.length - limit);
    final step = (points.length - 1) / (limit - 1);
    return [for (var i = 0; i < limit; i++) points[(i * step).round()]];
  }

  @override
  Widget build(BuildContext context) {
    if (intOr(data['period_rows']) == 0) return const Muted('No income or spending recorded in this period.');
    final cashFlow = asMap(data['cash_flow']);
    final points = _fit(asMaps(cashFlow['points']), monthly: cashFlow['kind'] == 'monthly');
    return BarChartView(
      labels: [for (final p in points) '${p['label']}'],
      series: [
        Series('Income', [for (final p in points) numOr(p['income'])], _income),
        Series('Spending', [for (final p in points) numOr(p['spending'])], _spending),
      ],
    );
  }
}

class _SavingsTrend extends StatelessWidget {
  const _SavingsTrend({required this.trend});

  final List<Json> trend;

  @override
  Widget build(BuildContext context) {
    final valued = trend.where((t) => t['savings_rate'] != null).toList();
    if (valued.isEmpty) return const Muted('Record income to see how much of it you keep each month.');
    var best = valued.first;
    for (final t in valued) {
      if (numOr(t['savings_rate']) > numOr(best['savings_rate'])) best = t;
    }
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      LineChartView(
        height: 180,
        labels: [for (final t in trend) monthLabel('${t['month']}').split(' ').first],
        values: [for (final t in trend) numOrNull(t['savings_rate'])],
        valueFormat: (v) => percent(v, digits: 0),
      ),
      const Gap(6),
      Muted('Highest: ${percent(numOrNull(best['savings_rate']), digits: 0)} in ${monthLabel('${best['month']}')}', small: true),
    ]);
  }
}

class _GoalProgress extends StatelessWidget {
  const _GoalProgress({required this.goal});

  final Json goal;

  @override
  Widget build(BuildContext context) {
    final target = numOr(goal['target_amount']);
    final saved = numOr(goal['current_savings']);
    final ratio = target > 0 ? (saved / target).clamp(0.0, 1.0) : 0.0;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Expanded(child: Text('${goal['goal_name']}', style: const TextStyle(fontWeight: FontWeight.w600))),
          Text('${(ratio * 100).round()}%'),
        ]),
        const SizedBox(height: 6),
        ClipRRect(borderRadius: BorderRadius.circular(4), child: LinearProgressIndicator(value: ratio, minHeight: 8)),
        const SizedBox(height: 4),
        Muted('${moneyWhole(saved)} of ${moneyWhole(target)} · by ${monthLabel(strOrNull(goal['deadline_date']))}', small: true),
      ]),
    );
  }
}
