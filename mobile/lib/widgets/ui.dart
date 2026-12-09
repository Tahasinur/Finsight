// Shared building blocks for the FinSight pages, mirroring frontend/src/components/ui.tsx.

import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../api/client.dart';
import '../api/json.dart';
import '../app_scope.dart';
import '../format.dart';

// ---------------------------------------------------------------- page loading

/// Loads one JSON payload and renders it as a scrollable, pull-to-refresh page.
///
/// Reloads keep the previous data on screen (with a thin progress bar), so
/// forms built from it keep what the user typed, like the web app's cache.
class LoadedPage extends StatefulWidget {
  const LoadedPage({super.key, required this.load, required this.builder, this.loadingLabel = 'Loading…'});

  final Future<Json> Function(ApiClient api) load;
  final List<Widget> Function(BuildContext context, Json data, Future<void> Function() reload) builder;
  final String loadingLabel;

  @override
  State<LoadedPage> createState() => _LoadedPageState();
}

class _LoadedPageState extends State<LoadedPage> {
  Json? _data;
  Object? _error;
  bool _loading = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_data == null && _error == null && !_loading) _reload();
  }

  Future<void> _reload() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await widget.load(AppScope.of(context).api);
      if (mounted) setState(() => _data = data);
    } catch (error) {
      if (!mounted) return;
      if (_data == null) {
        setState(() => _error = error);
      } else {
        showError(context, error);
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final data = _data;
    if (data == null) {
      if (_error != null) return ErrorView(error: _error!, onRetry: _reload);
      return LoadingView(label: widget.loadingLabel);
    }
    return Stack(children: [
      RefreshIndicator(onRefresh: _reload, child: PageList(children: widget.builder(context, data, _reload))),
      if (_loading) const Positioned(top: 0, left: 0, right: 0, child: LinearProgressIndicator(minHeight: 2)),
    ]);
  }
}

class PageList extends StatelessWidget {
  const PageList({super.key, required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) => ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
        children: children,
      );
}

class LoadingView extends StatelessWidget {
  const LoadingView({super.key, this.label = 'Loading…'});

  final String label;

  @override
  Widget build(BuildContext context) => Center(
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          const CircularProgressIndicator(),
          const SizedBox(height: 12),
          Text(label),
        ]),
      );
}

class ErrorView extends StatelessWidget {
  const ErrorView({super.key, required this.error, required this.onRetry});

  final Object error;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final message = AppScope.of(context).onError(error);
    if (message == null) return const SizedBox.shrink();
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Icon(Icons.cloud_off, size: 40, color: Theme.of(context).colorScheme.error),
          const SizedBox(height: 12),
          Text(message, textAlign: TextAlign.center),
          const SizedBox(height: 16),
          OutlinedButton(onPressed: onRetry, child: const Text('Try again')),
        ]),
      ),
    );
  }
}

// ---------------------------------------------------------------- text and layout

class PageIntro extends StatelessWidget {
  const PageIntro(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Text(text, style: Theme.of(context).textTheme.bodyMedium?.copyWith(color: Theme.of(context).colorScheme.onSurfaceVariant)),
      );
}

class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key, this.trailing});

  final String text;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 24, bottom: 8),
        child: Row(children: [
          Expanded(child: Text(text, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700))),
          ?trailing,
        ]),
      );
}

class Muted extends StatelessWidget {
  const Muted(this.text, {super.key, this.small = false});

  final String text;
  final bool small;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final style = small ? theme.textTheme.bodySmall : theme.textTheme.bodyMedium;
    return Text(text, style: style?.copyWith(color: theme.colorScheme.onSurfaceVariant));
  }
}

class Gap extends StatelessWidget {
  const Gap([this.size = 12, Key? key]) : super(key: key);

  final double size;

  @override
  Widget build(BuildContext context) => SizedBox(height: size);
}

/// A card with an optional title, subtitle and trailing action.
class InfoCard extends StatelessWidget {
  const InfoCard({super.key, this.title, this.subtitle, this.action, required this.children, this.color});

  final String? title;
  final String? subtitle;
  final Widget? action;
  final List<Widget> children;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      color: color,
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          if (title != null || action != null)
            Row(children: [
              Expanded(child: Text(title ?? '', style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700))),
              ?action,
            ]),
          if (subtitle != null) ...[const SizedBox(height: 4), Muted(subtitle!, small: true)],
          if (title != null || subtitle != null) const SizedBox(height: 12),
          ...children,
        ]),
      ),
    );
  }
}

