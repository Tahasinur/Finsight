// Admin Console (frontend/src/pages/AdminConsole.tsx). Admin only.

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/charts.dart';
import '../widgets/ui.dart';
import 'model_evaluation.dart' show ClassifierTable;

class AdminConsolePage extends StatelessWidget {
  const AdminConsolePage({super.key});

  Future<void> _copyExample(BuildContext context) async {
    final ok = await confirm(
      context,
      title: 'Copy example data?',
      body: 'Replace your own ledger with the example transactions?',
      action: 'Replace',
      danger: true,
    );
    if (!ok || !context.mounted) return;
    try {
      await AppScope.of(context).api.post('/admin/copy-example');
      if (!context.mounted) return;
      toast(context, 'The example transactions were copied into your own admin ledger.');
      AppScope.of(context).dataChanged();
    } catch (error) {
      if (context.mounted) showError(context, error);
    }
  }

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      loadingLabel: 'Loading system stats…',
      load: (api) => api.get('/admin/console'),
      builder: (context, data, reload) {
        final stats = asMap(data['stats']);
        final example = asMap(data['example_ledger']);
        final clustering = asMap(example['clustering']);
        final syntheticRows = data['synthetic_rows'];
        final months = <String, double>{};
        for (final row in asMaps(clustering['distribution'])) {
          final profile = '${row['profile']}';
          months[profile] = (months[profile] ?? 0) + numOr(row['months']);
        }
        return [
          const PageIntro("Local system health and aggregate account counts. Other users' transaction details are never shown here."),
          MetricGrid(children: [
            Metric(label: 'Accounts', value: count(intOr(stats['user_count']))),
            Metric(label: 'Admin accounts', value: count(intOr(stats['admin_count']))),
            Metric(label: 'Private ledgers', value: count(intOr(stats['private_ledger_count']))),
            Metric(label: 'Transaction rows', value: count(intOr(stats['transaction_row_count']))),
          ]),
          const SectionTitle('Accounts'),
          TableView(rows: asMaps(data['users']), columns: const [
            Col('display_name', 'Name'),
            Col('email', 'Email'),
            Col('role', 'Role'),
            Col('created_at', 'Joined', format: CellFormat.date),
            Col('transaction_count', 'Transactions', format: CellFormat.number),
            Col('latest_activity', 'Last active', format: CellFormat.date),
            Col('total_volume', 'Total volume', format: CellFormat.money),
          ]),
          const SectionTitle('Demo model evaluation'),
          const Muted("Purchase metrics use synthetic labels. The clustering view uses only the bundled example ledger, never other users' data."),
          const Gap(),
          InfoCard(title: 'Purchase classifiers', children: [ClassifierTable(classifiers: asMap(data['classifiers']))]),
          InfoCard(title: 'Example ledger · months per pattern', children: [
            if (clustering['available'] != true)
              Notice('${clustering['message'] ?? 'Clustering is not available.'}')
            else ...[
              BarChartView(
                height: 200,
                labels: [for (final p in months.keys) p.replaceAll(' Consumer', '')],
                series: [Series('Months', months.values.toList(), const Color(0xFF10B981))],
                valueFormat: (v) => v.round().toString(),
              ),
              const Gap(6),
              Muted(
                'K-Means inertia ${numOrNull(clustering['inertia'])?.toStringAsFixed(3) ?? '—'} · '
                'silhouette ${numOrNull(clustering['silhouette'])?.toStringAsFixed(3) ?? 'N/A'}',
                small: true,
              ),
            ],
          ]),
          const SectionTitle('Sample data'),
          InfoCard(
            title: 'Example transactions',
            subtitle: 'Bundled illustrative ledger: ${count(intOr(example['rows']))} rows.',
            children: [
              FilledButton(onPressed: () => _copyExample(context), child: const Text('Copy to my ledger')),
              const Gap(8),
              OutlinedButton.icon(
                onPressed: () => downloadAndSave(context, path: '/admin/example.csv', fileName: 'finsight_example_transactions.csv', mimeType: 'text/csv'),
                icon: const Icon(Icons.download),
                label: const Text('Download'),
              ),
            ],
          ),
          InfoCard(
            title: 'Purchase training set',
            subtitle: syntheticRows == null
                ? 'Generated the first time the purchase models load.'
                : 'Synthetic labelled rows: ${count(intOr(syntheticRows))}',
            children: [
              if (syntheticRows != null)
                OutlinedButton.icon(
                  onPressed: () => downloadAndSave(context, path: '/admin/synthetic.csv', fileName: 'finsight_synthetic_purchases.csv', mimeType: 'text/csv'),
                  icon: const Icon(Icons.download),
                  label: const Text('Download synthetic training data'),
                ),
            ],
          ),
          const SectionTitle('Admin role setup'),
          const Details(title: 'How to make an account an administrator', children: [
            Muted(
              'Set FINSIGHT_ADMIN_EMAIL before registering the first administrator, or set it and sign in with that email. '
              'Never expose admin creation in public sign-up.',
            ),
            Gap(8),
            SelectableText(r"$env:FINSIGHT_ADMIN_EMAIL = 'admin@example.com'", style: TextStyle(fontFamily: 'monospace')),
          ]),
        ];
      },
    );
  }
}
