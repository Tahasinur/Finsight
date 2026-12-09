// Should I Buy This? (frontend/src/pages/ShouldIBuy.tsx).

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/ui.dart';

// (background, text) per verdict, for the light and dark themes (same values as the web tokens).
const _verdictColors = {
  'Strong Yes': (Color(0xFFD1FAE5), Color(0xFF065F46)),
  'Cautious Yes': (Color(0xFFFEF3C7), Color(0xFF92400E)),
  'Better Wait': (Color(0xFFFFEDD5), Color(0xFF9A3412)),
  'No': (Color(0xFFFEE2E2), Color(0xFF991B1B)),
};
const _verdictColorsDark = {
  'Strong Yes': (Color(0xFF10382A), Color(0xFFA7F3D0)),
  'Cautious Yes': (Color(0xFF3A2E0C), Color(0xFFFDE68A)),
  'Better Wait': (Color(0xFF3D2412), Color(0xFFFED7AA)),
  'No': (Color(0xFF3F1717), Color(0xFFFECACA)),
};

class ShouldIBuyPage extends StatelessWidget {
  const ShouldIBuyPage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      loadingLabel: 'Preparing the purchase check…',
      load: (api) => api.get('/plan/purchase'),
      builder: (context, data, reload) {
        final c = asMap(data['context']);
        final run = asMap(data['latest']);
        return [
          const PageIntro('Check how a purchase may affect your monthly budget and the goals you have saved.'),
          const Notice('This estimate learns from labelled synthetic examples, not real purchase outcomes. Use it as a thinking aid, not financial advice.',
              kind: NoticeKind.warning),
          const Gap(8),
          MetricGrid(children: [
            Metric(label: 'Recorded monthly income', value: money(numOrNull(c['monthly_income']))),
            Metric(label: 'Recorded monthly spending', value: money(numOrNull(c['monthly_expenses']))),
            Metric(label: 'Recorded savings rate', value: percent(numOrNull(c['savings_rate']))),
            Metric(label: 'Spending pattern', value: '${c['consumer_type'] ?? '—'}', hint: strOrNull(c['consumer_note'])),
          ]),
          const SectionTitle('Check a purchase'),
          _PurchaseForm(context: c, onChecked: reload),
          if (run.isNotEmpty) _PurchaseResult(run: run, classNames: asStrings(data['class_names'])),
        ];
      },
    );
  }
}

class _PurchaseForm extends StatefulWidget {
  const _PurchaseForm({required this.context, required this.onChecked});

  final Json context;
  final Future<void> Function() onChecked;

  @override
  State<_PurchaseForm> createState() => _PurchaseFormState();
}

