// Unusual Transactions (frontend/src/pages/UnusualTransactions.tsx): the
// transparent rule check while the anomaly model is not connected.

import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../format.dart';
import '../widgets/ui.dart';

class UnusualTransactionsPage extends StatefulWidget {
  const UnusualTransactionsPage({super.key});

  @override
  State<UnusualTransactionsPage> createState() => _UnusualTransactionsPageState();
}

class _UnusualTransactionsPageState extends State<UnusualTransactionsPage> {
  double _multiplier = 1.5;
  double _applied = 1.5;
  Timer? _debounce;

  @override
  void dispose() {
    _debounce?.cancel();
    super.dispose();
  }

  void _slide(double value) {
    setState(() => _multiplier = double.parse(value.toStringAsFixed(1)));
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 350), () => setState(() => _applied = _multiplier));
  }

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      Padding(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const PageIntro('Flags payments that look out of character for your account, such as a bill that suddenly costs far more.'),
          LabeledSlider(
            label: 'Flag a payment when it is at least ${_multiplier.toStringAsFixed(1)}× its usual amount',
            value: _multiplier,
            min: 1.2,
            max: 3,
            divisions: 18,
            onChanged: _slide,
            hint: 'Usual amount = the median of earlier payments with the same description. Needs at least 3 earlier payments.',
          ),
        ]),
      ),
      Expanded(
        child: LoadedPage(
          key: ValueKey(_applied),
          load: (api) => api.get('/insights/unusual?multiplier=$_applied'),
          builder: (context, data, reload) {
            final flagged = asMaps(data['flagged']);
            final expenses = intOr(data['expense_count']);
            return [
              const ModelPlaceholder(
                title: 'The Unusual Transaction Flag model is not connected yet',
                body: 'An Isolation Forest compares each payment with your own history (amount, timing, merchant and category). It is scored '
                    'offline against labelled identity-theft data. Once its saved model is wired in, flags from it will appear here. Until '
                    'then no model flags are shown; the rule check below is a simple, transparent stand-in, not the model.',
              ),
              const SectionTitle('Rule check: repeat payments that suddenly cost more'),
              MetricGrid(children: [
                Metric(label: 'Expenses checked', value: count(expenses)),
                Metric(label: 'Descriptions with enough history', value: count(intOr(data['repeat_descriptions']))),
                Metric(label: 'Flagged by the rule', value: count(flagged.length)),
              ]),
              const Gap(),
              if (expenses == 0)
                const Notice('Add expenses to run the rule check.')
              else if (flagged.isEmpty)
                Notice('No repeat payment jumped to ${_applied.toStringAsFixed(1)}× its usual amount.', kind: NoticeKind.success)
              else
                TableView(rows: flagged, columns: [
                  const Col('date', 'Date', format: CellFormat.date),
                  const Col('description', 'Description'),
                  const Col('category', 'Category'),
                  const Col('amount', 'Amount', format: CellFormat.money),
                  const Col('usual_amount', 'Usual amount', format: CellFormat.money),
                  Col('times_usual', 'Times usual', render: (row) => Text('${numOr(row['times_usual']).toStringAsFixed(1)}×')),
                ]),
            ];
          },
        ),
      ),
    ]);
  }
}
