// Smart Categorization (frontend/src/pages/SmartCategorization.tsx).

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/ui.dart';

class SmartCategorizationPage extends StatelessWidget {
  const SmartCategorizationPage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      load: (api) => api.get('/insights/categorization'),
      builder: (context, data, reload) {
        final transactions = intOr(data['transactions']);
        final waiting = asMaps(data['waiting']);
        return [
          const PageIntro('Suggests a category for each transaction from its description, so imported bank files need less manual tidying.'),
          const ModelPlaceholder(
            title: 'Category suggestions are not connected yet',
            body: 'The description classifier is trained offline and checked against a real bank ledger it never saw. Once its saved model '
                'is wired in, each transaction below gets a suggested category with a confidence you can accept or ignore. Until then no '
                'suggestions are shown.',
          ),
          const _TryDescription(),
          if (transactions == 0)
            const Notice('Add or import transactions to see how your ledger is categorized.')
          else ...[
            const Gap(8),
            MetricGrid(children: [
              Metric(label: 'Transactions', value: count(transactions)),
              Metric(label: 'Distinct descriptions', value: count(intOr(data['distinct_descriptions']))),
              Metric(label: 'Categories in use', value: count(intOr(data['categories_in_use']))),
              Metric(label: 'Need a category', value: count(intOr(data['need_category']))),
            ]),
            const SectionTitle('How your ledger is categorized today'),
            TableView(rows: asMaps(data['by_category']), columns: const [
              Col('type', 'Type'),
              Col('category', 'Category'),
              Col('transactions', 'Transactions', format: CellFormat.number),
              Col('distinct_descriptions', 'Distinct descriptions', format: CellFormat.number),
            ]),
            const SectionTitle('Transactions waiting for a category'),
            if (waiting.isEmpty)
              const Notice('Every transaction already has a specific category.', kind: NoticeKind.success)
            else
              TableView(rows: waiting, columns: [
                const Col('date', 'Date', format: CellFormat.date),
                const Col('description', 'Description'),
                const Col('type', 'Type'),
                const Col('amount', 'Amount', format: CellFormat.money),
                const Col('category', 'Current category'),
                Col('suggested', 'Suggested category', render: (_) => const Muted('Model not connected', small: true)),
              ]),
          ],
        ];
      },
    );
  }
}

class _TryDescription extends StatefulWidget {
  const _TryDescription();

  @override
  State<_TryDescription> createState() => _TryDescriptionState();
}

class _TryDescriptionState extends State<_TryDescription> {
  final _description = TextEditingController();
  String? _message;
  bool _busy = false;

  @override
  void dispose() {
    _description.dispose();
    super.dispose();
  }

  Future<void> _suggest() async {
    if (_description.text.trim().isEmpty) return;
    setState(() => _busy = true);
    try {
      final result = await AppScope.of(context).api.post('/insights/categorization/suggest', {'description': _description.text.trim()});
      setState(() => _message = '${result['message']}');
    } catch (error) {
      if (mounted) showError(context, error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => InfoCard(title: 'Try a description', children: [
        TextField(
          controller: _description,
          maxLength: 200,
          decoration: const InputDecoration(
            labelText: 'Transaction description',
            hintText: 'e.g. TESCO STORES 3297 LONDON',
            helperText: 'You can type here now; suggestions start once the model is connected.',
            border: OutlineInputBorder(),
          ),
          onChanged: (_) => setState(() {}),
        ),
        const Gap(8),
        BusyButton(label: 'Suggest a category', busy: _busy, onPressed: _description.text.trim().isEmpty ? null : _suggest),
        if (_message != null) Notice(_message!),
      ]);
}
