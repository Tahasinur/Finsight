// Settings (frontend/src/pages/Settings.tsx).

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../app_scope.dart';
import '../format.dart';
import '../theme.dart';
import '../widgets/ui.dart';

const _periods = ['This month', 'Last 30 days', 'Year to date'];
const _sliders = [
  ('savings_low', 'Minimum savings ratio alert', 1.0, 30.0, 'Alerts when monthly savings fall below this share of income.'),
  ('savings_healthy', 'Healthy savings ratio target', 10.0, 50.0, 'Positive note when savings reach this share.'),
  ('discretionary', 'Maximum optional-spending share', 5.0, 50.0, 'Alerts when optional spending passes this share of expenses.'),
  ('burn_rate_income', 'Maximum 30-day spending pace vs income', 40.0, 120.0, 'Alerts when estimated 30-day spending passes this share of income.'),
  ('debt_income', 'Maximum debt payments vs income', 5.0, 50.0, 'Alerts when debt payments pass this share of income.'),
];

class SettingsPage extends StatelessWidget {
  const SettingsPage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      load: (api) => api.get('/settings'),
      builder: (context, data, reload) => [
        const PageIntro('Personal preferences, custom categories, rule thresholds and data controls.'),
        _SettingsBody(data: data),
      ],
    );
  }
}

class _SettingsBody extends StatefulWidget {
  const _SettingsBody({required this.data});

  final Json data;

  @override
  State<_SettingsBody> createState() => _SettingsBodyState();
}

class _SettingsBodyState extends State<_SettingsBody> {
  late String _period;
  late Map<String, double> _thresholds;
  final _categoryName = TextEditingController();
  String _categoryType = 'expense';
  bool _replaceLedger = false;
  bool _confirmClear = false;
  String? _busy; // which action is running
  String? _message;
  String? _error;

  @override
  void initState() {
    super.initState();
    _syncFromData();
  }

