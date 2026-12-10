import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api/client";
import type { RuleRow, RulesRun, Thresholds } from "../api/types";
import { DownloadPdf, Card, DataTable, ErrorState, Loading, Notice, NumberField, PageHeader, Section, StaleNotice, ui } from "../components/ui";
import { money, percent } from "../lib/format";

interface RulesPage {
  context: { month: string | null; metrics: Record<string, number>; debt_payment: number };
  thresholds: Thresholds;
  percent_rules: string[];
  latest: RulesRun | null;
}

const RESULT_BADGE: Record<string, string> = { Triggered: ui.badgeWarn, Passed: ui.badgeGood };

export function MoneyRules() {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["rules"], queryFn: () => api.get<RulesPage>("/plan/rules") });
  const [inputs, setInputs] = useState({ reserve_current: 0, reserve_target: 0, debt_payment: 0 });
  useEffect(() => {
    if (query.data) setInputs((i) => ({ ...i, debt_payment: query.data.context.debt_payment }));
  }, [query.data?.context.debt_payment]);

  const evaluate = useMutation({
    mutationFn: () => api.post<RulesRun>("/plan/rules", inputs),
    onSuccess: (run) => {
      client.setQueryData<RulesPage>(["rules"], (old) => (old ? { ...old, latest: run } : old));
      client.invalidateQueries({ queryKey: ["ai-brief"] });
    },
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    evaluate.mutate();
  };

  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  const page = query.data;
  const display = (rule: RuleRow, value: number | null) => (value === null ? "N/A" : page.percent_rules.includes(rule.rule_id) ? percent(value) : money(value));

  return (
    <>
      <PageHeader title="Financial Rules" caption="Check your figures against common financial thresholds." />
      {page.context.month ? (
        <p className={ui.muted} style={{ marginBottom: 12 }}>
          Rules use your {page.context.month} figures. Thresholds can be tuned in <Link to="/settings">Settings</Link>.
        </p>
      ) : (
        <Notice kind="warning">No dated transactions yet, so ledger-based rules will be marked not evaluated.</Notice>
      )}

      <Card title="Your reserve and debt">
        <form className={ui.form} onSubmit={submit}>
          {evaluate.isError && <Notice kind="error">{errorText(evaluate.error)}</Notice>}
          <div className={ui.fieldRow}>
            <NumberField label="Current emergency reserve" value={inputs.reserve_current} onChange={(v) => setInputs((i) => ({ ...i, reserve_current: v }))} hint="Not inferred from transactions; enter what you have set aside." />
            <NumberField label="Emergency reserve target" value={inputs.reserve_target} onChange={(v) => setInputs((i) => ({ ...i, reserve_target: v }))} />
            <NumberField label="Monthly debt payment" value={inputs.debt_payment} onChange={(v) => setInputs((i) => ({ ...i, debt_payment: v }))} hint="Prefilled from expenses described as 'debt payment'. Check it." />
          </div>
          <div className={ui.actions}>
            <button type="submit" className={ui.primary} disabled={evaluate.isPending}>
              {evaluate.isPending ? "Checking…" : "Evaluate rules"}
            </button>
          </div>
        </form>
      </Card>

      {page.latest && (
        <Section title="Rule results" action={<DownloadPdf href="latest/rules.pdf" />}>
          <StaleNotice stale={page.latest.stale} what="rule check" />
          <DataTable
            rows={page.latest.rules as unknown as (RuleRow & Record<string, unknown>)[]}
            columns={[
              { key: "rule_id", label: "Rule" },
              { key: "condition", label: "Condition" },
              { key: "current_value", label: "Current", render: (r) => display(r, r.current_value) },
              { key: "threshold", label: "Threshold", render: (r) => display(r, r.threshold) },
              { key: "result", label: "Result", render: (r) => <span className={RESULT_BADGE[r.result] ?? ui.badge}>{r.result}</span> },
              { key: "priority", label: "Priority" },
            ]}
          />
          <div className={ui.stack} style={{ marginTop: 16 }}>
            {page.latest.rules.map((rule) => (
              <details key={rule.rule_id} className={ui.details}>
                <summary>
                  {rule.rule_id} · {rule.result} · {rule.priority} priority
                </summary>
                <p>
                  <b>Condition:</b> {rule.condition}
                </p>
                <p>
                  <b>Recommendation:</b> {rule.recommendation}
                </p>
                <p className={ui.tableNote}>{rule.details}</p>
              </details>
            ))}
          </div>
        </Section>
      )}
    </>
  );
}
