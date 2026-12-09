// Transactions (frontend/src/pages/Transactions.tsx): search and filter the
// ledger, add, edit and delete rows, import a CSV (with column mapping for bank
// exports) and export the ledger as CSV.

import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../api/client.dart';
import '../api/json.dart';
import '../api/models.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/transaction_tile.dart';
import '../widgets/ui.dart';

class TransactionsPage extends StatefulWidget {
  const TransactionsPage({super.key});

  @override
  State<TransactionsPage> createState() => _TransactionsPageState();
}

class _TransactionsPageState extends State<TransactionsPage> {
  Future<Ledger>? _future;
  Ledger? _ledger;
  String _search = '';
  String _type = 'all';

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _future ??= AppScope.of(context).api.transactions();
  }

  void _reload() => setState(() => _future = AppScope.of(context).api.transactions());

  /// Ledger changed: reload here and tell the other pages.
  void _changed(String message) {
    toast(context, message);
    AppScope.of(context).dataChanged();
  }

  Future<void> _edit([Transaction? existing]) async {
    final ledger = _ledger;
    if (ledger == null) return;
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => AppScope.carry(context, _TransactionSheet(ledger: ledger, existing: existing)),
    );
    if (saved == true && mounted) _changed(existing == null ? 'Transaction added.' : 'Transaction updated.');
  }

  Future<bool> _delete(Transaction transaction) async {
    final ok = await confirm(
      context,
      title: 'Delete transaction?',
      body: 'Delete "${transaction.description ?? 'this transaction'}" (${money(transaction.amount)})? This cannot be undone.',
      action: 'Delete',
      danger: true,
    );
    if (!ok || !mounted) return false;
    try {
      await AppScope.of(context).api.delete('/transactions/${Uri.encodeComponent(transaction.id)}');
      if (mounted) _changed('Transaction deleted.');
      return true;
    } catch (error) {
      if (mounted) showError(context, error);
      return false;
    }
  }

  Future<void> _import() async {
    final imported = await Navigator.of(context).push<int>(MaterialPageRoute(
      fullscreenDialog: true,
      builder: (_) => _ImportScreen(api: AppScope.of(context).api, onError: AppScope.of(context).onError),
    ));
    if (imported != null && mounted) _changed('Imported ${count(imported)} transactions.');
  }

  List<Transaction> _filtered(Ledger ledger) {
    final needle = _search.trim().toLowerCase();
    return ledger.transactions
        .where((tx) =>
            (_type == 'all' || tx.type == _type) &&
            (needle.isEmpty || '${tx.description ?? ''} ${tx.category ?? ''}'.toLowerCase().contains(needle)))
        .toList();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      floatingActionButton: FloatingActionButton.extended(onPressed: () => _edit(), icon: const Icon(Icons.add), label: const Text('Add')),
      body: FutureBuilder<Ledger>(
        future: _future,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) return const LoadingView();
          if (snapshot.hasError) return ErrorView(error: snapshot.error!, onRetry: _reload);
          final ledger = _ledger = snapshot.data!;
          final rows = _filtered(ledger);
          final income = rows.where((t) => t.isIncome).fold<double>(0, (sum, t) => sum + (t.amount ?? 0));
          final spend = rows.where((t) => t.type == 'expense').fold<double>(0, (sum, t) => sum + (t.amount ?? 0));
          return RefreshIndicator(
            onRefresh: () async {
              _reload();
              await _future?.catchError((_) => ledger);
            },
            child: CustomScrollView(
              physics: const AlwaysScrollableScrollPhysics(),
              slivers: [
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
                  sliver: SliverList.list(children: [
                    const PageIntro('Your private ledger. Add, edit, import or export transactions.'),
                    Row(children: [
                      Expanded(child: OutlinedButton.icon(onPressed: _import, icon: const Icon(Icons.upload_file), label: const Text('Import CSV'))),
                      const SizedBox(width: 10),
                      Expanded(
                        child: OutlinedButton.icon(
                          onPressed: () => downloadAndSave(context, path: '/transactions/export', fileName: 'finsight_transactions.csv', mimeType: 'text/csv'),
                          icon: const Icon(Icons.download),
                          label: const Text('Export CSV'),
                        ),
                      ),
                    ]),
                    const Gap(),
                    TextField(
                      decoration: const InputDecoration(
                        prefixIcon: Icon(Icons.search),
                        hintText: 'Search description or category',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                      onChanged: (value) => setState(() => _search = value),
                    ),
                    const Gap(8),
                    SegmentedButton<String>(
                      segments: const [
                        ButtonSegment(value: 'all', label: Text('All')),
                        ButtonSegment(value: 'income', label: Text('Income')),
                        ButtonSegment(value: 'expense', label: Text('Expenses')),
                      ],
                      selected: {_type},
                      showSelectedIcon: false,
                      onSelectionChanged: (selection) => setState(() => _type = selection.first),
                    ),
                    const Gap(8),
                    Muted(
                      'Ledger · ${count(ledger.transactions.length)} rows · showing ${count(rows.length)} · '
                      'income ${moneyWhole(income)} · spending ${moneyWhole(spend)}',
                      small: true,
                    ),
                    const Gap(4),
                    if (rows.isEmpty)
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 24),
                        child: Muted(ledger.transactions.isEmpty
                            ? 'No transactions yet. Add one, import a CSV, or load the example data in Settings.'
                            : 'No transactions match these filters.'),
                      ),
                  ]),
                ),
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(16, 0, 16, 96),
                  sliver: SliverList.builder(
                    itemCount: rows.length,
                    itemBuilder: (context, index) {
                      final tx = rows[index];
                      return Dismissible(
                        key: ValueKey(tx.id),
                        direction: DismissDirection.endToStart,
                        confirmDismiss: (_) => _delete(tx),
                        background: Container(
                          alignment: Alignment.centerRight,
                          padding: const EdgeInsets.only(right: 20),
                          color: Theme.of(context).colorScheme.errorContainer,
                          child: Icon(Icons.delete_outline, color: Theme.of(context).colorScheme.onErrorContainer),
                        ),
                        child: TransactionTile(
                          transaction: tx,
                          onTap: () => _edit(tx),
                          trailingAction: PopupMenuButton<String>(
                            tooltip: 'More',
                            onSelected: (choice) => choice == 'edit' ? _edit(tx) : _delete(tx),
                            itemBuilder: (_) => const [
                              PopupMenuItem(value: 'edit', child: Text('Edit')),
                              PopupMenuItem(value: 'delete', child: Text('Delete')),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}

// ---------------------------------------------------------------- add / edit

class _TransactionSheet extends StatefulWidget {
  const _TransactionSheet({required this.ledger, this.existing});

  final Ledger ledger;
  final Transaction? existing;

  @override
  State<_TransactionSheet> createState() => _TransactionSheetState();
}

class _TransactionSheetState extends State<_TransactionSheet> {
  final _form = GlobalKey<FormState>();
  late final _amount = TextEditingController(text: widget.existing?.amount?.toStringAsFixed(2) ?? '');
  late final _description = TextEditingController(text: widget.existing?.description ?? '');
  late String _type = widget.existing?.type ?? 'expense';
  late String? _category = widget.existing?.category;
  late DateTime _date = widget.existing?.date ?? DateTime.now();
  bool _busy = false;
  String? _error;

  List<String> get _categories {
    final base = _type == 'income' ? widget.ledger.incomeCategories : widget.ledger.expenseCategories;
    // Keep an existing row's category selectable even if it is no longer in the list.
    return [...base, if (_category != null && !base.contains(_category)) _category!];
  }

  @override
  void dispose() {
    _amount.dispose();
    _description.dispose();
    super.dispose();
  }

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime(1990),
      lastDate: DateTime.now().add(const Duration(days: 3650)),
    );
    if (picked != null) setState(() => _date = picked);
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    final body = NewTransaction(
      date: _date,
      type: _type,
      category: _category!,
      amount: double.parse(_amount.text.trim()),
      description: _description.text.trim(),
    ).toJson();
    final api = AppScope.of(context).api;
    try {
      if (widget.existing == null) {
        await api.post('/transactions', body);
      } else {
        await api.put('/transactions/${Uri.encodeComponent(widget.existing!.id)}', body);
      }
      if (mounted) Navigator.pop(context, true);
    } catch (error) {
      if (!mounted) return;
      final message = errorMessage(context, error);
      if (message == null) {
        Navigator.pop(context, false);
      } else {
        setState(() => _error = message);
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.viewInsetsOf(context).bottom + 20),
      child: Form(
        key: _form,
        child: SingleChildScrollView(
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(widget.existing == null ? 'Add a transaction' : 'Edit transaction', style: Theme.of(context).textTheme.titleLarge),
            const Gap(16),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'expense', label: Text('Expense'), icon: Icon(Icons.north_east)),
                ButtonSegment(value: 'income', label: Text('Income'), icon: Icon(Icons.south_west)),
              ],
              selected: {_type},
              onSelectionChanged: (selection) => setState(() {
                _type = selection.first;
                _category = null;
              }),
            ),
            const Gap(16),
            TextFormField(
              controller: _amount,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: const InputDecoration(labelText: 'Amount (USD)', prefixText: r'$ ', border: OutlineInputBorder()),
              validator: (value) {
                final amount = double.tryParse((value ?? '').trim());
                return (amount == null || amount <= 0) ? 'Enter an amount above zero.' : null;
              },
            ),
            const Gap(16),
            DropdownButtonFormField<String>(
              key: ValueKey(_type),
              initialValue: _category,
              isExpanded: true,
              decoration: const InputDecoration(labelText: 'Category', border: OutlineInputBorder()),
              items: _categories.map((name) => DropdownMenuItem(value: name, child: Text(name))).toList(),
              onChanged: (value) => setState(() => _category = value),
              validator: (value) => value == null ? 'Pick a category.' : null,
            ),
            const Gap(16),
            TextFormField(
              controller: _description,
              maxLength: 200,
              decoration: const InputDecoration(labelText: 'Description', border: OutlineInputBorder()),
              validator: (value) => (value == null || value.trim().isEmpty) ? 'Add a short description.' : null,
            ),
            OutlinedButton.icon(onPressed: _pickDate, icon: const Icon(Icons.event), label: Text(day(_date))),
            if (_error != null) Notice(_error!, kind: NoticeKind.error),
            const Gap(16),
            BusyButton(label: widget.existing == null ? 'Save transaction' : 'Save changes', busyLabel: 'Saving…', busy: _busy, onPressed: _save),
          ]),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------- CSV import

class _ImportScreen extends StatefulWidget {
  const _ImportScreen({required this.api, required this.onError});

  final ApiClient api;
  final String? Function(Object error) onError;

  @override
  State<_ImportScreen> createState() => _ImportScreenState();
}

class _ImportScreenState extends State<_ImportScreen> {
  static const _fieldLabels = {
    'date': 'Date column',
    'amount': 'Amount column',
    'description': 'Description column',
    'type': 'Transaction type',
    'category': 'Category',
  };

  Uint8List? _bytes;
  String? _name;
  Json? _info;
  Map<String, String> _mapping = {};
  bool _busy = false;
  String? _error;

  Future<void> _pick() async {
    final files = await FilePicker.pickFiles(type: FileType.any);
    if (files.isEmpty) return;
    final file = files.first;
    if (!file.name.toLowerCase().endsWith('.csv')) {
      setState(() => _error = 'Choose a .csv file.');
      return;
    }
    final bytes = await file.xFile.readAsBytes();
    setState(() {
      _bytes = bytes;
      _name = file.name;
      _info = null;
      _error = null;
      _busy = true;
    });
    try {
      final info = await widget.api.upload('/transactions/import/inspect', bytes: bytes, filename: file.name);
      final suggested = asMap(info['suggested']);
      setState(() {
        _info = info;
        _mapping = {for (final key in _fieldLabels.keys) key: '${suggested[key] ?? ''}'};
      });
    } catch (error) {
      setState(() => _error = widget.onError(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _run() async {
    final info = _info;
    if (info == null || _bytes == null) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await widget.api.upload(
        '/transactions/import',
        bytes: _bytes!,
        filename: _name ?? 'transactions.csv',
        fields: info['standard'] == true ? null : {for (final entry in _mapping.entries) '${entry.key}_column': entry.value},
      );
      if (mounted) Navigator.pop(context, intOr(result['imported']));
    } catch (error) {
      if (mounted) setState(() => _error = widget.onError(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final info = _info;
    final columns = asStrings(info?['columns']);
    final rows = intOr(info?['rows']);
    List<String> optionsFor(String key) => switch (key) {
          'type' => [...asStrings(info?['type_options']), ...columns],
          'category' => [...asStrings(info?['category_options']), ...columns],
          _ => columns,
        };
    return Scaffold(
      appBar: AppBar(title: const Text('Import transactions')),
      body: PageList(children: [
        const PageIntro(
          'Upload a CSV to append rows to your ledger. Standard FinSight files (date, type, category, amount, description) import directly; other bank exports can be mapped.',
        ),
        OutlinedButton.icon(onPressed: _busy ? null : _pick, icon: const Icon(Icons.folder_open), label: Text(_name ?? 'Choose a CSV file')),
        if (_busy && info == null) const Padding(padding: EdgeInsets.all(24), child: LoadingView(label: 'Reading the file…')),
        if (_error != null) Notice(_error!, kind: NoticeKind.error),
        if (info != null && info['standard'] == true) Notice('Standard FinSight format detected · ${count(rows)} rows.', kind: NoticeKind.success),
        if (info != null && info['standard'] != true) ...[
          Notice('Custom format detected (${count(rows)} rows). Match your columns to FinSight fields:'),
          const Gap(),
          for (final key in _fieldLabels.keys)
            Dropdown<String>(
              label: _fieldLabels[key]!,
              value: _mapping[key],
              items: optionsFor(key),
              onChanged: (value) => setState(() => _mapping[key] = value ?? ''),
            ),
          const SectionTitle('First five rows of the file'),
          TableView(columns: [for (final c in columns) Col(c, c)], rows: asMaps(info['preview'])),
        ],
        if (info != null) ...[
          const Gap(16),
          BusyButton(label: 'Import ${count(rows)} rows', busyLabel: 'Importing…', icon: Icons.upload, busy: _busy, onPressed: _run),
        ],
      ]),
    );
  }
}
