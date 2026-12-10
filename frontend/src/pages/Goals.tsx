import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, errorText } from "../api/client";
import type { Goal, GoalRun } from "../api/types";
import { DownloadPdf, Card, DataTable, ErrorState, Field, Loading, Metric, Notice, NumberField, PageHeader, Section, StaleNotice, ui } from "../components/ui";
import { money, monthLabel, todayIso } from "../lib/format";

interface GoalsPage {
  baseline: number;
  goals: Goal[];
  latest: GoalRun | null;
}

function inSixMonths(): string {
  const d = new Date();
  d.setDate(d.getDate() + 180);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function Goals() {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["goals"], queryFn: () => api.get<GoalsPage>("/plan/goals") });
  const [form, setForm] = useState({ goal_name: "", target_amount: 0, current_savings: 0, max_monthly_saving: -1, deadline: inSixMonths() });
  const [limitLifestyle, setLimitLifestyle] = useState(false);
  const [lifestyleCut, setLifestyleCut] = useState(0);

  const plan = useMutation({
    mutationFn: (maxMonthly: number) => api.post<GoalRun>("/plan/goals", { ...form, max_monthly_saving: maxMonthly, lifestyle_cut: limitLifestyle ? lifestyleCut : null }),
    onSuccess: () => client.invalidateQueries(),
  });
  const archive = useMutation({ mutationFn: (id: string) => api.del(`/plan/goals/${id}`), onSuccess: () => client.invalidateQueries() });

  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  const page = query.data;
  const maxMonthly = form.max_monthly_saving < 0 ? page.baseline : form.max_monthly_saving;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    plan.mutate(maxMonthly);
  };
  const set = <K extends keyof typeof form>(key: K, value: (typeof form)[K]) => setForm((f) => ({ ...f, [key]: value }));

  return (
    <>
      <PageHeader title="Goals" caption="Plan the monthly savings needed to reach a goal by your target date." />
      <p className={ui.muted} style={{ marginBottom: 12 }}>
        Your latest month left {money(page.baseline)} after spending. Current goal savings must be entered by you.
      </p>

      <Card title="Plan a goal">
        <form className={ui.form} onSubmit={submit}>
          {plan.isError && <Notice kind="error">{errorText(plan.error)}</Notice>}
          <Field label="Goal name">{(id) => <input id={id} className={ui.input} maxLength={100} value={form.goal_name} onChange={(e) => set("goal_name", e.target.value)} />}</Field>
          <div className={ui.fieldRow}>
            <NumberField label="Target price" value={form.target_amount} onChange={(v) => set("target_amount", v)} />
            <NumberField label="Current savings" value={form.current_savings} onChange={(v) => set("current_savings", v)} />
            <NumberField label="Maximum monthly saving" value={maxMonthly} onChange={(v) => set("max_monthly_saving", v)} />
            <Field label="Target deadline">{(id) => <input id={id} className={ui.input} type="date" min={todayIso()} value={form.deadline} onChange={(e) => set("deadline", e.target.value)} />}</Field>
          </div>
          <label className={ui.checkbox}>
            <input type="checkbox" checked={limitLifestyle} onChange={(e) => setLimitLifestyle(e.target.checked)} />
            Cap how much extra I cut from monthly spending
          </label>
          {limitLifestyle && (
            <div style={{ maxWidth: 320 }}>
              <NumberField label="Maximum extra lifestyle cut per month" value={lifestyleCut} onChange={setLifestyleCut} />
            </div>
          )}
          <div className={ui.actions}>
            <button type="submit" className={ui.primary} disabled={plan.isPending}>
              {plan.isPending ? "Finding a route…" : "Create plan"}
            </button>
          </div>
        </form>
      </Card>

      <Section title="Your active goals">
        {archive.isError && <Notice kind="error">{errorText(archive.error)}</Notice>}
        <DataTable
          rows={page.goals as unknown as (Goal & Record<string, unknown>)[]}
          empty="No active goals yet."
          columns={[
            { key: "goal_name", label: "Goal" },
            { key: "target_amount", label: "Target", format: "money" },
            { key: "current_savings", label: "Saved", format: "money" },
            { key: "monthly_saving_limit", label: "Monthly limit", format: "money" },
            { key: "deadline_date", label: "Deadline", format: "date" },
            {
              key: "archive",
              label: "",
              render: (g) => (
                <button type="button" className={`${ui.ghost} ${ui.small}`} onClick={() => window.confirm(`Archive the goal "${g.goal_name}"? It will no longer show on the Overview.`) && archive.mutate(g.goal_id)}>
                  Archive
                </button>
              ),
            },
          ]}
        />
      </Section>

      {page.latest && <GoalRoute run={page.latest} />}
    </>
  );
}

