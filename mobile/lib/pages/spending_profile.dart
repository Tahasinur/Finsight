// Spending Profile (frontend/src/pages/SpendingProfile.tsx).

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../format.dart';
import '../widgets/charts.dart';
import '../widgets/ui.dart';

const _patternColumns = [
  Col('transaction_frequency', 'Transactions per month', format: CellFormat.decimal),
  Col('average_transaction_amount', 'Typical purchase', format: CellFormat.money),
  Col('savings_ratio', 'Income left over', format: CellFormat.percent),
  Col('discretionary_ratio', 'Optional spending share', format: CellFormat.percent),
  Col('spending_variance', 'Day-to-day variation', format: CellFormat.number),
  Col('monthly_burn_rate', 'Monthly spending pace', format: CellFormat.money),
];

class SpendingProfilePage extends StatelessWidget {
  const SpendingProfilePage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      loadingLabel: 'Comparing your months…',
      load: (api) => api.get('/insights/spending'),
      builder: (context, data, reload) => [
        const PageIntro('Which kind of spender your account looks like, and how your months compare with each other.'),
        const ModelPlaceholder(
          title: 'Spending Profile segments are not connected yet',
          body: 'Segments are learned offline from thousands of real bank accounts and saved as a segment model. Once it is wired in, '
              'your account is assigned to one named segment here. Until then no segment is shown. The month-by-month pattern below '
              'compares your own months with each other only.',
        ),
        ..._body(context, data),
      ],
    );
  }

  List<Widget> _body(BuildContext context, Json data) {
    final status = data['status'];
    if (status == 'empty') return const [Notice('Add transactions across at least three months to see your month-by-month pattern.')];
    if (status == 'insufficient') {
      final monthly = asMaps(data['monthly']);
      return [
        const Notice('There is not enough varied monthly activity to compare spending patterns yet.'),
        if (monthly.isNotEmpty) ...[
          const SectionTitle('Available monthly features'),
          FrameTable(table: {'columns': monthly.first.keys.toList(), 'rows': monthly, 'total': monthly.length}),
        ],
      ];
    }
    final months = asMaps(data['months']);
    final observations = intOr(data['observations']);
    final shift = numOrNull(data['pattern_shift']);
    return [
      Text('Your month-by-month pattern', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
      const Gap(8),
      MetricGrid(children: [
        Metric(
          label: 'Latest month looks like',
          value: '${data['latest_profile'] ?? '—'}',
          hint: '${monthLabel(strOrNull(data['latest_month']))} · pattern ${intOr(data['latest_cluster']) + 1} of 3',
        ),
        Metric(label: 'Monthly observations', value: count(observations)),
        Metric(
          label: 'Pattern shift',
          value: shift == null ? '—' : '${shift >= 0 ? '+' : ''}${shift.toStringAsFixed(2)}',
          hint: 'Positive means recent months look closer to the heavier-spending pattern. It is not a diagnosis.',
        ),
      ]),
      if (observations < 6) const Notice('This is exploratory: fewer than six months of history are available.', kind: NoticeKind.warning),
      const SectionTitle('Savings vs optional spending, by month'),
      InfoCard(children: [
        ScatterChartView(
          xLabel: 'Income left over',
          yLabel: 'Optional spending share',
          points: [
            for (var i = 0; i < months.length; i++)
              ScatterPoint(
                numOr(months[i]['savings_ratio']),
                numOr(months[i]['discretionary_ratio']),
                profileColors['${months[i]['profile']}'] ?? Theme.of(context).colorScheme.primary,
                highlight: i == months.length - 1,
              ),
          ],
          legend: {...profileColors, 'Latest month (ringed)': Theme.of(context).colorScheme.onSurface},
        ),
      ]),
      const SectionTitle('What each pattern looks like'),
      TableView(
        rows: asMaps(data['patterns']),
        columns: [
          Col('cluster', 'Pattern', render: (row) => Text('${intOr(row['cluster']) + 1}')),
          const Col('profile', 'Consumer type'),
          ..._patternColumns,
        ],
      ),
      const SectionTitle('Month-by-month details'),
      TableView(rows: months, columns: const [Col('month', 'Month', format: CellFormat.month), Col('profile', 'Consumer type'), ..._patternColumns]),
      const SectionTitle('How to read this'),
      const Details(title: 'About these labels', children: [
        Muted(
          'The label compares your monthly transaction count, usual purchase size, amount saved, optional spending, changes in daily '
          'costs and recent spending pace. Heavy, Balanced and Light describe this account\'s own history relative to itself. They are '
          'not personal judgments or a financial-risk rating.',
        ),
      ]),
    ];
  }
}