class _PurchaseFormState extends State<_PurchaseForm> {
  final _item = TextEditingController();
  late String? _category = asStrings(widget.context['categories']).firstOrNull;
  double _price = 0;
  late double _balance = numOr(widget.context['ledger_balance']);
  late double _daysLeft = numOr(widget.context['days_left_default']);
  double _urgency = 3;
  String _goalId = '';
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _item.dispose();
    super.dispose();
  }

  Future<void> _check() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await AppScope.of(context).api.post('/plan/purchase', {
        'item_name': _item.text.trim(),
        'category': _category ?? '',
        'price': _price,
        'balance': _balance,
        'days_left': _daysLeft.round(),
        'urgency': _urgency.round(),
        'goal_id': _goalId.isEmpty ? null : _goalId,
      });
      await widget.onChecked();
    } catch (error) {
      if (mounted) setState(() => _error = errorMessage(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final goals = asMaps(widget.context['goals']);
    return InfoCard(children: [
      if (_error != null) Notice(_error!, kind: NoticeKind.error),
      TextInput(controller: _item, label: 'What are you thinking of buying?', maxLength: 100),
      Dropdown<String>(
        label: 'Category',
        value: _category,
        items: asStrings(widget.context['categories']),
        onChanged: (value) => setState(() => _category = value),
      ),
      NumberField(label: 'Price (USD)', value: _price, onChanged: (v) => _price = v),
      NumberField(
        label: 'Your current available balance',
        value: _balance,
        onChanged: (v) => _balance = v,
        hint: 'Prefilled from your recorded net flow. Replace it with your real available cash; no bank is connected.',
      ),
      NumberField(label: 'Days left this month', value: _daysLeft, decimals: false, onChanged: (v) => _daysLeft = v.clamp(0, 31)),
      LabeledSlider(
        label: 'How important is this purchase? ${_urgency.round()} of 5',
        value: _urgency,
        min: 1,
        max: 5,
        divisions: 4,
        onChanged: (v) => setState(() => _urgency = v),
      ),
      Dropdown<String>(
        label: 'Goal this purchase could affect (optional)',
        value: _goalId,
        items: ['', for (final g in goals) '${g['goal_id']}'],
        labelOf: (id) {
          if (id.isEmpty) return 'No goal selected';
          final g = goals.firstWhere((goal) => '${goal['goal_id']}' == id);
          return '${g['goal_name']} · ${g['deadline_date']} · ${moneyWhole(numOrNull(g['target_amount']))}';
        },
        onChanged: (value) => setState(() => _goalId = value ?? ''),
      ),
      BusyButton(label: 'Check this purchase', busyLabel: 'Checking…', busy: _busy, onPressed: _check),
    ]);
  }
}

class _PurchaseResult extends StatelessWidget {
  const _PurchaseResult({required this.run, required this.classNames});

  final Json run;
  final List<String> classNames;

  @override
  Widget build(BuildContext context) {
    final prediction = asMap(run['prediction']);
    final verdict = '${prediction['verdict'] ?? '—'}';
    final palette = Theme.of(context).brightness == Brightness.dark ? _verdictColorsDark : _verdictColors;
    final (background, foreground) = palette[verdict] ?? palette['Cautious Yes']!;
    final goal = asMap(run['goal']);
    final impact = asMap(run['goal_impact']);
    final reasons = asStrings(run['reasons']);
    final featureTable = asMaps(run['feature_table']);
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      const SectionTitle('Result'),
      StaleNotice(stale: run['stale'] == true, what: 'check'),
      Container(
        padding: const EdgeInsets.all(20),
        margin: const EdgeInsets.only(bottom: 12),
        decoration: BoxDecoration(color: background, borderRadius: BorderRadius.circular(16)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('PURCHASE CHECK', style: TextStyle(color: foreground, fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 1)),
          Text(verdict, style: TextStyle(color: foreground, fontSize: 30, fontWeight: FontWeight.w800)),
          Text('${run['item_name']} · ${money(numOrNull(run['price']))}', style: TextStyle(color: foreground, fontWeight: FontWeight.w600)),
        ]),
      ),
      MetricGrid(children: [
        Metric(label: 'Main estimate', value: verdict),
        Metric(label: 'Estimate confidence', value: percent(numOrNull(prediction['confidence'])), hint: 'From synthetic training examples, not real outcomes.'),
        Metric(label: 'Your spending style', value: '${run['consumer_type'] ?? '—'}'),
      ]),
      const Gap(),
      for (final (label, key) in [('Main estimate', 'logistic_regression'), ('Second opinion', 'knn')])
        InfoCard(
          title: '$label: ${asMap(prediction[key])['predicted_class']}',
          children: [
            TableView(
              rows: [
                for (final name in classNames) {'name': name, 'p': numOr(asMap(asMap(prediction[key])['probabilities'])[name])},
              ],
              columns: const [Col('name', 'Verdict'), Col('p', 'Model probability', format: CellFormat.percent)],
            ),
          ],
        ),
      if (reasons.isNotEmpty)
        InfoCard(title: 'Why this result', children: [
          for (final reason in reasons) Padding(padding: const EdgeInsets.only(bottom: 6), child: Text('•  $reason')),
        ]),
      const SectionTitle('Goal impact'),
      if (goal.isEmpty || impact.isEmpty)
        const Notice('Select one of your saved goals during the next check to estimate the deadline impact.')
      else ...[
        Text('${goal['goal_name']} · target ${money(numOrNull(goal['target_amount']))} by ${goal['deadline_date']}',
            style: const TextStyle(fontWeight: FontWeight.w600)),
        const Gap(8),
        MetricGrid(children: [
          Metric(
            label: 'Extra time at current saving pace',
            value: impact['extra_months'] == null ? 'Saving pace not set' : '${impact['extra_months']} months',
          ),
          Metric(label: 'Extra monthly saving to offset purchase', value: money(numOrNull(impact['extra_monthly_savings']))),
        ]),
        const Gap(6),
        Muted(
          "Assumes the purchase amount would otherwise go toward this goal, over a ${impact['months_to_deadline']}-month window at the goal's saved monthly limit.",
          small: true,
        ),
      ],
      if (run['alternative'] != null) Notice('Alternative: ${run['alternative']}'),
      if (featureTable.isNotEmpty) ...[
        const SectionTitle('Details used in this check'),
        Details(title: 'Show the ${featureTable.length} model inputs', children: [
          TableView(rows: featureTable, columns: [
            const Col('input', 'Input'),
            Col('value', 'Value', render: (row) => Text(number(numOrNull(row['value']), digits: 3))),
          ]),
          if (run['training_rows'] != null)
            Muted(
              'Training set: ${count(intOr(run['training_rows']))} synthetic examples; holdout: ${count(intOr(run['test_rows']))}. '
              'No real purchase-outcome dataset is available.',
              small: true,
            ),
        ]),
      ],
    ]);
  }
}
