// Goals (frontend/src/pages/Goals.tsx): plan a goal (A* route), list and archive active goals.

import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/charts.dart';
import '../widgets/ui.dart';

class GoalsPage extends StatelessWidget {
  const GoalsPage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      load: (api) => api.get('/plan/goals'),
      builder: (context, data, reload) {
        final baseline = numOr(data['baseline']);
        final run = asMap(data['latest']);
        return [
          const PageIntro('Choose a goal and see a monthly saving route that fits your limit and target date.'),
          Muted('Your latest month left ${money(baseline)} after spending. Current goal savings must be entered by you.'),
          const Gap(),
          _GoalForm(baseline: baseline, onPlanned: reload),
          const SectionTitle('Your active goals'),
          _ActiveGoals(goals: asMaps(data['goals']), onArchived: reload),
          if (run.isNotEmpty) _GoalRoute(run: run),
        ];
      },
    );
  }
}

class _GoalForm extends StatefulWidget {
  const _GoalForm({required this.baseline, required this.onPlanned});

  final double baseline;
  final Future<void> Function() onPlanned;

  @override
  State<_GoalForm> createState() => _GoalFormState();
}

class _GoalFormState extends State<_GoalForm> {
  final _name = TextEditingController();
  double _target = 0;
  double _saved = 0;
  late double _maxMonthly = widget.baseline;
  DateTime _deadline = DateTime.now().add(const Duration(days: 180));
  bool _limitLifestyle = false;
  double _lifestyleCut = 0;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<void> _pickDeadline() async {
    final today = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _deadline.isBefore(today) ? today : _deadline,
      firstDate: DateTime(today.year, today.month, today.day),
      lastDate: today.add(const Duration(days: 365 * 30)),
    );
    if (picked != null) setState(() => _deadline = picked);
  }

  Future<void> _plan() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await AppScope.of(context).api.post('/plan/goals', {
        'goal_name': _name.text.trim(),
        'target_amount': _target,
        'current_savings': _saved,
        'max_monthly_saving': _maxMonthly,
        'lifestyle_cut': _limitLifestyle ? _lifestyleCut : null,
        'deadline': isoDate(_deadline),
      });
      await widget.onPlanned();
    } catch (error) {
      if (mounted) setState(() => _error = errorMessage(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => InfoCard(title: 'Plan a goal', children: [
        if (_error != null) Notice(_error!, kind: NoticeKind.error),
        TextInput(controller: _name, label: 'Goal name', maxLength: 100),
        NumberField(label: 'Target price', value: _target, onChanged: (v) => _target = v),
        NumberField(label: 'Current savings', value: _saved, onChanged: (v) => _saved = v),
        NumberField(label: 'Maximum monthly saving', value: _maxMonthly, onChanged: (v) => _maxMonthly = v),
        OutlinedButton.icon(onPressed: _pickDeadline, icon: const Icon(Icons.event), label: Text('Target deadline: ${day(_deadline)}')),
        CheckboxListTile(
          contentPadding: EdgeInsets.zero,
          value: _limitLifestyle,
          onChanged: (value) => setState(() => _limitLifestyle = value ?? false),
          title: const Text('Cap how much extra I cut from monthly spending'),
          controlAffinity: ListTileControlAffinity.leading,
        ),
        if (_limitLifestyle) NumberField(label: 'Maximum extra lifestyle cut per month', value: _lifestyleCut, onChanged: (v) => _lifestyleCut = v),
        const Gap(4),
        BusyButton(label: 'Find my route', busyLabel: 'Finding a route…', busy: _busy, onPressed: _plan),
      ]);
}

class _ActiveGoals extends StatelessWidget {
  const _ActiveGoals({required this.goals, required this.onArchived});

  final List<Json> goals;
  final Future<void> Function() onArchived;

  Future<void> _archive(BuildContext context, Json goal) async {
    final ok = await confirm(
      context,
      title: 'Archive goal?',
      body: 'Archive the goal "${goal['goal_name']}"? It will no longer show on the Overview.',
      action: 'Archive',
    );
    if (!ok || !context.mounted) return;
    try {
      await AppScope.of(context).api.delete('/plan/goals/${Uri.encodeComponent('${goal['goal_id']}')}');
      await onArchived();
    } catch (error) {
      if (context.mounted) showError(context, error);
    }
  }

  @override
  Widget build(BuildContext context) => TableView(
        rows: goals,
        empty: 'No active goals yet.',
        columns: [
          const Col('goal_name', 'Goal'),
          const Col('target_amount', 'Target', format: CellFormat.money),
          const Col('current_savings', 'Saved', format: CellFormat.money),
          const Col('monthly_saving_limit', 'Monthly limit', format: CellFormat.money),
          const Col('deadline_date', 'Deadline', format: CellFormat.date),
          Col('archive', '', render: (goal) => TextButton(onPressed: () => _archive(context, goal), child: const Text('Archive'))),
        ],
      );
}

class _GoalRoute extends StatelessWidget {
  const _GoalRoute({required this.run});

  final Json run;

  @override
  Widget build(BuildContext context) {
    final result = asMap(run['result']);
    final feasible = result['feasible'] == true;
    final path = asMaps(result['selected_path']);
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      SectionTitle('Roadmap · ${result['goal_name']}'),
      StaleNotice(stale: run['stale'] == true, what: 'goal route'),
      Text.rich(TextSpan(children: [
        const TextSpan(text: 'Route status: ', style: TextStyle(fontWeight: FontWeight.w700)),
        TextSpan(text: feasible ? 'A route fits your saving limit' : 'No route fits these inputs'),
      ])),
      const Gap(8),
      if (!feasible)
        Notice('${result['explanation']}', kind: NoticeKind.error)
      else ...[
        if (run['reaches_after_deadline'] == true)
          Notice('This route reaches the goal after your deadline of ${run['deadline']}.', kind: NoticeKind.warning),
        MetricGrid(children: [
          Metric(label: 'Months to goal', value: '${result['path_length'] ?? '—'}'),
          Metric(label: 'Goal reached', value: monthLabel(strOrNull(result['goal_month']))),
          Metric(label: 'Lifestyle adjustment', value: numOrNull(result['final_cost'])?.toStringAsFixed(2) ?? '—'),
          Metric(label: 'Monthly options checked', value: count(intOr(result['nodes_explored']))),
        ]),
        const Gap(),
        InfoCard(title: 'Savings over time', children: [
          LineChartView(
            labels: [for (final step in path) monthLabel('${step['month']}').split(' ').first],
            values: [for (final step in path) numOrNull(step['savings'])],
            target: numOrNull(result['target_amount']),
          ),
        ]),
        InfoCard(title: 'Monthly path', children: [
          TableView(rows: path, columns: const [
            Col('month', 'Month', format: CellFormat.month),
            Col('monthly_saving', 'Saving', format: CellFormat.money),
            Col('savings', 'Cumulative', format: CellFormat.money),
            Col('remaining_target', 'Remaining', format: CellFormat.money),
          ]),
        ]),
        const SectionTitle('Why this route'),
        const Muted(
          'The route reaches your goal using the monthly contributions shown. It favours steady saving and adds a small adjustment cost when a month goes beyond your usual surplus.',
        ),
      ],
      if (run['saved_goal_id'] != null) ...[
        const Gap(8),
        const Muted('This goal is saved to your account and appears on the Overview and in the purchase check.', small: true),
      ],
    ]);
  }
}
