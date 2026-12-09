// Risk Score (frontend/src/pages/RiskScore.tsx): collects six months of card
// history and shows the engineered model inputs. No score until the model is connected.

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/ui.dart';

const _percentFeatures = {'Latest utilisation', 'Average utilisation', 'Peak utilisation', 'Payment ratio', 'Bill trend (per month, share of limit)'};

class RiskScorePage extends StatelessWidget {
  const RiskScorePage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      load: (api) => api.get('/insights/risk'),
      builder: (context, data, reload) => [
        const PageIntro('How likely you are to fall behind on card repayments next month, from your last six months of card history.'),
        const ModelPlaceholder(
          title: 'The Risk Score model is not connected to the app yet',
          body: 'It is being trained offline on 30,000 real card holders (UCI Default of Credit Card Clients). Until the trained model is '
              'saved to artifacts/ and wired in, this page collects your inputs and shows the features the model will read, but no score '
              'is calculated. Sex and marital status are never used.',
        ),
        _RiskForm(statusOptions: asStrings(data['status_options']), history: asMaps(data['history'])),
      ],
    );
  }
}

class _RiskForm extends StatefulWidget {
  const _RiskForm({required this.statusOptions, required this.history});

  final List<String> statusOptions;
  final List<Json> history;

  @override
  State<_RiskForm> createState() => _RiskFormState();
}

class _RiskFormState extends State<_RiskForm> {
  double _limit = 5000;
  late final List<Json> _history = [for (final row in widget.history) {...row}];
  Json? _features;
  bool _busy = false;
  String? _error;

  Future<void> _submit() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await AppScope.of(context).api.post('/insights/risk/features', {'credit_limit': _limit, 'history': _history});
      setState(() => _features = asMap(result['features']));
    } catch (error) {
      if (mounted) setState(() => _error = errorMessage(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final features = _features;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      InfoCard(
        title: 'Your card history',
        subtitle: 'Prefilled from your monthly spending, assuming each bill was paid in full. Edit any value.',
        children: [
          NumberField(label: 'Card credit limit (USD)', value: _limit, onChanged: (v) => _limit = v),
          for (final row in _history)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('${row['month']}', style: const TextStyle(fontWeight: FontWeight.w700)),
                const Gap(6),
                Row(children: [
                  Expanded(child: NumberField(label: 'Bill amount', value: numOr(row['bill']), onChanged: (v) => row['bill'] = v)),
                  const SizedBox(width: 10),
                  Expanded(child: NumberField(label: 'Amount paid', value: numOr(row['paid']), onChanged: (v) => row['paid'] = v)),
                ]),
                Dropdown<String>(
                  label: 'Repayment status',
                  value: '${row['status']}',
                  items: widget.statusOptions,
                  onChanged: (value) => setState(() => row['status'] = value),
                ),
                const Divider(),
              ]),
            ),
          BusyButton(label: 'Build model inputs', busyLabel: 'Building…', busy: _busy, onPressed: _submit),
        ],
      ),
      if (_error != null) Notice(_error!, kind: NoticeKind.error),
      if (features != null) ...[
        const SectionTitle('What the model would read'),
        const Notice('No risk score yet: the model is not connected. These are the engineered inputs it will use.'),
        TableView(
          rows: [for (final entry in features.entries) {'name': entry.key, 'value': entry.value}],
          columns: [
            const Col('name', 'Input'),
            Col('value', 'Value', render: (row) {
              final value = numOrNull(row['value']);
              return Text(_percentFeatures.contains(row['name']) ? percent(value) : number(value));
            }),
          ],
        ),
      ],
    ]);
  }
}