// ---------------------------------------------------------------- metrics

class Metric extends StatelessWidget {
  const Metric({super.key, required this.label, required this.value, this.hint});

  final String label;
  final String value;
  final String? hint;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(label, style: theme.textTheme.labelMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
          const SizedBox(height: 6),
          Text(value, style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700)),
          if (hint != null) ...[const SizedBox(height: 4), Muted(hint!, small: true)],
        ]),
      ),
    );
  }
}

/// Two metrics per row on phones, four on wider screens.
class MetricGrid extends StatelessWidget {
  const MetricGrid({super.key, required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) => LayoutBuilder(builder: (context, constraints) {
        final columns = constraints.maxWidth > 700 ? 4 : 2;
        const spacing = 10.0;
        final width = (constraints.maxWidth - spacing * (columns - 1)) / columns;
        return Wrap(
          spacing: spacing,
          runSpacing: spacing,
          children: [for (final child in children) SizedBox(width: width, child: child)],
        );
      });
}

// ---------------------------------------------------------------- notices

enum NoticeKind { info, success, warning, error }

class Notice extends StatelessWidget {
  const Notice(this.text, {super.key, this.kind = NoticeKind.info, this.child});

  final String text;
  final NoticeKind kind;
  final Widget? child;

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final (Color base, IconData icon) = switch (kind) {
      NoticeKind.success => (Colors.green, Icons.check_circle_outline),
      NoticeKind.warning => (Colors.amber.shade800, Icons.warning_amber_rounded),
      NoticeKind.error => (Colors.red, Icons.error_outline),
      NoticeKind.info => (Colors.blueGrey, Icons.info_outline),
    };
    return Container(
      margin: const EdgeInsets.symmetric(vertical: 6),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: base.withValues(alpha: dark ? 0.22 : 0.10),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: base.withValues(alpha: 0.35)),
      ),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(icon, size: 20, color: base),
        const SizedBox(width: 10),
        Expanded(child: child ?? Text(text)),
      ]),
    );
  }
}

class StaleNotice extends StatelessWidget {
  const StaleNotice({super.key, required this.stale, required this.what});

  final bool stale;
  final String what;

  @override
  Widget build(BuildContext context) => stale
      ? Notice('Your transactions changed since this $what was run. Run it again for an up-to-date result.', kind: NoticeKind.warning)
      : const SizedBox.shrink();
}

class ModelPlaceholder extends StatelessWidget {
  const ModelPlaceholder({super.key, required this.title, required this.body, this.status = 'Model not connected yet'});

  final String title;
  final String body;
  final String status;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: scheme.outlineVariant),
        color: scheme.surfaceContainerLow,
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Pill(status),
        const SizedBox(height: 8),
        Text(title, style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 4),
        Muted(body),
      ]),
    );
  }
}

enum PillTone { good, warn, bad, neutral }

class Pill extends StatelessWidget {
  const Pill(this.text, {super.key, this.tone = PillTone.neutral});

  final String text;
  final PillTone tone;

  @override
  Widget build(BuildContext context) {
    final color = switch (tone) {
      PillTone.good => Colors.green.shade700,
      PillTone.warn => Colors.orange.shade800,
      PillTone.bad => Colors.red.shade700,
      PillTone.neutral => Theme.of(context).colorScheme.onSurfaceVariant,
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(color: color.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(99)),
      child: Text(text, style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.w600)),
    );
  }
}

// ---------------------------------------------------------------- tables

enum CellFormat { text, money, percent, number, decimal, date, month }

class Col {
  const Col(this.key, this.label, {this.format, this.render});

  final String key;
  final String label;
  final CellFormat? format;
  final Widget Function(Json row)? render;

  bool get numeric => const {CellFormat.money, CellFormat.percent, CellFormat.number, CellFormat.decimal}.contains(format);
}

/// Same rules as the web table's formatCell.
String formatCell(Object? value, CellFormat? format) {
  if (value == null || value == '') return '—';
  if (value is num) {
    final asDouble = value.toDouble();
    return switch (format) {
      CellFormat.money => money(asDouble),
      CellFormat.percent => percent(asDouble),
      CellFormat.decimal => number(asDouble, digits: 2),
      CellFormat.number => number(asDouble),
      _ => asDouble == asDouble.roundToDouble() ? number(asDouble) : number(asDouble, digits: 3),
    };
  }
  if (value is bool) return value ? 'Yes' : 'No';
  final text = '$value';
  return switch (format) {
    CellFormat.date => text.length >= 10 ? text.substring(0, 10) : text,
    CellFormat.month => monthLabel(text),
    _ => text,
  };
}

