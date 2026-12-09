import { useQuery } from "@tanstack/react-query";
import type { CSSProperties, ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ComposedChart, Line, ReferenceDot, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import type { Overview as OverviewData, Period } from "../api/types";
import { Icon } from "../components/Icon";
import { ErrorState, Loading, Notice, PageHeader, Segmented, ui } from "../components/ui";
import { money, parseDay, percent, relativeDay } from "../lib/format";
import styles from "./Overview.module.css";

const PERIOD_OPTIONS: { value: Period; label: string }[] = [
  { value: "Month", label: "Month" },
  { value: "30days", label: "30 days" },
  { value: "Year", label: "Year" },
];
const PERIOD_WORD: Record<Period, string> = { Month: "month", "30days": "30 days", Year: "year" };
const FALLBACK_WORD: Record<Period, string> = { Month: "this month", "30days": "in the last 30 days", Year: "this year" };
const SHOWING_WORD: Record<Period, string> = { Month: "this month", "30days": "the last 30 days", Year: "the year to date" };
const CATEGORY_COLORS = ["var(--green)", "var(--blue)", "var(--pink)", "var(--orange)", "var(--violet)"];

const DAY_MS = 86_400_000;
const daysBetween = (start: string, end: string) => Math.round((parseDay(end).getTime() - parseDay(start).getTime()) / DAY_MS) + 1;

function compact(value: number): string {
  const abs = Math.abs(value);
  if (abs >= 1000) return `${value < 0 ? "−" : ""}$${(abs / 1000).toFixed(abs >= 10_000 ? 0 : 1).replace(/\.0$/, "")}k`;
  return `${value < 0 ? "−" : ""}$${Math.round(abs)}`;
}

function signedMoney(value: number, whole = true): string {
  return `${value >= 0 ? "+" : "−"}${money(Math.abs(value), whole)}`;
}

function eyebrow(data: OverviewData): string {
  const today = parseDay(data.today);
  if (data.period === "30days") return `Last 30 days · ${today.toLocaleDateString("en-GB", { day: "2-digit", month: "long", year: "numeric" })}`;
  if (data.period === "Year") return `Year to date · ${today.getFullYear()}`;
  return today.toLocaleDateString("en-GB", { weekday: "long", day: "2-digit", month: "long" });
}

/** Relative change as a delta pill, or a plain note when there is nothing to compare against. */
function Delta({ current, previous, goodWhenUp = true }: { current: number; previous: number; goodWhenUp?: boolean }) {
  if (previous <= 0) return <span className={styles.note}>No earlier data</span>;
  const change = (current - previous) / previous;
  const up = change >= 0;
  return (
    <span className={`${ui.delta} ${up ? ui.deltaUp : ui.deltaDown} ${up === goodWhenUp ? ui.deltaGood : ui.deltaBad}`}>
      {Math.abs(change * 100).toFixed(1)}%
    </span>
  );
}

/** Diagonal hatch fills for chart marks (the reference's striped bars). */
function HatchDefs() {
  const hatch = (id: string, color: string) => (
    <pattern id={id} width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(40)">
      <rect width="7" height="7" fill={color} />
      <line x1="0" y1="0" x2="0" y2="7" stroke="rgb(255 255 255 / 0.55)" strokeWidth="2.4" />
    </pattern>
  );
  return (
    <defs>
      {hatch("hatch-income", "#16a34a")}
      {hatch("hatch-spend", "#e8388a")}
      <pattern id="stripes-pink" width="6" height="6" patternUnits="userSpaceOnUse">
        <rect width="6" height="6" fill="rgb(232 56 138 / 0.06)" />
        <line x1="1" y1="0" x2="1" y2="6" stroke="rgb(232 56 138 / 0.22)" strokeWidth="1.4" />
      </pattern>
      <linearGradient id="fade-income" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor="#16a34a" stopOpacity={0.22} />
        <stop offset="100%" stopColor="#16a34a" stopOpacity={0} />
      </linearGradient>
    </defs>
  );
}

type TipEntry = { name?: string | number; value?: unknown; color?: string; dataKey?: unknown };

/** Floating pill tooltip: "Sep · Income $5,120 | Spending $2,064". */
function ChipTooltip({ active, payload, label, formatLabel }: { active?: boolean; payload?: TipEntry[]; label?: string | number; formatLabel?: (label: string) => string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className={styles.tip}>
      <strong>{formatLabel ? formatLabel(String(label)) : label}</strong>
      {payload.map((entry) => (
        <span key={String(entry.dataKey)}>
          <span className={styles.tipSep}>|</span>
          {entry.name}: <strong>{money(Number(entry.value), true)}</strong>
        </span>
      ))}
    </div>
  );
}

function Stat({ label, value, swatch, dim, children }: { label: string; value: string; swatch?: string; dim?: boolean; children?: ReactNode }) {
  return (
    <div className={`${styles.stat} ${dim ? styles.statDim : ""}`}>
      <div className={styles.statLabel}>
        {swatch && <span className={styles.statSwatch} style={{ "--bar": swatch } as CSSProperties} />}
        {label}
      </div>
      <div className={styles.statValue}>{value}</div>
      {children && <div className={styles.statHint}>{children}</div>}
    </div>
  );
}

function CashFlowChart({ data }: { data: OverviewData }) {
  if (data.period_rows === 0) return <p className={styles.chartEmpty}>No income or spending recorded in this period.</p>;
  if (data.cash_flow.kind === "monthly") {
    // Start at the first month with activity so bars are not crowded into one corner of an empty year.
    const points = data.cash_flow.points;
    const first = points.findIndex((p) => p.income > 0 || p.spending > 0);
    const shown = points.slice(Math.max(0, first));
    return (
      <div className={styles.chart} role="img" aria-label="Income and spending by month">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={shown} margin={{ left: 0, right: 0, top: 12 }} barCategoryGap="22%" barGap={6}>
            <HatchDefs />
            <CartesianGrid vertical={false} stroke="var(--line)" />
            <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={12.5} tick={{ fill: "var(--muted)" }} />
            <YAxis tickFormatter={compact} tickLine={false} axisLine={false} fontSize={12.5} tick={{ fill: "var(--muted)" }} width={52} />
            <Tooltip cursor={{ fill: "rgb(37 99 235 / 0.06)", radius: 12 }} content={<ChipTooltip />} />
            <Bar dataKey="income" name="Income" fill="url(#hatch-income)" radius={[8, 8, 2, 2]} maxBarSize={56} />
            <Bar dataKey="spending" name="Spending" fill="url(#hatch-spend)" radius={[8, 8, 2, 2]} maxBarSize={56} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    );
  }
  const dayLabel = (v: string) => parseDay(v).toLocaleDateString("en-GB", { day: "2-digit", month: "short" });
  return (
    <div className={styles.chart} role="img" aria-label="Running totals of income and spending">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data.cash_flow.points} margin={{ left: 0, right: 4, top: 12 }}>
          <HatchDefs />
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis dataKey="label" tickFormatter={dayLabel} tickLine={false} axisLine={false} fontSize={12.5} tick={{ fill: "var(--muted)" }} minTickGap={28} />
          <YAxis tickFormatter={compact} tickLine={false} axisLine={false} fontSize={12.5} tick={{ fill: "var(--muted)" }} width={52} />
          <Tooltip cursor={{ stroke: "var(--faint)", strokeDasharray: "3 3" }} content={<ChipTooltip formatLabel={dayLabel} />} />
          <Area type="monotone" dataKey="income" name="Income" stroke="var(--green)" strokeWidth={2.5} fill="url(#fade-income)" />
          <Area type="monotone" dataKey="spending" name="Spending" stroke="var(--pink)" strokeWidth={2.5} strokeDasharray="6 4" fill="transparent" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function SavingsTrend({ trend }: { trend: OverviewData["trend"] }) {
  const points = trend.map((m) => ({
    label: parseDay(m.month).toLocaleDateString("en-GB", { month: "short" }),
    rate: m.savings_rate === null ? null : Math.round(m.savings_rate * 1000) / 10,
  }));
  const valued = points.filter((p) => p.rate !== null) as { label: string; rate: number }[];
  if (valued.length === 0) return <p className={styles.chartEmpty}>Record income to see how much of it you keep each month.</p>;
  const best = valued.reduce((a, b) => (b.rate > a.rate ? b : a));
  const min = Math.min(0, ...valued.map((p) => p.rate));
  return (
    <div className={styles.trendChart} role="img" aria-label={`Savings rate by month, highest ${best.rate}% in ${best.label}`}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={points} margin={{ left: 6, right: 10, top: 44, bottom: 0 }}>
          <HatchDefs />
          <XAxis dataKey="label" tickLine={false} axisLine={{ stroke: "var(--line)" }} fontSize={12.5} tick={{ fill: "var(--muted)" }} />
          <YAxis hide domain={[min, (max: number) => Math.max(10, max * 1.1)]} />
          <Tooltip
            cursor={false}
            content={({ active, payload, label }) =>
              active && payload?.length && payload[0].value !== null && payload[0].value !== undefined ? (
                <div className={styles.tip}>
                  <strong>{label}</strong>
                  <span className={styles.tipSep}>|</span>Kept <strong>{String(payload[0].value)}%</strong>
                </div>
              ) : null
            }
          />
          <Area type="stepAfter" dataKey="rate" stroke="none" fill="url(#stripes-pink)" isAnimationActive={false} />
          <Line type="stepAfter" dataKey="rate" stroke="var(--pink)" strokeWidth={2.75} dot={false} activeDot={{ r: 4, fill: "var(--pink)", stroke: "var(--surface-raised)", strokeWidth: 2 }} connectNulls />
          <ReferenceDot
            x={best.label}
            y={best.rate}
            r={4.5}
            fill="var(--pink)"
            stroke="var(--surface-raised)"
            strokeWidth={2}
            label={({ viewBox }: { viewBox?: { x?: number; y?: number } }) => {
              const x = viewBox?.x ?? 0;
              const y = viewBox?.y ?? 0;
              const text = `${Math.round(best.rate)}%`;
              const w = text.length * 8.5 + 22;
              return (
                <g transform={`translate(${x - w / 2}, ${y - 40})`}>
                  <rect width={w} height={26} rx={13} fill="var(--surface-raised)" stroke="var(--line-soft)" filter="drop-shadow(0 4px 8px rgb(0 0 0 / 0.12))" />
                  <text x={w / 2} y={17.5} textAnchor="middle" fontSize={13} fontWeight={600} fill="var(--ink)">
                    {text}
                  </text>
                </g>
              );
            }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Dot-matrix columns per weekday; the busiest day is drawn solid. */
function DotMatrix({ values, tone, label }: { values: { day: string; value: number }[]; tone: "green" | "blue"; label: string }) {
  const max = Math.max(...values.map((v) => v.value), 0);
  const peak = max > 0 ? values.findIndex((v) => v.value === max) : -1;
  return (
    <div className={`${styles.dots} ${tone === "blue" ? styles.dotsBlue : ""}`} role="img" aria-label={label}>
      {values.map((v, i) => {
        const rows = v.value > 0 ? Math.max(1, Math.round((v.value / max) * 5)) : 1;
        return (
          <div key={v.day} className={`${styles.dotCol} ${i === peak ? styles.dotPeak : ""} ${v.value === 0 ? styles.dotEmpty : ""}`} title={v.day}>
            {Array.from({ length: rows * 2 }, (_, k) => (
              <span key={k} />
            ))}
          </div>
        );
      })}
    </div>
  );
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
  const totalSpent = data.spending.reduce((sum, item) => sum + item.amount, 0);
  const net = data.income - data.expenses;
  const days = daysBetween(data.start, data.end);
  const previousDays = daysBetween(data.previous_start, data.previous_end);
  const perDay = data.expenses / days;
  const previousPerDay = data.previous.expenses / previousDays;
  const busiest = data.weekday.reduce((a, b) => (b.count > a.count ? b : a), data.weekday[0]);
  const costliest = data.weekday.reduce((a, b) => (b.spending > a.spending ? b : a), data.weekday[0]);

  return (
    <>
      <PageHeader
        eyebrow={eyebrow(data)}
        title="Overview"
        actions={
          <>
            <Segmented label="Period" options={PERIOD_OPTIONS} value={data.period} onChange={(value) => setParams({ period: value }, { replace: true })} />
            <Link to="/transactions?add=1" className={ui.primary}>
              Add transaction <Icon name="plus" size={16} />
            </Link>
          </>
        }
      />

      {data.ledger_rows === 0 && (
        <Notice>
          Your ledger is empty. <Link to="/transactions">Add or import transactions</Link>, or load the example data from <Link to="/settings">Settings</Link>.
        </Notice>
      )}
      {data.fallback_from && data.period_rows > 0 && (
        <Notice>
          Nothing recorded {FALLBACK_WORD[data.fallback_from]} yet, so this shows {SHOWING_WORD[data.period]}. Your latest transaction is from{" "}
          {data.latest_transaction ? parseDay(data.latest_transaction).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }) : "an earlier date"}.
        </Notice>
      )}
      {data.ledger_rows > 0 && data.period_rows === 0 && (
        <Notice kind="warning">
          No transactions fall in this period. Your latest transaction is from{" "}
          {data.latest_transaction ? parseDay(data.latest_transaction).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }) : "an earlier date"}. Try the Year view.
        </Notice>
      )}

      <div className={styles.rowTop}>
        <section className={ui.card} aria-labelledby="cash-flow-title">
          <div className={ui.cardHeader}>
            <h2 id="cash-flow-title" className={ui.cardTitle}>
              Cash flow
            </h2>
            <span className={styles.note}>{data.cash_flow.kind === "monthly" ? "By month" : "Running totals"}</span>
          </div>
          <div className={styles.stats}>
            <Stat label="Income" value={money(data.income, true)} swatch="var(--green)">
              <Delta current={data.income} previous={data.previous.income} />
            </Stat>
            <Stat label="Spending" value={money(data.expenses, true)} swatch="var(--pink)">
              <Delta current={data.expenses} previous={data.previous.expenses} goodWhenUp={false} />
            </Stat>
            <Stat label="Net flow" value={signedMoney(net)} dim>
              <span className={styles.note}>Income minus spending</span>
            </Stat>
            <Stat label="Savings rate" value={percent(data.savings_rate)} dim>
              <span className={styles.note}>Share of income kept</span>
            </Stat>
          </div>
          <CashFlowChart data={data} />
        </section>

        <section className={ui.card} aria-labelledby="balance-title">
          <div className={ui.cardHeader}>
            <h2 id="balance-title" className={ui.cardTitle}>
              Balance
            </h2>
          </div>
          <div className={styles.balanceRow}>
            <div className={styles.balance}>{money(data.balance, true)}</div>
            {data.period_rows > 0 && <span className={`${ui.delta} ${net >= 0 ? ui.deltaUp : ui.deltaDown}`}>{compact(net)}</span>}
          </div>
          <p className={styles.note}>
            Starting balance {money(data.initial_balance, true)} plus all recorded flows{data.period_rows > 0 ? ` · ${signedMoney(net)} this ${word}` : ""}
          </p>
          <hr className={styles.rule} />
          <div className={styles.breakdownHead}>
            <span>Where it went</span>
            <span className={styles.note}>{money(totalSpent, true)} spent</span>
          </div>
          {data.spending.length === 0 ? (
            <p className={styles.note}>No spending recorded in this period.</p>
          ) : (
            <ul className={styles.breakdown}>
              {data.spending.map((item, index) => (
                <li key={item.category}>
                  <div className={styles.breakdownLine}>
                    <span>{item.category}</span>
                    <strong>{money(item.amount, true)}</strong>
                  </div>
                  <div className={ui.barTrack} role="presentation">
                    <div className={ui.barFill} style={{ width: `${Math.max(3, (item.amount / totalSpent) * 100)}%`, "--bar": CATEGORY_COLORS[index % CATEGORY_COLORS.length] } as CSSProperties} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <div className={styles.rowMiddle}>
        <section className={ui.card} aria-labelledby="trend-title">
          <div className={ui.cardHeader}>
            <div>
              <h2 id="trend-title" className={ui.cardTitle}>
                Savings rate
              </h2>
              <p className={ui.cardSubtitle}>Share of income kept · last 6 recorded months</p>
            </div>
          </div>
          <SavingsTrend trend={data.trend} />
        </section>

        <div className={styles.pair}>
          <section className={`${ui.card} ${styles.dotCard}`} aria-labelledby="tx-title">
            <h2 id="tx-title" className={ui.cardTitle}>
              Transactions
            </h2>
            <div className={styles.dotBody}>
              <div className={styles.big}>{data.period_rows.toLocaleString()}</div>
              <div className={styles.dotCenter}>
                {busiest.count > 0 && (
                  <span className={ui.chip}>
                    Busiest: <strong>{busiest.day}</strong>
                  </span>
                )}
                <DotMatrix tone="green" values={data.weekday.map((d) => ({ day: d.day, value: d.count }))} label={`Transactions by weekday, busiest ${busiest.day}`} />
              </div>
              <div className={styles.versus}>
                <span className={styles.note}>vs last {word}</span>
                <strong>{data.previous_rows > 0 ? `${data.period_rows - data.previous_rows >= 0 ? "+" : "−"}${Math.abs(data.period_rows - data.previous_rows)}` : "—"}</strong>
              </div>
            </div>
          </section>

          <section className={`${ui.card} ${styles.dotCard}`} aria-labelledby="daily-title">
            <h2 id="daily-title" className={ui.cardTitle}>
              Daily spend
            </h2>
            <div className={styles.dotBody}>
              <div className={styles.big}>{money(perDay, true)}</div>
              <div className={styles.dotCenter}>
                {costliest.spending > 0 && (
                  <span className={ui.chip}>
                    Highest: <strong>{costliest.day}</strong>
                  </span>
                )}
                <DotMatrix tone="blue" values={data.weekday.map((d) => ({ day: d.day, value: d.spending }))} label={`Spending by weekday, highest ${costliest.day}`} />
              </div>
              <div className={styles.versus}>
                <span className={styles.note}>vs last {word}</span>
                <strong>{data.previous.expenses > 0 ? signedMoney(perDay - previousPerDay) : "—"}</strong>
              </div>
            </div>
          </section>
        </div>

        <section className={styles.insight} aria-labelledby="insight-title">
          <span className={styles.insightChip}>
            <Icon name="spark" size={15} /> Insights
          </span>
          <div className={styles.insightBody}>
            <div className={styles.insightBig}>{data.savings_rate === null ? "—" : `${Math.round(data.savings_rate * 100)}%`}</div>
            <h2 id="insight-title" className={styles.insightHeadline}>
              {data.savings_rate === null ? "No income recorded in this period yet." : `of your income stayed with you this ${word}.`}
            </h2>
            {data.insight && (
              <p className={styles.insightText}>
                {data.insight.title}: {data.insight.text}
              </p>
            )}
            {data.savings_rate !== null && (
              <div className={styles.insightTrack} role="presentation">
                <div style={{ width: `${Math.min(100, Math.max(0, data.savings_rate * 100))}%` }} />
              </div>
            )}
          </div>
        </section>
      </div>

      <div className={styles.rowBottom}>
        <section className={ui.card} aria-labelledby="recent-title">
          <div className={ui.cardHeader}>
            <h2 id="recent-title" className={ui.cardTitle}>
              Recent transactions
            </h2>
            <Link to="/transactions" className={ui.button}>
              View all
            </Link>
          </div>
          {data.recent.length === 0 ? (
            <p className={styles.note}>No transactions yet.</p>
          ) : (
            <ul className={styles.rows}>
              {data.recent.map((tx) => {
                const name = tx.description || tx.category || "Transaction";
                const income = tx.type === "income";
                return (
                  <li key={tx.transaction_id} className={styles.row}>
                    <span className={`${styles.initial} ${income ? styles.initialIn : ""}`} aria-hidden="true">
                      {name[0]?.toUpperCase()}
                    </span>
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
        </section>

        <section className={ui.card} aria-labelledby="goals-title">
          <div className={ui.cardHeader}>
            <h2 id="goals-title" className={ui.cardTitle}>
              Goals
            </h2>
            <Link to="/goals" className={ui.button}>
              Plan a goal
            </Link>
          </div>
          {data.goals.length === 0 ? (
            <p className={styles.note}>No active goals yet. Plan one on the Goals page to track it here.</p>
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
                  <div className={ui.barTrack} role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label={`${goal.goal_name} progress`}>
                    <div className={ui.barFill} style={{ width: `${Math.min(100, Math.max(0, pct))}%`, "--bar": "var(--blue)" } as CSSProperties} />
                  </div>
                </div>
              );
            })
          )}
        </section>
      </div>
    </>
  );
}
