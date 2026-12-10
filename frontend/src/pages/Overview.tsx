import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import type { Overview as OverviewData, Period } from "../api/types";
import { Card, ErrorState, Loading, Metric, Notice, PageHeader, Segmented, ui } from "../components/ui";
import { money, parseDay, percent, relativeDay } from "../lib/format";
import styles from "./Overview.module.css";

const PERIOD_OPTIONS: { value: Period; label: string }[] = [
  { value: "Month", label: "Month" },
  { value: "30days", label: "30 days" },
  { value: "Year", label: "Year" },
];
const PERIOD_WORD: Record<Period, string> = { Month: "month", "30days": "30 days", Year: "year" };
const DONUT = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)", "var(--chart-4)", "var(--chart-5)"];

function change(current: number, previous: number, goodWhenUp: boolean, label: string): { text: string; tone?: "up" | "down" } {
  if (previous <= 0) return { text: current > 0 ? `Nothing recorded in the previous ${label}` : `No activity in this or the previous ${label}` };
  const delta = (current - previous) / previous;
  const up = delta >= 0;
  return { text: `${up ? "▲" : "▼"} ${Math.abs(delta * 100).toFixed(1)}% vs previous ${label}`, tone: up === goodWhenUp ? "up" : "down" };
}

function eyebrow(data: OverviewData): string {
  const today = parseDay(data.today);
  if (data.period === "30days") return `Last 30 days · ${today.toLocaleDateString("en-GB", { day: "2-digit", month: "long", year: "numeric" })}`;
  if (data.period === "Year") return `Year to date · ${today.getFullYear()}`;
  return today.toLocaleDateString("en-GB", { weekday: "long", day: "2-digit", month: "long" });
}

