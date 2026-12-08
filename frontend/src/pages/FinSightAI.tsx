import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { BudgetRun, GoalRun, PurchaseRun, RuleRow } from "../api/types";
import { Card, DataTable, ErrorState, Loading, Metric, Notice, PageHeader, Section, ui } from "../components/ui";
import { money, monthLabel, percent, titleCase } from "../lib/format";

interface Brief {
  summary: {
    month: string;
    income: number;
    expenses: number;
    remaining_balance: number;
    savings_ratio: number | null;
    monthly_burn_rate: number;
    discretionary_ratio: number | null;
    ledger_rows: number;
  } | null;
  spending_pattern: { profile: string; note: string | null };
  stale: string[];
  runs: { purchase?: PurchaseRun; budget?: BudgetRun; rules?: { rules: RuleRow[] }; goals?: GoalRun };
  triggered_rules: RuleRow[];
  actions: { priority: string; source: string; text: string }[];
}

export function FinSightAI() {
  const query = useQuery({ queryKey: ["ai-brief"], queryFn: () => api.get<Brief>("/ai/brief") });
  if (query.isPending) return <Loading label="Putting your brief together…" />;
  if (query.isError) return <ErrorState error={query.error} />;
  const brief = query.data;
  const { purchase, budget, rules, goals } = brief.runs;

  return (
    <>
      <PageHeader title="FinSight AI" caption="Your financial brief: a plain-language summary of your money and the planning tools you have run." />
      {brief.stale.length > 0 && <Notice kind="warning">Your transactions changed since you last ran {brief.stale.join(", ")}. Run them again to include their results here.</Notice>}

      <Section title="Top actions">
        {brief.actions.length === 0 ? (
          <Notice>No evidence-backed actions yet. Run Money Rules, Budget Helper, Goals or a purchase check to build this list.</Notice>
        ) : (
          <div className={ui.grid3}>
            {brief.actions.map((action, index) => (
              <Card key={index} title={`${index + 1}. ${action.source}`} subtitle={`${action.priority} priority`}>
                <p>{action.text}</p>
              </Card>
            ))}
          </div>
        )}
      </Section>

      <Section title="Financial summary">
        {!brief.summary ? (
          <Notice>No dated transactions yet. Add some on the Transactions page.</Notice>
        ) : (
          <>
            <div className={ui.grid4}>
              <Metric label="Monthly income" value={money(brief.summary.income)} />
              <Metric label="Monthly expenses" value={money(brief.summary.expenses)} />
              <Metric label="Left over" value={money(brief.summary.remaining_balance)} />
              <Metric label="Savings ratio" value={percent(brief.summary.savings_ratio)} />
            </div>
            <p className={ui.tableNote}>
              Latest month: {monthLabel(brief.summary.month)} · {brief.summary.ledger_rows.toLocaleString()} ledger rows · spending pace {money(brief.summary.monthly_burn_rate)} · optional share {percent(brief.summary.discretionary_ratio)}
            </p>
          </>
        )}
      </Section>

      <Section title="Spending pattern">
        <Card>
          <p>
            <b>Latest-month pattern:</b> {brief.spending_pattern.profile}
          </p>
          {brief.spending_pattern.note && <p className={ui.tableNote}>{brief.spending_pattern.note}</p>}
          <p className={ui.tableNote}>This compares your own months with each other. It is not a diagnosis or a risk rating.</p>
        </Card>
      </Section>

      <div className={ui.grid2} style={{ marginTop: 28 }}>
        <Card title="Budget suggestions" action={<Link to="/budget" className={ui.ghost}>Budget Helper</Link>}>
          {!budget ? (
            <p className={ui.muted}>Run Budget Helper to add an allocation here.</p>
          ) : budget.result.feasible ? (
            <DataTable rows={Object.entries(budget.result.allocations).map(([k, v]) => ({ k: titleCase(k), v }))} columns={[{ key: "k", label: "Allocation" }, { key: "v", label: "Amount", format: "money" }]} />
          ) : (
            <Notice kind="warning">{budget.result.explanation}</Notice>
          )}
        </Card>
        <Card title="Should I buy this?" action={<Link to="/buy" className={ui.ghost}>Check a purchase</Link>}>
          {!purchase ? (
            <p className={ui.muted}>Check a purchase to include its estimate and goal impact.</p>
          ) : (
            <>
              <p>
                <b>{purchase.item_name}</b> · {money(purchase.price)}
              </p>
              <p>
                Main estimate <b>{purchase.prediction.logistic_regression.predicted_class}</b> · second opinion <b>{purchase.prediction.knn.predicted_class}</b>
              </p>
              <p className={ui.tableNote}>Estimates use synthetic examples, not observed purchases.</p>
            </>
          )}
        </Card>
        <Card title="Saving recommendations" action={<Link to="/rules" className={ui.ghost}>Money Rules</Link>}>
          {!rules ? (
            <p className={ui.muted}>Run Money Rules to include your reserve and debt checks.</p>
          ) : brief.triggered_rules.length === 0 ? (
            <Notice kind="success">No rules were triggered in your latest check.</Notice>
          ) : (
            <ul className={ui.list}>
              {brief.triggered_rules.map((rule) => (
                <li key={rule.rule_id}>
                  <b>
                    {rule.rule_id} · {rule.priority}:
                  </b>{" "}
                  {rule.recommendation}
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="Goal roadmap" action={<Link to="/goals" className={ui.ghost}>Goals</Link>}>
          {!goals ? (
            <p className={ui.muted}>Plan a goal to include its monthly route.</p>
          ) : goals.result.feasible ? (
            <p>
              <b>{goals.result.goal_name}:</b> {money(goals.result.target_amount)} in {goals.result.path_length} months, around {monthLabel(goals.result.goal_month)}.
            </p>
          ) : (
            <Notice kind="warning">{goals.result.explanation}</Notice>
          )}
        </Card>
      </div>
    </>
  );
}
