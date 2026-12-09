import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { api, errorText } from "../api/client";
import type { Goal, PurchaseRun } from "../api/types";
import { Card, DataTable, ErrorState, Field, Loading, Metric, Notice, NumberField, PageHeader, Section, StaleNotice, ui } from "../components/ui";
import { money, number, percent } from "../lib/format";

interface PurchasePage {
  context: {
    monthly_income: number;
    monthly_expenses: number;
    savings_rate: number;
    ledger_balance: number;
    consumer_type: string;
    consumer_note: string | null;
    days_left_default: number;
    categories: string[];
    goals: Goal[];
  };
  class_names: string[];
  latest: PurchaseRun | null;
}

const VERDICT_STYLE: Record<string, { background: string; color: string }> = {
  "Strong Yes": { background: "var(--verdict-yes-bg)", color: "var(--verdict-yes-text)" },
  "Cautious Yes": { background: "var(--verdict-cautious-bg)", color: "var(--verdict-cautious-text)" },
  "Better Wait": { background: "var(--verdict-wait-bg)", color: "var(--verdict-wait-text)" },
  No: { background: "var(--verdict-no-bg)", color: "var(--verdict-no-text)" },
};

export function ShouldIBuy() {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["purchase"], queryFn: () => api.get<PurchasePage>("/plan/purchase") });
  const [form, setForm] = useState({ item_name: "", category: "", price: 0, balance: 0, days_left: 0, urgency: 3, goal_id: "" });
  useEffect(() => {
    if (query.data) {
      const c = query.data.context;
      setForm((f) => ({ ...f, category: f.category || c.categories[0], balance: f.balance || c.ledger_balance, days_left: f.days_left || c.days_left_default }));
    }
  }, [query.data]);

  const check = useMutation({
    mutationFn: () => api.post<PurchaseRun>("/plan/purchase", { ...form, goal_id: form.goal_id || null }),
    onSuccess: (run) => {
      client.setQueryData<PurchasePage>(["purchase"], (old) => (old ? { ...old, latest: run } : old));
      client.invalidateQueries({ queryKey: ["ai-brief"] });
    },
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    check.mutate();
  };

  if (query.isPending) return <Loading label="Preparing the purchase check…" />;
  if (query.isError) return <ErrorState error={query.error} />;
  const { context, class_names: classNames } = query.data;
  const run = query.data.latest;
  const set = <K extends keyof typeof form>(key: K, value: (typeof form)[K]) => setForm((f) => ({ ...f, [key]: value }));

  return (
    <>
      <PageHeader title="Should I Buy This?" caption="Check how a purchase may affect your monthly budget and the goals you have saved." />
      <Notice kind="warning">This estimate learns from labelled synthetic examples, not real purchase outcomes. Use it as a thinking aid, not financial advice.</Notice>

      <div className={ui.grid4} style={{ marginTop: 16 }}>
        <Metric label="Recorded monthly income" value={money(context.monthly_income)} />
        <Metric label="Recorded monthly spending" value={money(context.monthly_expenses)} />
        <Metric label="Recorded savings rate" value={percent(context.savings_rate)} />
        <Metric label="Spending pattern" value={context.consumer_type} hint={context.consumer_note ?? undefined} />
      </div>

      <Section title="Check a purchase">
        <Card>
          <form className={ui.form} onSubmit={submit}>
            {check.isError && <Notice kind="error">{errorText(check.error)}</Notice>}
            <div className={ui.fieldRow}>
              <Field label="What are you thinking of buying?">{(id) => <input id={id} className={ui.input} maxLength={100} value={form.item_name} onChange={(e) => set("item_name", e.target.value)} />}</Field>
              <Field label="Category">
                {(id) => (
                  <select id={id} className={ui.input} value={form.category} onChange={(e) => set("category", e.target.value)}>
                    {context.categories.map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                )}
              </Field>
            </div>
            <div className={ui.fieldRow}>
              <NumberField label="Price (USD)" value={form.price} onChange={(v) => set("price", v)} />
              <NumberField label="Your current available balance" value={form.balance} onChange={(v) => set("balance", v)} hint="Prefilled from your recorded net flow. Replace it with your real available cash; no bank is connected." />
              <NumberField label="Days left this month" value={form.days_left} onChange={(v) => set("days_left", Math.round(v))} max={31} />
            </div>
            <div className={ui.fieldRow}>
              <Field label={`How important is this purchase? ${form.urgency} of 5`}>
                {(id) => <input id={id} className={ui.range} type="range" min={1} max={5} step={1} value={form.urgency} onChange={(e) => set("urgency", Number(e.target.value))} />}
              </Field>
              <Field label="Goal this purchase could affect (optional)">
                {(id) => (
                  <select id={id} className={ui.input} value={form.goal_id} onChange={(e) => set("goal_id", e.target.value)}>
                    <option value="">No goal selected</option>
                    {context.goals.map((g) => (
                      <option key={g.goal_id} value={g.goal_id}>
                        {g.goal_name} · {g.deadline_date} · {money(g.target_amount, true)}
                      </option>
                    ))}
                  </select>
                )}
              </Field>
            </div>
            <div className={ui.actions}>
              <button type="submit" className={ui.primary} disabled={check.isPending}>
                {check.isPending ? "Checking…" : "Check this purchase"}
              </button>
            </div>
          </form>
        </Card>
      </Section>

      {run && <PurchaseResult run={run} classNames={classNames} />}
    </>
  );
}

function PurchaseResult({ run, classNames }: { run: PurchaseRun; classNames: string[] }) {
  const verdict = run.prediction.verdict;
  const tone = VERDICT_STYLE[verdict] ?? VERDICT_STYLE["Cautious Yes"];
  return (
    <Section title="Result">
      <StaleNotice stale={run.stale} what="check" />
      <div style={{ ...tone, borderRadius: 16, padding: "20px 24px", margin: "12px 0 16px" }} role="status">
        <div style={{ font: "700 12px var(--font-display)", textTransform: "uppercase", letterSpacing: "0.08em" }}>Purchase check</div>
        <div style={{ font: "800 30px var(--font-display)", margin: "4px 0" }}>{verdict}</div>
        <div style={{ fontWeight: 600 }}>
          {run.item_name} · {money(run.price)}
        </div>
      </div>
      <div className={ui.grid3}>
        <Metric label="Main estimate" value={verdict} />
        <Metric label="Estimate confidence" value={percent(run.prediction.confidence)} hint="From synthetic training examples, not real outcomes." />
        <Metric label="Your spending style" value={run.consumer_type} />
      </div>

      <div className={ui.grid2} style={{ marginTop: 16 }}>
        {[
          ["Main estimate", run.prediction.logistic_regression],
          ["Second opinion", run.prediction.knn],
        ].map(([label, model]) => {
          const m = model as PurchaseRun["prediction"]["knn"];
          return (
            <Card key={label as string} title={`${label}: ${m.predicted_class}`}>
              <DataTable rows={classNames.map((name) => ({ name, p: m.probabilities[name] ?? 0 }))} columns={[{ key: "name", label: "Verdict" }, { key: "p", label: "Model probability", format: "percent" }]} />
            </Card>
          );
        })}
      </div>

      {run.reasons && run.reasons.length > 0 && (
        <Card title="Why this result" className={ui.section}>
          <ul className={ui.list}>
            {run.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </Card>
      )}

      <Section title="Goal impact">
        {!run.goal || !run.goal_impact ? (
          <Notice>Select one of your saved goals during the next check to estimate the deadline impact.</Notice>
        ) : (
          <>
            <p style={{ marginBottom: 12 }}>
              <b>{run.goal.goal_name}</b> · target {money(run.goal.target_amount)} by {run.goal.deadline_date}
            </p>
            <div className={ui.grid2}>
              <Metric label="Extra time at current saving pace" value={run.goal_impact.extra_months === null ? "Saving pace not set" : `${run.goal_impact.extra_months} months`} />
              <Metric label="Extra monthly saving to offset purchase" value={money(run.goal_impact.extra_monthly_savings)} />
            </div>
            <p className={ui.tableNote}>Assumes the purchase amount would otherwise go toward this goal, over a {run.goal_impact.months_to_deadline}-month window at the goal's saved monthly limit.</p>
          </>
        )}
      </Section>

      {run.alternative && (
        <div style={{ marginTop: 16 }}>
          <Notice>
            <b>Alternative:</b> {run.alternative}
          </Notice>
        </div>
      )}

      {run.feature_table && (
        <Section title="Details used in this check">
          <details className={ui.details}>
            <summary>Show the {run.feature_table.length} model inputs</summary>
            <DataTable rows={run.feature_table} columns={[{ key: "input", label: "Input" }, { key: "value", label: "Value", render: (r) => number(Number(r.value), 3) }]} />
            {run.training_rows && <p className={ui.tableNote}>Training set: {run.training_rows.toLocaleString()} synthetic examples; holdout: {run.test_rows?.toLocaleString()}. No real purchase-outcome dataset is available.</p>}
          </details>
        </Section>
      )}
    </Section>
  );
}
