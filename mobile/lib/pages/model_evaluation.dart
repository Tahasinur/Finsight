// Model Evaluation (frontend/src/pages/ModelEvaluation.tsx). Admin only.

import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../format.dart';
import '../widgets/charts.dart';
import '../widgets/ui.dart';

/// Accuracy / precision / recall / F1 per model; shared with the Admin Console.
class ClassifierTable extends StatelessWidget {
  const ClassifierTable({super.key, required this.classifiers});

  final Json classifiers;

  @override
  Widget build(BuildContext context) => TableView(rows: asMaps(classifiers['models']), columns: const [
        Col('model', 'Model'),
        Col('accuracy', 'Accuracy', format: CellFormat.percent),
        Col('precision', 'Precision (macro)', format: CellFormat.percent),
        Col('recall', 'Recall (macro)', format: CellFormat.percent),
        Col('f1', 'F1 (macro)', format: CellFormat.percent),
      ]);
}

/// Rows are actual classes, columns are predicted classes.
class ConfusionMatrix extends StatelessWidget {
  const ConfusionMatrix({super.key, required this.names, required this.matrix});

  final List<String> names;
  final List<List<double>> matrix;

  @override
  Widget build(BuildContext context) {
    final peak = math.max(1.0, matrix.expand((row) => row).fold<double>(0, math.max));
    const brand = Color(0xFF0D5C4E);
    Widget cell(Widget child, {Color? color}) => Container(
          color: color,
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
          alignment: Alignment.centerRight,
          child: child,
        );
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Table(
        defaultColumnWidth: const IntrinsicColumnWidth(),
        border: TableBorder.all(color: Theme.of(context).colorScheme.outlineVariant),
        children: [
          TableRow(children: [
            cell(const Text('Actual ↓ / Predicted →', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700))),
            for (final n in names) cell(Text(n, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700))),
          ]),
          for (var i = 0; i < matrix.length; i++)
            TableRow(children: [
              cell(Text(i < names.length ? names[i] : '', style: const TextStyle(fontWeight: FontWeight.w600))),
              for (var j = 0; j < matrix[i].length; j++)
                cell(
                  Text(
                    count(matrix[i][j].round()),
                    style: TextStyle(
                      fontWeight: i == j ? FontWeight.w700 : FontWeight.w400,
                      color: matrix[i][j] / peak > 0.55 ? Colors.white : null,
                    ),
                  ),
                  color: brand.withValues(alpha: (matrix[i][j] / peak) * 0.55),
                ),
            ]),
        ],
      ),
    );
  }

  static List<List<double>> parse(Object? value) => [
        for (final row in (value is List ? value : const [])) [for (final v in (row is List ? row : const [])) numOr(v)],
      ];
}