  @override
  void didUpdateWidget(_SettingsBody oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!identical(oldWidget.data, widget.data)) _syncFromData();
  }

  void _syncFromData() {
    final saved = '${asMap(widget.data['preferences'])['dashboard_period']}';
    _period = _periods.contains(saved) ? saved : 'This month';
    _thresholds = {for (final e in asMap(widget.data['thresholds']).entries) e.key: numOr(e.value)};
  }

  @override
  void dispose() {
    _categoryName.dispose();
    super.dispose();
  }

  /// Runs one action; on success shows [done] and tells every page the data changed.
  Future<void> _run(String key, Future<Object?> Function() action, String Function(Object? result) done) async {
    setState(() {
      _busy = key;
      _error = null;
      _message = null;
    });
    try {
      final result = await action();
      if (!mounted) return;
      setState(() => _message = done(result));
      AppScope.of(context).dataChanged();
    } catch (error) {
      if (mounted) setState(() => _error = errorMessage(context, error));
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = AppScope.of(context).api;
    final data = widget.data;
    final ledgerRows = intOr(data['ledger_rows']);
    final customCategories = asMap(data['custom_categories']);
    final custom = [
      for (final name in asStrings(customCategories['income'])) {'name': name, 'type': 'Income'},
      for (final name in asStrings(customCategories['expense'])) {'name': name, 'type': 'Expense'},
    ];
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      if (_message != null) Notice(_message!, kind: NoticeKind.success),
      if (_error != null) Notice(_error!, kind: NoticeKind.error),

      const SectionTitle('Appearance'),
      InfoCard(
        title: 'Theme',
        subtitle: "System follows your phone's light or dark setting. The choice is saved on this device.",
        children: [
          ValueListenableBuilder<ThemeMode>(
            valueListenable: themeController,
            builder: (context, mode, _) => SegmentedButton<ThemeMode>(
              segments: [
                for (final entry in ThemeController.labels.entries) ButtonSegment(value: entry.key, label: Text(entry.value)),
              ],
              selected: {mode},
              showSelectedIcon: false,
              onSelectionChanged: (selection) => themeController.set(selection.first),
            ),
          ),
        ],
      ),

      const SectionTitle('Preferences'),
      InfoCard(children: [
        Dropdown<String>(label: 'Overview default period', value: _period, items: _periods, onChanged: (v) => setState(() => _period = v ?? _period)),
        const Muted('The period the Overview opens with. Currency is USD throughout.', small: true),
        const Gap(),
        BusyButton(
          label: 'Save preferences',
          busy: _busy == 'period',
          onPressed: () => _run('period', () => api.put('/settings/preferences', {'dashboard_period': _period}), (_) => 'Your Overview default period was saved.'),
        ),
      ]),

      const SectionTitle('Custom categories'),
      InfoCard(title: 'Add a category', children: [
        TextInput(controller: _categoryName, label: 'Category name', hint: 'e.g. Pet Care', maxLength: 50),
        Dropdown<String>(
          label: 'Type',
          value: _categoryType,
          items: const ['expense', 'income'],
          labelOf: titleCase,
          onChanged: (v) => setState(() => _categoryType = v ?? 'expense'),
        ),
        ListenableBuilder(
          listenable: _categoryName,
          builder: (context, _) => BusyButton(
            label: 'Add category',
            busy: _busy == 'category',
            onPressed: _categoryName.text.trim().isEmpty
                ? null
                : () {
                    final name = _categoryName.text.trim();
                    _run('category', () => api.post('/settings/categories', {'name': name, 'category_type': _categoryType}), (_) {
                      _categoryName.clear();
                      return 'Added the $_categoryType category "$name".';
                    });
                  },
          ),
        ),
      ]),
      InfoCard(title: 'Your custom categories', children: [
        TableView(
          rows: custom,
          empty: 'No custom categories yet. All default categories are active.',
          columns: [
            const Col('name', 'Name'),
            const Col('type', 'Type'),
            Col('delete', '', render: (row) => IconButton(
                  tooltip: 'Delete ${row['name']}',
                  icon: const Icon(Icons.delete_outline),
                  onPressed: () => _run('delete', () => api.delete('/settings/categories/${Uri.encodeComponent('${row['name']}')}'), (_) => 'Category deleted.'),
                )),
          ],
        ),
      ]),

      const SectionTitle('Money Rules thresholds'),
      InfoCard(children: [
        for (final (key, label, min, max, help) in _sliders)
          LabeledSlider(
            label: '$label: ${((_thresholds[key] ?? 0) * 100).round()}%',
            value: ((_thresholds[key] ?? 0) * 100).roundToDouble(),
            min: min,
            max: max,
            divisions: (max - min).round(),
            hint: help,
            onChanged: (v) => setState(() => _thresholds[key] = v.round() / 100),
          ),
        const Gap(),
        BusyButton(
          label: 'Save thresholds',
          busy: _busy == 'thresholds',
          onPressed: () => _run('thresholds', () => api.put('/settings/thresholds', _thresholds), (_) => 'Rule thresholds updated. Money Rules will use them on its next check.'),
        ),
      ]),

      const Gap(16),
      InfoCard(
        title: 'Example data',
        subtitle: 'The bundled sample is illustrative only and is copied into your private ledger only when you choose.',
        children: [
          if (ledgerRows > 0)
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              controlAffinity: ListTileControlAffinity.leading,
              value: _replaceLedger,
              onChanged: (v) => setState(() => _replaceLedger = v ?? false),
              title: Text('Replace my ${count(ledgerRows)} transactions with the example ledger'),
            ),
          BusyButton(
            label: 'Load example data',
            busy: _busy == 'demo',
            onPressed: ledgerRows > 0 && !_replaceLedger
                ? null
                : () => _run('demo', () => api.post('/settings/demo-data'), (result) {
                      _replaceLedger = false;
                      return 'Your ledger now holds the ${count(intOr(asMap(result)['ledger_rows']))} example transactions.';
                    }),
          ),
        ],
      ),
      InfoCard(
        title: 'Privacy',
        subtitle: 'FinSight stores your account, goals, preferences and transactions locally. It does not connect to banks or send transactions to a cloud service.',
        children: [
          OutlinedButton.icon(
            onPressed: () => downloadAndSave(context, path: '/settings/export', fileName: 'finsight_my_data.zip', mimeType: 'application/zip'),
            icon: const Icon(Icons.download),
            label: const Text('Export my data'),
          ),
        ],
      ),

      const SectionTitle('Module status'),
      TableView(rows: asMaps(data['module_status']), columns: const [Col('module', 'Module'), Col('status', 'Status'), Col('uses', 'Uses')]),

      const SectionTitle('Clear all my financial data'),
      InfoCard(children: [
        const Muted('This clears your transactions, goals, saved preferences and profile picture. It keeps your login.'),
        CheckboxListTile(
          contentPadding: EdgeInsets.zero,
          controlAffinity: ListTileControlAffinity.leading,
          value: _confirmClear,
          onChanged: (v) => setState(() => _confirmClear = v ?? false),
          title: const Text('I understand this cannot be undone'),
        ),
        BusyButton(
          label: 'Clear all my data',
          danger: true,
          busy: _busy == 'clear',
          onPressed: !_confirmClear
              ? null
              : () => _run('clear', () => api.delete('/settings/data'), (_) {
                    _confirmClear = false;
                    AppScope.of(context).userChanged();
                    return 'Your financial data was cleared. Your account is still active.';
                  }),
        ),
      ]),
    ]);
  }
}