export function Overview() {
  const [params, setParams] = useSearchParams();
  const requested = params.get("period") as Period | null;
  const period = requested && PERIOD_OPTIONS.some((o) => o.value === requested) ? requested : null;
  const query = useQuery({
    queryKey: ["overview", period ?? "default"],
    queryFn: () => api.get<OverviewData>(`/overview${period ? `?period=${period}` : ""}`),
    placeholderData: (previous) => previous,
  });

  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  const data = query.data;
  const word = PERIOD_WORD[data.period];
  const incomeChange = change(data.income, data.previous.income, true, word);
  const spendChange = change(data.expenses, data.previous.expenses, false, word);
  const savingsHint =
    data.savings_rate === null
      ? "No income recorded in this period"
      : data.previous.savings_rate === null
        ? `No income in the previous ${word}`
        : `${data.savings_rate >= data.previous.savings_rate ? "▲" : "▼"} ${Math.abs((data.savings_rate - data.previous.savings_rate) * 100).toFixed(1)} pts vs previous ${word}`;
  const totalSpent = data.spending.reduce((sum, item) => sum + item.amount, 0);

  return (
    <>
      <PageHeader
        eyebrow={eyebrow(data)}
        title="Overview"
        caption={`Income, spending and balance ${data.period === "Year" ? `for ${parseDay(data.today).getFullYear()}` : data.period === "30days" ? "over the last 30 days" : "for this month"}.`}
        actions={
          <>
            <Segmented label="Period" options={PERIOD_OPTIONS} value={data.period} onChange={(value) => setParams({ period: value }, { replace: true })} />
            <Link to="/transactions?add=1" className={ui.primary}>
              + Add transaction
            </Link>
          </>
        }
      />

      {data.ledger_rows === 0 && (
        <Notice>
          Your ledger is empty. <Link to="/transactions">Add or import transactions</Link>, or load the example data from <Link to="/settings">Settings</Link>.
        </Notice>
      )}
      {data.ledger_rows > 0 && data.period_rows === 0 && (
        <Notice kind="warning">No transactions fall in this period. Your latest transaction is from {data.latest_transaction ? parseDay(data.latest_transaction).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }) : "an earlier date"}. Switch to Year to see earlier activity.</Notice>
      )}

      <div className={ui.grid4} style={{ marginTop: 16 }}>
        <div className={styles.hero}>
          <div className={styles.heroLabel}>Balance</div>
          <div className={styles.heroValue}>{money(data.balance)}</div>
          <div className={styles.heroHint}>Starting balance {money(data.initial_balance, true)} plus all recorded flows</div>
        </div>
        <Metric label={`Income · ${word}`} value={money(data.income)} hint={incomeChange.text} tone={incomeChange.tone} />
        <Metric label={`Spending · ${word}`} value={money(data.expenses)} hint={spendChange.text} tone={spendChange.tone} />
        <Metric label="Savings rate" value={percent(data.savings_rate)} hint={savingsHint} tone={data.savings_rate !== null && data.previous.savings_rate !== null ? (data.savings_rate >= data.previous.savings_rate ? "up" : "down") : undefined} />
      </div>

      <div className={styles.layout}>
        <div className={styles.stackCol}>
          <Card title="Cash flow" subtitle={data.cash_flow.kind === "monthly" ? "Income and spending by month" : "Running totals across the period"}>
            {data.period_rows === 0 ? (
              <p className={ui.muted}>No income or spending recorded in this period.</p>
            ) : (
            <div className={styles.chart} role="img" aria-label="Cash flow chart">
              <ResponsiveContainer width="100%" height="100%">
                {data.cash_flow.kind === "monthly" ? (
                  <BarChart data={data.cash_flow.points} margin={{ left: 8, right: 8, top: 8 }}>
                    <CartesianGrid vertical={false} stroke="var(--subtle)" />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={12} />
                    <YAxis tickFormatter={(v) => money(v, true)} tickLine={false} axisLine={false} fontSize={12} width={72} />
                    <Tooltip formatter={(v) => money(Number(v))} />
                    <Legend verticalAlign="top" height={28} iconType="circle" />
                    <Bar isAnimationActive={false} dataKey="income" name="Income" fill="var(--chart-1)" radius={[4, 4, 0, 0]} />
                    <Bar isAnimationActive={false} dataKey="spending" name="Spending" fill="var(--chart-spend)" radius={[4, 4, 0, 0]} />
                  </BarChart>
                ) : (
                  <AreaChart data={data.cash_flow.points} margin={{ left: 8, right: 8, top: 8 }}>
                    <defs>
                      <linearGradient id="incomeFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="var(--chart-1)" stopOpacity={0.25} />
                        <stop offset="100%" stopColor="var(--chart-1)" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid vertical={false} stroke="var(--subtle)" />
                    <XAxis dataKey="label" tickFormatter={(v: string) => parseDay(v).toLocaleDateString("en-GB", { day: "2-digit", month: "short" })} tickLine={false} axisLine={false} fontSize={12} minTickGap={24} />
                    <YAxis tickFormatter={(v) => money(v, true)} tickLine={false} axisLine={false} fontSize={12} width={72} />
                    <Tooltip formatter={(v) => money(Number(v))} labelFormatter={(v) => parseDay(String(v)).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" })} />
                    <Legend verticalAlign="top" height={28} iconType="circle" />
                    <Area isAnimationActive={false} type="monotone" dataKey="income" name="Income (running total)" stroke="var(--chart-1)" strokeWidth={2.5} fill="url(#incomeFill)" />
                    <Area isAnimationActive={false} type="monotone" dataKey="spending" name="Spending (running total)" stroke="var(--chart-spend)" strokeWidth={2} strokeDasharray="5 4" fill="transparent" />
                  </AreaChart>
                )}
              </ResponsiveContainer>
            </div>
            )}
          </Card>

          <Card title="Recent transactions" action={<Link to="/transactions" className={ui.ghost}>View all</Link>}>
            {data.recent.length === 0 ? (
              <p className={ui.muted}>No transactions yet.</p>
            ) : (
              <ul className={styles.rows}>
                {data.recent.map((tx) => {
                  const name = tx.description || tx.category || "Transaction";
                  const income = tx.type === "income";
                  return (
                    <li key={tx.transaction_id} className={styles.row}>
                      <span className={styles.initial} aria-hidden="true">{name[0]?.toUpperCase()}</span>
                      <div className={styles.rowText}>
                        <div className={styles.rowName}>{name}</div>
                        <div className={styles.rowMeta}>
                          {tx.category ?? "Uncategorized"} · {tx.date ? relativeDay(tx.date, data.today) : "Date needed"}
                        </div>
                      </div>
                      <span className={income ? styles.amountIn : styles.amountOut}>
                        {income ? "+" : "−"}
                        {money(tx.amount)}
                      </span>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
        </div>

        <div className={styles.stackCol}>
          <Card title="Spending by category" subtitle={`This ${word}`}>
            {data.spending.length === 0 ? (
              <p className={ui.muted}>No spending recorded in this period.</p>
            ) : (
              <>
                <div className={styles.donutWrap}>
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie isAnimationActive={false} data={data.spending} dataKey="amount" nameKey="category" innerRadius="68%" outerRadius="95%" paddingAngle={1.5} stroke="none">
                        {data.spending.map((item, index) => (
                          <Cell key={item.category} fill={DONUT[index % DONUT.length]} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(v) => money(Number(v))} />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className={styles.donutCenter}>
                    <div className={styles.donutTotal}>{money(totalSpent, true)}</div>
                    <div className={ui.muted}>Total spent</div>
                  </div>
                </div>
                <ul className={styles.legend}>
                  {data.spending.map((item, index) => (
                    <li key={item.category} className={styles.legendItem}>
                      <span className={styles.swatch} style={{ background: DONUT[index % DONUT.length] }} />
                      <span className={styles.legendName}>{item.category}</span>
                      <span className={styles.legendAmount}>{money(item.amount, true)}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </Card>

          <Card title="Goals" action={<Link to="/goals" className={ui.ghost}>Plan a goal</Link>}>
            {data.goals.length === 0 ? (
              <p className={ui.muted}>No active goals yet. Plan one on the Goals page to track it here.</p>
            ) : (
              data.goals.map((goal) => {
                const pct = goal.target_amount > 0 ? Math.round((goal.current_savings / goal.target_amount) * 100) : 0;
                return (
                  <div key={goal.goal_id} className={styles.goal}>
                    <div className={styles.goalHead}>
                      <div>
                        <div className={styles.rowName}>{goal.goal_name}</div>
                        <div className={styles.rowMeta}>
                          {money(goal.current_savings, true)} of {money(goal.target_amount, true)} · by {parseDay(goal.deadline_date).toLocaleDateString("en-GB", { month: "short", year: "numeric" })}
                        </div>
                      </div>
                      <span className={styles.goalPercent}>{pct}%</span>
                    </div>
                    <div className={styles.track} role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label={`${goal.goal_name} progress`}>
                      <div className={styles.fill} style={{ width: `${Math.min(100, Math.max(0, pct))}%` }} />
                    </div>
                  </div>
                );
              })
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