/// Horizontally scrollable data table.
class TableView extends StatelessWidget {
  const TableView({super.key, required this.columns, required this.rows, this.empty = 'Nothing to show yet.'});

  final List<Col> columns;
  final List<Json> rows;
  final String empty;

  @override
  Widget build(BuildContext context) {
    if (rows.isEmpty) return Padding(padding: const EdgeInsets.symmetric(vertical: 8), child: Muted(empty));
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      clipBehavior: Clip.antiAlias,
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: DataTable(
          headingRowHeight: 40,
          dataRowMinHeight: 40,
          dataRowMaxHeight: 64,
          columnSpacing: 20,
          columns: [
            for (final col in columns) DataColumn(label: Text(col.label, style: const TextStyle(fontWeight: FontWeight.w700)), numeric: col.numeric),
          ],
          rows: [
            for (final row in rows)
              DataRow(cells: [
                for (final col in columns)
                  DataCell(col.render != null
                      ? col.render!(row)
                      : ConstrainedBox(
                          constraints: const BoxConstraints(maxWidth: 260),
                          child: Text(formatCell(row[col.key], col.format), overflow: TextOverflow.ellipsis, maxLines: 2),
                        )),
              ]),
          ],
        ),
      ),
    );
  }
}

/// Table for a pandas frame payload: {total, columns, rows}.
class FrameTable extends StatelessWidget {
  const FrameTable({super.key, required this.table, this.allDecimal = false});

  final Json table;
  final bool allDecimal;

  static CellFormat? guess(String name) {
    if (name == 'date') return CellFormat.date;
    if (name == 'month') return CellFormat.month;
    if (RegExp('amount|income|expenses|balance|burn_rate').hasMatch(name)) return CellFormat.money;
    if (RegExp('ratio|share').hasMatch(name)) return CellFormat.percent;
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final columns = asStrings(table['columns']);
    final rows = asMaps(table['rows']);
    final total = intOr(table['total'], rows.length);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      TableView(
        columns: [for (final name in columns) Col(name, name.replaceAll('_', ' '), format: allDecimal ? CellFormat.decimal : guess(name))],
        rows: rows,
      ),
      if (total > rows.length) Muted('Showing the first ${count(rows.length)} of ${count(total)} rows.', small: true),
    ]);
  }
}

class Details extends StatelessWidget {
  const Details({super.key, required this.title, required this.children});

  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Card(
        margin: const EdgeInsets.only(bottom: 8),
        clipBehavior: Clip.antiAlias,
        child: ExpansionTile(
          title: Text(title, style: const TextStyle(fontWeight: FontWeight.w600)),
          childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
          expandedCrossAxisAlignment: CrossAxisAlignment.start,
          children: children,
        ),
      );
}

// ---------------------------------------------------------------- inputs

/// Numeric text field that keeps its own controller in sync with [value].
class NumberField extends StatefulWidget {
  const NumberField({super.key, required this.label, required this.value, required this.onChanged, this.hint, this.decimals = true, this.prefix});

  final String label;
  final double value;
  final ValueChanged<double> onChanged;
  final String? hint;
  final bool decimals;
  final String? prefix;

  @override
  State<NumberField> createState() => _NumberFieldState();
}

class _NumberFieldState extends State<NumberField> {
  late final TextEditingController _controller = TextEditingController(text: _text(widget.value));

  String _text(double value) => value == value.roundToDouble() ? value.toStringAsFixed(0) : value.toStringAsFixed(2);

  @override
  void didUpdateWidget(NumberField oldWidget) {
    super.didUpdateWidget(oldWidget);
    // Only overwrite the text when the value changed from outside (e.g. data loaded).
    if ((double.tryParse(_controller.text.trim()) ?? 0) != widget.value) _controller.text = _text(widget.value);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: TextField(
          controller: _controller,
          keyboardType: TextInputType.numberWithOptions(decimal: widget.decimals),
          decoration: InputDecoration(
            labelText: widget.label,
            helperText: widget.hint,
            helperMaxLines: 3,
            prefixText: widget.prefix,
            border: const OutlineInputBorder(),
          ),
          onChanged: (text) => widget.onChanged(double.tryParse(text.trim()) ?? 0),
        ),
      );
}

class LabeledSlider extends StatelessWidget {
  const LabeledSlider({super.key, required this.label, required this.value, required this.min, required this.max, required this.onChanged, this.divisions, this.hint});