function GoalRoute({ run }: { run: GoalRun }) {
  const result = run.result;
  return (
    <Section title={`Roadmap · ${result.goal_name}`} action={<DownloadPdf href="latest/goals.pdf" />}>
      <StaleNotice stale={run.stale} what="goal route" />
      <p style={{ margin: "8px 0 12px" }}>
        <b>Route status:</b> {result.feasible ? "A route fits your saving limit" : "No route fits these inputs"}
      </p>
      {!result.feasible ? (
        <Notice kind="error">{result.explanation}</Notice>
      ) : (
        <>
          {run.reaches_after_deadline && <Notice kind="warning">This route reaches the goal after your deadline of {run.deadline}.</Notice>}
          <div className={ui.grid4} style={{ marginTop: 12 }}>
            <Metric label="Months to goal" value={result.path_length} />
            <Metric label="Goal reached" value={monthLabel(result.goal_month)} />
            <Metric label="Lifestyle adjustment" value={result.final_cost?.toFixed(2) ?? "—"} />
            <Metric label="Monthly options checked" value={result.nodes_explored.toLocaleString()} />
          </div>
          <div className={ui.grid2} style={{ marginTop: 16 }}>
            <Card title="Savings over time">
              <div style={{ height: 280 }} role="img" aria-label="Line chart of cumulative savings toward the target">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={result.selected_path} margin={{ left: 8, right: 12, top: 8 }}>
                    <CartesianGrid vertical={false} stroke="var(--subtle)" />
                    <XAxis dataKey="month" tickFormatter={(v) => monthLabel(String(v))} fontSize={12} tickLine={false} />
                    <YAxis tickFormatter={(v) => money(v, true)} fontSize={12} width={70} tickLine={false} axisLine={false} />
                    <Tooltip formatter={(v) => money(Number(v))} labelFormatter={(v) => monthLabel(String(v))} />
                    <ReferenceLine y={result.target_amount} stroke="var(--chart-3)" strokeDasharray="6 4" label={{ value: "Target", position: "insideTopRight", fontSize: 12 }} />
                    <Line isAnimationActive={false} type="monotone" dataKey="savings" name="Cumulative savings" stroke="var(--chart-1)" strokeWidth={2.5} dot={{ r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <Card title="Monthly path">
              <DataTable
                scroll
                rows={result.selected_path as unknown as Record<string, unknown>[]}
                columns={[
                  { key: "month", label: "Month", format: "month" },
                  { key: "monthly_saving", label: "Saving", format: "money" },
                  { key: "savings", label: "Cumulative", format: "money" },
                  { key: "remaining_target", label: "Remaining", format: "money" },
                ]}
              />
            </Card>
          </div>
          <Section title="Why this route">
            <p className={ui.muted}>The route reaches your goal using the monthly contributions shown. It favours steady saving and adds a small adjustment cost when a month goes beyond your usual surplus.</p>
          </Section>
        </>
      )}
      {run.saved_goal_id && <p className={ui.tableNote}>This goal is saved to your account and appears on the Overview and in the purchase check.</p>}
    </Section>
  );
}
