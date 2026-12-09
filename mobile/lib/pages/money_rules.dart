// Money Rules (frontend/src/pages/MoneyRules.tsx).

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/ui.dart';

class MoneyRulesPage extends StatelessWidget {
  const MoneyRulesPage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      load: (api) => api.get('/plan/rules'),
      builder: (context, data, reload) {
        final ctx = asMap(data['context']);
        final run = asMap(data['latest']);
        final percentRules = asStrings(data['percent_rules']).toSet();
        String display(Json rule, Object? value) {
          final v = numOrNull(value);
          if (v == null) return 'N/A';
          return percentRules.contains(rule['rule_id']) ? percent(v) : money(v);
        }

        final rules = asMaps(run['rules']);
        return [
          const PageIntro('See which simple money checks were met and what each result means.'),
          if (ctx['month'] != null)
            Notice(
              'Rules use your ${ctx['month']} figures.',
              child: Wrap(crossAxisAlignment: WrapCrossAlignment.center, children: [
                Text('Rules use your ${ctx['month']} figures. Thresholds can be tuned in'),
                TextButton(onPressed: () => AppScope.of(context).open('settings'), child: const Text('Settings')),
              ]),
            )
          else
            const Notice('No dated transactions yet, so ledger-based rules will be marked not evaluated.', kind: NoticeKind.warning),
          const SectionTitle('Your reserve and debt'),
          _RulesForm(debtPayment: numOr(ctx['debt_payment']), onEvaluated: reload),
          if (run.isNotEmpty) ...[
            const SectionTitle('Rule results'),
            StaleNotice(stale: run['stale'] == true, what: 'rule check'),
            TableView(rows: rules, columns: [
              const Col('rule_id', 'Rule'),
              const Col('condition', 'Condition'),
              Col('current_value', 'Current', render: (r) => Text(display(r, r['current_value']))),
              Col('threshold', 'Threshold', render: (r) => Text(display(r, r['threshold']))),
              Col('result', 'Result', render: (r) => Pill('${r['result']}', tone: _tone('${r['result']}'))),
              const Col('priority', 'Priority'),
            ]),
            const Gap(8),
            for (final rule in rules)
              Details(title: '${rule['rule_id']} · ${rule['result']} · ${rule['priority']} priority', children: [
                Text.rich(TextSpan(children: [const TextSpan(text: 'Condition: ', style: TextStyle(fontWeight: FontWeight.w700)), TextSpan(text: '${rule['condition']}')])),
                const Gap(6),
                Text.rich(TextSpan(children: [
                  const TextSpan(text: 'Recommendation: ', style: TextStyle(fontWeight: FontWeight.w700)),
                  TextSpan(text: '${rule['recommendation']}'),
                ])),
                const Gap(6),
                Muted('${rule['details']}', small: true),
              ]),
          ],
        ];
      },
    );
  }

  static PillTone _tone(String result) => switch (result) {
        'Triggered' => PillTone.warn,
        'Passed' => PillTone.good,
        _ => PillTone.neutral,
      };
}

class _RulesForm extends StatefulWidget {
  const _RulesForm({required this.debtPayment, required this.onEvaluated});

  final double debtPayment;
  final Future<void> Function() onEvaluated;

  @override
  State<_RulesForm> createState() => _RulesFormState();
}

class _RulesFormState extends State<_RulesForm> {
  double _reserveCurrent = 0;
  double _reserveTarget = 0;
  late double _debt = widget.debtPayment;
  bool _busy = false;
  String? _error;

  Future<void> _evaluate() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await AppScope.of(context).api.post('/plan/rules', {'reserve_current': _reserveCurrent, 'reserve_target': _reserveTarget, 'debt_payment': _debt});
      await widget.onEvaluated();
    } catch (error) {
      if (mounted) setState(() => _error = errorMessage(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => InfoCard(children: [
        if (_error != null) Notice(_error!, kind: NoticeKind.error),
        NumberField(
          label: 'Current emergency reserve',
          value: _reserveCurrent,
          onChanged: (v) => _reserveCurrent = v,
          hint: 'Not inferred from transactions; enter what you have set aside.',
        ),
        NumberField(label: 'Emergency reserve target', value: _reserveTarget, onChanged: (v) => _reserveTarget = v),
        NumberField(
          label: 'Monthly debt payment',
          value: _debt,
          onChanged: (v) => _debt = v,
          hint: "Prefilled from expenses described as 'debt payment'. Check it.",
        ),
        BusyButton(label: 'Evaluate rules', busyLabel: 'Checking…', busy: _busy, onPressed: _evaluate),
      ]);
}