class ModelEvaluationPage extends StatelessWidget {
  const ModelEvaluationPage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      loadingLabel: 'Evaluating models…',
      load: (api) => api.get('/admin/model-evaluation'),
      builder: (context, data, reload) {
        final classifiers = asMap(data['classifiers']);
        final c = asMap(data['clustering']);
        final budget = data['budget'] == null ? null : asMap(data['budget']);
        final goal = data['goal'] == null ? null : asMap(data['goal']);
        final rules = data['rules'] == null ? null : asMap(data['rules']);
        final names = asStrings(classifiers['class_names']);
        final silhouette = numOrNull(c['silhouette']);
        return [
          const PageIntro('The methods, test results and limits behind the analysis tools.'),
          const SectionTitle('Purchase classifiers (Logistic Regression and KNN)'),
          const Notice('These metrics use synthetic labels and do not measure real-world accuracy.', kind: NoticeKind.warning),
          Muted(
            'Holdout: ${count(intOr(classifiers['test_rows']))} rows from the deterministic synthetic dataset; precision, recall and F1 are macro-averaged.',
            small: true,
          ),
          const Gap(8),
          ClassifierTable(classifiers: classifiers),
          for (final m in asMaps(classifiers['models']))
            InfoCard(title: '${m['model']} · confusion matrix', children: [
              ConfusionMatrix(names: names, matrix: ConfusionMatrix.parse(m['confusion_matrix'])),
            ]),

          const SectionTitle('K-Means spending patterns (your ledger)'),
          if (c['available'] != true)
            Notice('${c['message'] ?? 'Not enough data for clustering yet.'}')
          else ...[
            MetricGrid(children: [
              Metric(label: 'Inertia', value: numOrNull(c['inertia'])?.toStringAsFixed(3) ?? '—'),
              Metric(label: 'Silhouette score', value: silhouette?.toStringAsFixed(3) ?? 'N/A', hint: strOrNull(c['note'])),
              Metric(label: 'Monthly observations', value: count(intOr(c['observations']))),
            ]),
            const Gap(),
            InfoCard(children: [
              ScatterChartView(
                xLabel: 'Savings ratio',
                yLabel: 'Optional share',
                points: [
                  for (final p in asMaps(c['points']))
                    ScatterPoint(numOr(p['savings_ratio']), numOr(p['discretionary_ratio']), profileColors['${p['profile']}'] ?? Colors.grey),
                ],
                legend: profileColors,
              ),
            ]),
          ],

          const SectionTitle('Budget search (constraint satisfaction)'),
          if (budget == null)
            const Muted('Run Budget Helper with your current ledger to evaluate it here.')
          else ...[
            MetricGrid(children: [
              Metric(label: 'Hard constraints', value: '${budget['constraints']}'),
              Metric(label: 'Solution found', value: budget['feasible'] == true ? 'Yes' : 'No'),
              Metric(label: 'Search nodes', value: count(intOr(asMap(budget['statistics'])['nodes_explored']))),
              Metric(label: 'Feasible solutions', value: count(intOr(asMap(budget['statistics'])['feasible_solutions']))),
            ]),
            const Gap(6),
            Muted(
              '${budget['status']} · forward-check prunes ${count(intOr(asMap(budget['statistics'])['forward_check_prunes']))} · '
              'backtracks ${count(intOr(asMap(budget['statistics'])['backtracks']))}',
              small: true,
            ),
          ],

          const SectionTitle('Goal route search (A*)'),
          if (goal == null)
            const Muted('Plan a goal with your current ledger to evaluate it here.')
          else ...[
            MetricGrid(children: [
              Metric(label: 'States explored', value: count(intOr(goal['nodes_explored']))),
              Metric(label: 'Path length', value: '${goal['path_length']}'),
              Metric(label: 'Final cost', value: numOrNull(goal['final_cost'])?.toStringAsFixed(2) ?? 'N/A'),
              Metric(label: 'Solution found', value: goal['feasible'] == true ? 'Yes' : 'No'),
            ]),
            const Gap(),
            if (asMaps(goal['path']).isNotEmpty)
              TableView(rows: asMaps(goal['path']), columns: const [
                Col('month', 'Month', format: CellFormat.month),
                Col('g', 'g(n)', format: CellFormat.decimal),
                Col('h', 'h(n)', format: CellFormat.decimal),
                Col('f', 'f(n)', format: CellFormat.decimal),
              ]),
          ],

          const SectionTitle('Rule engine'),
          if (rules == null)
            const Muted('Run Money Rules with your current ledger to evaluate it here.')
          else ...[
            MetricGrid(children: [
              Metric(label: 'Rules evaluated', value: '${rules['evaluated']}'),
              Metric(label: 'Rules triggered', value: '${rules['triggered']}'),
            ]),
            const Gap(),
            TableView(rows: asMaps(rules['rows']), columns: const [
              Col('rule_id', 'Rule'),
              Col('condition', 'Condition'),
              Col('result', 'Result'),
              Col('priority', 'Priority'),
            ]),
          ],
        ];
      },
    );
  }
}
