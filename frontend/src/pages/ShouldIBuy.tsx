import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api/client";
import type { Goal, PurchaseRun, RiskResult } from "../api/types";
import { DownloadPdf, Card, ErrorState, Field, Loading, Metric, Notice, NumberField, PageHeader, Section, StaleNotice, ui } from "../components/ui";
import { money, percent } from "../lib/format";
import styles from "./Models.module.css";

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
  risk: RiskResult | null;
  latest: PurchaseRun | null;
}

const VERDICT_CLASS: Record<string, string> = { "Strong Yes": styles.good, "Cautious Yes": styles.caution, "Better Wait": styles.warn, No: styles.bad };
const CHECK_BADGE: Record<string, [string, string]> = { pass: [ui.badgeGood, "Pass"], warn: [ui.badgeWarn, "Watch"], fail: [ui.badgeBad, "Fail"], unknown: [ui.badge, "Not set"] };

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
  const { context, risk } = query.data;
  const run = query.data.latest;
  const set = <K extends keyof typeof form>(key: K, value: (typeof form)[K]) => setForm((f) => ({ ...f, [key]: value }));

  return (
    <>
      <PageHeader title="Purchase Check" caption="Test a purchase against your balance, spending and risk score. Every check is shown." />
      {!risk && (
        <Notice>
          Add your card history on the <Link to="/risk">Risk Score</Link> page to include repayment risk in the check.
        </Notice>
      )}

      <div className={ui.grid4} style={{ marginTop: 16 }}>
        <Metric label="Recorded monthly income" value={money(context.monthly_income)} />
        <Metric label="Recorded monthly spending" value={money(context.monthly_expenses)} />
        <Metric label="Recorded savings rate" value={percent(context.savings_rate)} />
        <Metric label="Your Risk Score" value={risk ? percent(risk.probability, 0) : "Not set"} hint={risk ? `${risk.band} risk of a missed card payment` : "From the Risk score page"} />
      </div>

      <Section title="Check a purchase">
        <Card>
          <form className={ui.form} onSubmit={submit}>
            {check.isError && <Notice kind="error">{errorText(check.error)}</Notice>}
            <div className={ui.fieldRow}>
              <Field label="Item">{(id) => <input id={id} className={ui.input} maxLength={100} value={form.item_name} onChange={(e) => set("item_name", e.target.value)} />}</Field>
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

      {run && <PurchaseResult run={run} />}
    </>
  );
}

function PurchaseResult({ run }: { run: PurchaseRun }) {
  const verdict = run.prediction.verdict;
  return (
    <Section title="Result" action={<DownloadPdf href="latest/purchase.pdf" />}>
      <StaleNotice stale={run.stale} what="check" />
      <div className={`${styles.verdict} ${VERDICT_CLASS[verdict] ?? styles.caution}`} style={{ margin: "12px 0 16px" }} role="status">
        <div className={styles.verdictLabel}>Purchase check</div>
        <div className={styles.verdictValue}>{verdict}</div>
        <div style={{ fontWeight: 600 }}>
          {run.item_name} · {money(run.price)}
        </div>
      </div>

      <Card title="How this was decided" subtitle="Any failed check means wait; a price above your balance, or three failures, means no.">
        <ul className={styles.checks}>
          {run.checks.map((check) => {
            const [badge, label] = CHECK_BADGE[check.status] ?? CHECK_BADGE.unknown;
            return (
              <li key={check.check} className={styles.check}>
                <span className={badge}>{label}</span>
                <div>
                  <b>{check.check}</b>
                  <div className={ui.muted}>{check.detail}</div>
                </div>
              </li>
            );
          })}
        </ul>
      </Card>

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

      <p className={ui.tableNote}>Educational guidance, not financial advice. No bank is connected; the balance is the one you entered.</p>
    </Section>
  );
}
