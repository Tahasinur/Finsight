// Clean My Data (frontend/src/pages/CleanMyData.tsx).

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../format.dart';
import '../widgets/ui.dart';

const _stages = ['Your transactions', 'Fill missing details', 'Label categories', 'Align number scales', 'Add monthly context', 'Ready to explore'];

class CleanMyDataPage extends StatelessWidget {
  const CleanMyDataPage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      loadingLabel: 'Preparing your data…',
      load: (api) => api.get('/data/cleaning'),
      builder: (context, data, reload) {
        const intro = PageIntro('Check missing values and see how your transactions become ready for analysis. Your saved ledger is never changed here.');
        if (data['ok'] != true) return [intro, Notice('Preprocessing could not continue: ${data['error']}', kind: NoticeKind.error)];
        final latest = asMap(data['latest']);
        final missing = intOr(data['missing_values']);
        return [
          intro,
          Wrap(spacing: 6, runSpacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
            for (var i = 0; i < _stages.length; i++) ...[
              if (i > 0) const Text('→'),
              Chip(label: Text(_stages[i], style: const TextStyle(fontSize: 12)), visualDensity: VisualDensity.compact),
            ],
          ]),
          const Gap(),
          MetricGrid(children: [
            Metric(label: 'Missing values detected', value: count(missing)),
            Metric(label: 'Category labels prepared', value: count(intOr(data['encoded_count']))),
            Metric(label: 'Number fields aligned', value: count(intOr(data['normalized_count']))),
            Metric(label: 'Details ready for analysis', value: count(intOr(data['feature_count']))),
          ]),
          const Gap(),
          if (intOr(data['ledger_rows']) == 0)
            const Notice('Add transactions to see them prepared for analysis.')
          else if (missing > 0)
            const Notice('Missing values are filled in for analysis only; your saved ledger is unchanged.', kind: NoticeKind.warning)
          else
            const Notice('No missing values were found in your ledger.', kind: NoticeKind.success),
          const SectionTitle('Before and after'),
          const Muted('Raw transactions', small: true),
          FrameTable(table: asMap(data['raw'])),
          const Gap(8),
          const Muted('After missing-value handling', small: true),
          FrameTable(table: asMap(data['cleaned'])),
          const SectionTitle('Monthly money snapshot'),
          if (latest.isEmpty)
            const Notice('Add transactions to calculate monthly metrics.')
          else ...[
            MetricGrid(children: [
              Metric(label: 'Share of income left over', value: percent(numOrNull(latest['savings_ratio'])), hint: 'Income less expenses, divided by income'),
              Metric(label: 'Recent monthly spending pace', value: money(numOrNull(latest['monthly_burn_rate'])), hint: 'Last 7 days of spending, scaled to 30 days'),
              Metric(label: 'Optional spending share', value: percent(numOrNull(latest['discretionary_ratio'])), hint: 'Optional expenses ÷ all expenses'),
            ]),
            const Gap(8),
            Muted('Latest transaction month: ${monthLabel(strOrNull(latest['month']))}', small: true),
            const Gap(8),
            FrameTable(table: asMap(data['monthly'])),
          ],
          const SectionTitle('Transaction and category labels'),
          FrameTable(table: asMap(data['encoded']), allDecimal: true),
          const SectionTitle('Numbers aligned to a common scale'),
          FrameTable(table: asMap(data['normalized']), allDecimal: true),
          const SectionTitle('Prepared analysis details'),
          Details(
            title: 'Show the ${intOr(data['feature_count'])} prepared columns',
            children: [FrameTable(table: asMap(data['model_features']), allDecimal: true)],
          ),
        ];
      },
    );
  }
}