  final String label;
  final double value;
  final double min;
  final double max;
  final int? divisions;
  final String? hint;
  final ValueChanged<double> onChanged;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(label, style: const TextStyle(fontWeight: FontWeight.w600)),
          Slider(value: value.clamp(min, max), min: min, max: max, divisions: divisions, onChanged: onChanged),
          if (hint != null) Muted(hint!, small: true),
        ]),
      );
}

class TextInput extends StatelessWidget {
  const TextInput({super.key, required this.controller, required this.label, this.hint, this.maxLength, this.obscure = false, this.keyboardType});

  final TextEditingController controller;
  final String label;
  final String? hint;
  final int? maxLength;
  final bool obscure;
  final TextInputType? keyboardType;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: TextField(
          controller: controller,
          maxLength: maxLength,
          obscureText: obscure,
          keyboardType: keyboardType,
          decoration: InputDecoration(labelText: label, helperText: hint, helperMaxLines: 2, border: const OutlineInputBorder(), counterText: ''),
        ),
      );
}

class Dropdown<T> extends StatelessWidget {
  const Dropdown({super.key, required this.label, required this.value, required this.items, required this.onChanged, this.labelOf});

  final String label;
  final T? value;
  final List<T> items;
  final ValueChanged<T?> onChanged;
  final String Function(T item)? labelOf;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: DropdownButtonFormField<T>(
          key: ValueKey('$label:$value:${items.length}'),
          initialValue: items.contains(value) ? value : null,
          isExpanded: true,
          decoration: InputDecoration(labelText: label, border: const OutlineInputBorder()),
          items: [
            for (final item in items)
              DropdownMenuItem<T>(value: item, child: Text(labelOf?.call(item) ?? '$item', overflow: TextOverflow.ellipsis)),
          ],
          onChanged: onChanged,
        ),
      );
}

class BusyButton extends StatelessWidget {
  const BusyButton({super.key, required this.label, required this.busy, required this.onPressed, this.busyLabel, this.icon, this.danger = false, this.tonal = false});

  final String label;
  final String? busyLabel;
  final bool busy;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool danger;
  final bool tonal;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final style = FilledButton.styleFrom(
      minimumSize: const Size.fromHeight(46),
      backgroundColor: danger ? scheme.error : null,
      foregroundColor: danger ? scheme.onError : null,
    );
    final child = busy
        ? Row(mainAxisSize: MainAxisSize.min, children: [
            const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2)),
            const SizedBox(width: 10),
            Text(busyLabel ?? label),
          ])
        : Row(mainAxisSize: MainAxisSize.min, children: [
            if (icon != null) ...[Icon(icon, size: 18), const SizedBox(width: 8)],
            Flexible(child: Text(label, overflow: TextOverflow.ellipsis)),
          ]);
    final action = busy ? null : onPressed;
    return tonal ? FilledButton.tonal(onPressed: action, style: style, child: child) : FilledButton(onPressed: action, style: style, child: child);
  }
}

// ---------------------------------------------------------------- feedback helpers

void toast(BuildContext context, String message) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(message)));
}

/// Returns the text to show for an error, or null when the session expired (the app signs out).
String? errorMessage(BuildContext context, Object error) => AppScope.of(context).onError(error);

/// Shows an error as a snackbar unless it was an expired session (which signs out).
void showError(BuildContext context, Object error) {
  final message = errorMessage(context, error);
  if (message != null) toast(context, message);
}

Future<bool> confirm(BuildContext context, {required String title, required String body, String action = 'Confirm', bool danger = false}) async {
  final result = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text(title),
      content: Text(body),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
        FilledButton(
          style: danger ? FilledButton.styleFrom(backgroundColor: Theme.of(context).colorScheme.error) : null,
          onPressed: () => Navigator.pop(context, true),
          child: Text(action),
        ),
      ],
    ),
  );
  return result == true;
}

/// Downloads [path] from the API and lets the user pick where to save it.
Future<void> downloadAndSave(BuildContext context, {required String path, required String fileName, required String mimeType}) async {
  final api = AppScope.of(context).api;
  try {
    final Uint8List bytes = await api.download(path);
    final saved = await FilePicker.saveFile(fileName: fileName, bytes: bytes, mimeType: mimeType);
    if (context.mounted && saved != null) toast(context, 'Saved $fileName.');
  } catch (error) {
    if (context.mounted) showError(context, error);
  }
}
