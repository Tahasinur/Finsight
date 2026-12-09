import 'package:material_ui/material_ui.dart';

import '../api/models.dart';
import '../format.dart';

/// One ledger row; used by Overview and Transactions.
class TransactionTile extends StatelessWidget {
  const TransactionTile({super.key, required this.transaction, this.onTap, this.trailingAction});

  final Transaction transaction;
  final VoidCallback? onTap;
  final Widget? trailingAction;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final income = transaction.isIncome;
    final color = income ? Colors.green.shade700 : scheme.onSurface;
    final name = (transaction.description?.isNotEmpty ?? false) ? transaction.description! : (transaction.category ?? 'Transaction');
    return ListTile(
      contentPadding: EdgeInsets.zero,
      onTap: onTap,
      leading: CircleAvatar(
        backgroundColor: income ? Colors.green.withValues(alpha: 0.15) : scheme.surfaceContainerHighest,
        child: Text(name.isEmpty ? '?' : name[0].toUpperCase(), style: TextStyle(color: color, fontWeight: FontWeight.w700)),
      ),
      title: Text(name, maxLines: 1, overflow: TextOverflow.ellipsis),
      subtitle: Text('${transaction.category ?? 'Uncategorized'} · ${day(transaction.date)}'),
      trailing: Row(mainAxisSize: MainAxisSize.min, children: [
        Text('${income ? '+' : '−'}${money(transaction.amount)}', style: TextStyle(color: color, fontWeight: FontWeight.w600)),
        ?trailingAction,
      ]),
    );
  }
}
