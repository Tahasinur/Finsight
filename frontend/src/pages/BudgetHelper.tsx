import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, errorText } from "../api/client";
import type { BudgetRun } from "../api/types";
import { DownloadPdf, Card, DataTable, ErrorState, Loading, Metric, Notice, NumberField, PageHeader, Section, StaleNotice, ui } from "../components/ui";
import { money, titleCase } from "../lib/format";

interface BudgetPage {
  defaults: Record<string, number>;
  keys: string[];
  latest_month: { month: string | null; spend: Record<string, number> };
  latest: BudgetRun | null;
}

const LABELS: Record<string, string> = {
  housing: "Minimum housing",
  food: "Food target",
  transportation: "Transportation target",
  health: "Health target",
  education: "Education target",
  debt_payment: "Minimum debt payment",
  emergency_reserve: "Emergency reserve target",
  discretionary: "Discretionary spending target",
  savings: "Savings target",
};
const BAR_COLORS = ["#1a4fd0", "#0e9384", "#dc8a1d", "#d4594c", "#6a58c9", "#4b8f29", "#163a8f", "#5fb3d4", "#b8860b"];

export function BudgetHelper() {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["budget"], queryFn: () => api.get<BudgetPage>("/plan/budget") });
  const [income, setIncome] = useState(0);
  const [targets, setTargets] = useState<Record<string, number>>({});
  useEffect(() => {
    if (query.data) {
      const { monthly_income, ...rest } = query.data.defaults;
      setIncome(monthly_income);
      setTargets(rest);
    }
  }, [query.data?.defaults]);

  const solve = useMutation({
    mutationFn: () => api.post<BudgetRun>("/plan/budget", { monthly_income: income, targets }),
    onSuccess: (run) => {
      client.setQueryData<BudgetPage>(["budget"], (old) => (old ? { ...old, latest: run } : old));
      client.invalidateQueries({ queryKey: ["ai-brief"] });
    },
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    solve.mutate();
  };

  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  const page = query.data;

  return (
    <>
      <PageHeader title="Budget Planner" caption="Find a monthly allocation that covers your minimums and your priorities." />
      <Notice>Enter your net spendable monthly income. Targets are prefilled from your latest transaction month; debt and reserve targets need your input if they aren't in the ledger.</Notice>

      <Section title="Your monthly targets">
        <Card>
          <form className={ui.form} onSubmit={submit}>
            {solve.isError && <Notice kind="error">{errorText(solve.error)}</Notice>}
            <div style={{ maxWidth: 320 }}>
              <NumberField label="Net monthly income" value={income} onChange={setIncome} />
            </div>
            <div className={ui.fieldRow}>
              {page.keys.map((key) => (
                <NumberField key={key} label={LABELS[key] ?? titleCase(key)} value={targets[key] ?? 0} onChange={(v) => setTargets((t) => ({ ...t, [key]: v }))} />
              ))}
            </div>
            <div className={ui.actions}>
              <button type="submit" className={ui.primary} disabled={solve.isPending}>
                {solve.isPending ? "Searching…" : "Calculate budget"}
              </button>
            </div>
          </form>
        </Card>
        {page.latest_month.month && (
          <details className={ui.details} style={{ marginTop: 12 }}>
            <summary>Spending by category in {page.latest_month.month}</summary>
            <DataTable rows={Object.entries(page.latest_month.spend).map(([category, amount]) => ({ category, amount }))} columns={[{ key: "category", label: "Category" }, { key: "amount", label: "Spent", format: "money" }]} />
          </details>
        )}
      </Section>

      {page.latest && <BudgetResultView run={page.latest} />}
    </>
  );
}

function BudgetResultView({ run }: { run: BudgetRun }) {
  const result = run.result;
  const rows = Object.entries(result.allocations).map(([key, amount]) => ({ category: titleCase(key), requested: run.targets[key] ?? 0, allocated: amount }));
  return (
    <Section title="Suggested plan" action={<DownloadPdf href="latest/budget.pdf" />}>
      <StaleNotice stale={run.stale} what="allocation search" />
      <p style={{ margin: "8px 0 12px" }}>
        <b>Plan status:</b> {result.feasible ? "A plan fits your limits" : "No plan fits these inputs"} <span className={ui.muted}>· {result.status}</span>
      </p>
      {!result.feasible ? (
        <Notice kind="error">{result.explanation}</Notice>
      ) : (
        <>
          <div className={ui.grid3}>
            <Metric label="Total allocation" value={money(result.total_allocation)} />
            <Metric label="Unallocated amount" value={money(result.remaining_amount)} />
            <Metric label="Suggested optional-spending limit" value={money(result.discretionary_cap)} />
          </div>
          <div className={ui.grid2} style={{ marginTop: 16 }}>
            <Card title="Suggested monthly amounts">
              <DataTable rows={rows} columns={[{ key: "category", label: "Category" }, { key: "requested", label: "Requested", format: "money" }, { key: "allocated", label: "Allocated", format: "money" }]} />
            </Card>
            <Card title="Allocation">
              <div style={{ height: 300 }} role="img" aria-label="Bar chart of the suggested allocation">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={rows} margin={{ left: 8, right: 8, top: 8, bottom: 40 }}>
                    <CartesianGrid vertical={false} stroke="var(--subtle)" />
                    <XAxis dataKey="category" interval={0} angle={-30} textAnchor="end" fontSize={11} tickLine={false} />
                    <YAxis tickFormatter={(v) => money(v, true)} fontSize={12} width={70} tickLine={false} axisLine={false} />
                    <Tooltip formatter={(v) => money(Number(v))} />
                    <Bar isAnimationActive={false} dataKey="allocated" name="Allocated" radius={[4, 4, 0, 0]}>
                      {rows.map((row, i) => (
                        <Cell key={row.category} fill={BAR_COLORS[i % BAR_COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>
          <Card title="Required minimums" className={ui.section}>
            <DataTable rows={Object.entries(result.constraints).map(([name, ok]) => ({ name, ok }))} columns={[{ key: "name", label: "Constraint" }, { key: "ok", label: "Satisfied", render: (r) => <span className={r.ok ? ui.badgeGood : ui.badgeBad}>{r.ok ? "Yes" : "No"}</span> }]} />
          </Card>
          <Section title="Why this plan">
            <p className={ui.muted}>
              The plan protects your housing and debt minimums first, stays within your income, then gives your emergency reserve and savings more room when not every request fits. Optional spending is encouraged to stay near {money(run.monthly_income * 0.2)}.
            </p>
          </Section>
        </>
      )}
      <div className={ui.grid2} style={{ marginTop: 16 }}>
        <Metric label="Plans checked" value={result.statistics.nodes_explored.toLocaleString()} />
        <Metric label="Plans that fit" value={result.statistics.feasible_solutions.toLocaleString()} />
      </div>
    </Section>
  );
}
