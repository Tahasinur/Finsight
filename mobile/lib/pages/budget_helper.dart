// Budget Helper (frontend/src/pages/BudgetHelper.tsx).

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/charts.dart';
import '../widgets/ui.dart';

const _labels = {
  'housing': 'Minimum housing',
  'food': 'Food target',
  'transportation': 'Transportation target',
  'health': 'Health target',
  'education': 'Education target',
  'debt_payment': 'Minimum debt payment',
  'emergency_reserve': 'Emergency reserve target',
  'discretionary': 'Discretionary spending target',
  'savings': 'Savings target',
};

class BudgetHelperPage extends StatelessWidget {
  const BudgetHelperPage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      load: (api) => api.get('/plan/budget'),
      builder: (context, data, reload) {
        final latestMonth = asMap(data['latest_month']);
        final run = asMap(data['latest']);
        return [
          const PageIntro('Search for a monthly plan that covers your minimums and makes room for priorities.'),
          const Notice(
            "Enter your net spendable monthly income. Targets are prefilled from your latest transaction month; debt and reserve targets need your input if they aren't in the ledger.",
          ),
          const SectionTitle('Your monthly targets'),
          _BudgetForm(defaults: asMap(data['defaults']), keys: asStrings(data['keys']), onSolved: reload),
          if (latestMonth['month'] != null)
            Details(title: 'Spending by category in ${latestMonth['month']}', children: [
              TableView(
                rows: [for (final e in asMap(latestMonth['spend']).entries) {'category': e.key, 'amount': e.value}],
                columns: const [Col('category', 'Category'), Col('amount', 'Spent', format: CellFormat.money)],
              ),
            ]),
          if (run.isNotEmpty) _BudgetResult(run: run),
        ];
      },
    );
  }
}

class _BudgetForm extends StatefulWidget {
  const _BudgetForm({required this.defaults, required this.keys, required this.onSolved});

  final Json defaults;
  final List<String> keys;
  final Future<void> Function() onSolved;

  @override
  State<_BudgetForm> createState() => _BudgetFormState();
}

class _BudgetFormState extends State<_BudgetForm> {
  late double _income = numOr(widget.defaults['monthly_income']);
  late final Map<String, double> _targets = {for (final key in widget.keys) key: numOr(widget.defaults[key])};
  bool _busy = false;
  String? _error;

  Future<void> _solve() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await AppScope.of(context).api.post('/plan/budget', {'monthly_income': _income, 'targets': _targets});
      await widget.onSolved();
    } catch (error) {
      if (mounted) setState(() => _error = errorMessage(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => InfoCard(children: [
        if (_error != null) Notice(_error!, kind: NoticeKind.error),
        NumberField(label: 'Net monthly income', value: _income, onChanged: (v) => _income = v),
        for (final key in widget.keys)
          NumberField(label: _labels[key] ?? titleCase(key), value: _targets[key] ?? 0, onChanged: (v) => _targets[key] = v),
        BusyButton(label: 'Search for an allocation', busyLabel: 'Searching…', busy: _busy, onPressed: _solve),
      ]);
}

class _BudgetResult extends StatelessWidget {
  const _BudgetResult({required this.run});

  final Json run;

  @override
  Widget build(BuildContext context) {
    final result = asMap(run['result']);
    final targets = asMap(run['targets']);
    final feasible = result['feasible'] == true;
    final stats = asMap(result['statistics']);
    final allocations = asMap(result['allocations']);
    final rows = [
      for (final e in allocations.entries) {'category': titleCase(e.key), 'requested': numOr(targets[e.key]), 'allocated': numOr(e.value)},
    ];
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      const SectionTitle('Suggested plan'),
      StaleNotice(stale: run['stale'] == true, what: 'allocation search'),
      Text.rich(TextSpan(children: [
        const TextSpan(text: 'Plan status: ', style: TextStyle(fontWeight: FontWeight.w700)),
        TextSpan(text: feasible ? 'A plan fits your limits' : 'No plan fits these inputs'),
        TextSpan(text: ' · ${result['status']}', style: TextStyle(color: Theme.of(context).colorScheme.onSurfaceVariant)),
      ])),
      const Gap(8),
      if (!feasible)
        Notice('${result['explanation']}', kind: NoticeKind.error)
      else ...[
        MetricGrid(children: [
          Metric(label: 'Total allocation', value: money(numOrNull(result['total_allocation']))),
          Metric(label: 'Unallocated amount', value: money(numOrNull(result['remaining_amount']))),
          Metric(label: 'Suggested optional-spending limit', value: money(numOrNull(result['discretionary_cap']))),
        ]),
        const Gap(),
        InfoCard(title: 'Suggested monthly amounts', children: [
          TableView(rows: rows, columns: const [
            Col('category', 'Category'),
            Col('requested', 'Requested', format: CellFormat.money),
            Col('allocated', 'Allocated', format: CellFormat.money),
          ]),
        ]),
        InfoCard(title: 'Allocation', children: [
          HorizontalBars(rows: [for (final r in rows) ('${r['category']}', r['allocated'] as double)], limit: 12),
        ]),
        InfoCard(title: 'Required minimums', children: [
          TableView(
            rows: [for (final e in asMap(result['constraints']).entries) {'name': e.key, 'ok': e.value == true}],
            columns: [
              const Col('name', 'Constraint'),
              Col('ok', 'Satisfied', render: (row) => Pill(row['ok'] == true ? 'Yes' : 'No', tone: row['ok'] == true ? PillTone.good : PillTone.bad)),
            ],
          ),
        ]),
        const SectionTitle('Why this plan'),
        Muted(
          'The plan protects your housing and debt minimums first, stays within your income, then gives your emergency reserve and savings '
          'more room when not every request fits. Optional spending is encouraged to stay near ${money(numOr(run['monthly_income']) * 0.2)}.',
        ),
      ],
      const Gap(),
      MetricGrid(children: [
        Metric(label: 'Plans checked', value: count(intOr(stats['nodes_explored']))),
        Metric(label: 'Plans that fit', value: count(intOr(stats['feasible_solutions']))),
      ]),
    ]);
  }
}
