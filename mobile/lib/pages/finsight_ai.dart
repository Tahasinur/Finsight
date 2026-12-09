// FinSight AI brief (frontend/src/pages/FinSightAI.tsx).

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/ui.dart';

class FinSightAiPage extends StatelessWidget {
  const FinSightAiPage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      loadingLabel: 'Putting your brief together…',
      load: (api) => api.get('/ai/brief'),
      builder: (context, brief, reload) {
        final open = AppScope.of(context).open;
        final stale = asStrings(brief['stale']);
        final actions = asMaps(brief['actions']);
        final summary = asMap(brief['summary']);
        final pattern = asMap(brief['spending_pattern']);
        final runs = asMap(brief['runs']);
        final budget = asMap(runs['budget']);
        final purchase = asMap(runs['purchase']);
        final rules = asMap(runs['rules']);
        final goals = asMap(runs['goals']);
        final triggered = asMaps(brief['triggered_rules']);
        Widget link(String label, String slug) => TextButton(onPressed: () => open(slug), child: Text(label));

        return [
          const PageIntro('Your financial brief: a plain-language summary of your money and the planning tools you have run.'),
          if (stale.isNotEmpty)
            Notice('Your transactions changed since you last ran ${stale.join(', ')}. Run them again to include their results here.', kind: NoticeKind.warning),
          const SectionTitle('Top actions'),
          if (actions.isEmpty)
            const Notice('No evidence-backed actions yet. Run Money Rules, Budget Helper, Goals or a purchase check to build this list.')
          else
            for (var i = 0; i < actions.length; i++)
              InfoCard(
                title: '${i + 1}. ${actions[i]['source']}',
                subtitle: '${actions[i]['priority']} priority',
                children: [Text('${actions[i]['text']}')],
              ),
          const SectionTitle('Financial summary'),
          if (summary.isEmpty)
            const Notice('No dated transactions yet. Add some on the Transactions page.')
          else ...[
            MetricGrid(children: [
              Metric(label: 'Monthly income', value: money(numOrNull(summary['income']))),
              Metric(label: 'Monthly expenses', value: money(numOrNull(summary['expenses']))),
              Metric(label: 'Left over', value: money(numOrNull(summary['remaining_balance']))),
              Metric(label: 'Savings ratio', value: percent(numOrNull(summary['savings_ratio']))),
            ]),
            const Gap(8),
            Muted(
              'Latest month: ${monthLabel(strOrNull(summary['month']))} · ${count(intOr(summary['ledger_rows']))} ledger rows · '
              'spending pace ${money(numOrNull(summary['monthly_burn_rate']))} · optional share ${percent(numOrNull(summary['discretionary_ratio']))}',
              small: true,
            ),
          ],
          const SectionTitle('Spending pattern'),
          InfoCard(children: [
            Text.rich(TextSpan(children: [
              const TextSpan(text: 'Latest-month pattern: ', style: TextStyle(fontWeight: FontWeight.w700)),
              TextSpan(text: '${pattern['profile'] ?? '—'}'),
            ])),
            if (pattern['note'] != null) ...[const Gap(6), Muted('${pattern['note']}', small: true)],
            const Gap(6),
            const Muted('This compares your own months with each other. It is not a diagnosis or a risk rating.', small: true),
          ]),
          const Gap(),
          InfoCard(title: 'Budget suggestions', action: link('Budget Helper', 'budget'), children: [
            if (budget.isEmpty)
              const Muted('Run Budget Helper to add an allocation here.')
            else if (asMap(budget['result'])['feasible'] == true)
              TableView(
                rows: [for (final e in asMap(asMap(budget['result'])['allocations']).entries) {'k': titleCase(e.key), 'v': e.value}],
                columns: const [Col('k', 'Allocation'), Col('v', 'Amount', format: CellFormat.money)],
              )
            else
              Notice('${asMap(budget['result'])['explanation']}', kind: NoticeKind.warning),
          ]),
          InfoCard(title: 'Should I buy this?', action: link('Check a purchase', 'buy'), children: [
            if (purchase.isEmpty)
              const Muted('Check a purchase to include its estimate and goal impact.')
            else ...[
              Text('${purchase['item_name']} · ${money(numOrNull(purchase['price']))}', style: const TextStyle(fontWeight: FontWeight.w700)),
              const Gap(4),
              Text(
                'Main estimate ${asMap(asMap(purchase['prediction'])['logistic_regression'])['predicted_class']} · '
                'second opinion ${asMap(asMap(purchase['prediction'])['knn'])['predicted_class']}',
              ),
              const Gap(4),
              const Muted('Estimates use synthetic examples, not observed purchases.', small: true),
            ],
          ]),
          InfoCard(title: 'Saving recommendations', action: link('Money Rules', 'rules'), children: [
            if (rules.isEmpty)
              const Muted('Run Money Rules to include your reserve and debt checks.')
            else if (triggered.isEmpty)
              const Notice('No rules were triggered in your latest check.', kind: NoticeKind.success)
            else
              for (final rule in triggered)
                Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Text.rich(TextSpan(children: [
                    TextSpan(text: '${rule['rule_id']} · ${rule['priority']}: ', style: const TextStyle(fontWeight: FontWeight.w700)),
                    TextSpan(text: '${rule['recommendation']}'),
                  ])),
                ),
          ]),
          InfoCard(title: 'Goal roadmap', action: link('Goals', 'goals'), children: [
            if (goals.isEmpty)
              const Muted('Plan a goal to include its monthly route.')
            else if (asMap(goals['result'])['feasible'] == true)
              Text(
                '${asMap(goals['result'])['goal_name']}: ${money(numOrNull(asMap(goals['result'])['target_amount']))} in '
                '${asMap(goals['result'])['path_length']} months, around ${monthLabel(strOrNull(asMap(goals['result'])['goal_month']))}.',
              )
            else
              Notice('${asMap(goals['result'])['explanation']}', kind: NoticeKind.warning),
          ]),
        ];
      },
    );
  }
}
