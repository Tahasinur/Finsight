import { useState } from "react";
import { CartesianGrid, LabelList, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Overview as OverviewData } from "../api/types";
import { Icon } from "../components/Icon";
import { ui } from "../components/ui";
import { money, parseDay } from "../lib/format";
import overview from "./Overview.module.css";
import styles from "./SavingsRateCard.module.css";

/** A month with income recorded; `rate` is the share of that income kept, in percent (can be negative). */
export type SavingsPoint = { label: string; month: string; rate: number; income: number; spending: number };

const TARGET = 20; // the common "save 20% of income" rule of thumb
const STORAGE_KEY = "finsight.overview.savingsOpen";

const pct = (rate: number) => `${Math.round(rate)}%`;

export function SavingsRateCard({ trend }: { trend: OverviewData["trend"] }) {
  const [open, setOpen] = useState(() => localStorage.getItem(STORAGE_KEY) === "1");
  const toggle = () => {
    setOpen((was) => {
      localStorage.setItem(STORAGE_KEY, was ? "0" : "1");
      return !was;
    });
  };

  const points: SavingsPoint[] = trend
    .filter((m) => m.savings_rate !== null)
    .map((m) => ({
      label: parseDay(m.month).toLocaleDateString("en-GB", { month: "short" }),
      month: parseDay(m.month).toLocaleDateString("en-GB", { month: "long", year: "numeric" }),
      rate: Math.round((m.savings_rate as number) * 1000) / 10,
      income: m.income,
      spending: m.spending,
    }));

  const latest = points.at(-1);
  const totalIncome = points.reduce((sum, p) => sum + p.income, 0);
  const totalKept = points.reduce((sum, p) => sum + (p.income - p.spending), 0);
  const average = totalIncome > 0 ? (totalKept / totalIncome) * 100 : 0;
  const metGuide = average >= TARGET;
  const guideText = `Average ${pct(average)} of income kept, ${metGuide ? "above" : "below"} the ${TARGET}% savings guide`;
  const floor = Math.min(0, Math.floor(Math.min(...points.map((p) => p.rate)) / 25) * 25);

  return (
    <section className={ui.card} aria-labelledby="trend-title">
      <div className={ui.cardHeader}>
        <h2 id="trend-title" className={ui.cardTitle}>
          Savings rate
        </h2>
        {latest && (
          <button type="button" className={`${ui.button} ${styles.toggle}`} aria-expanded={open} aria-controls="savings-chart" onClick={toggle}>
            {open ? "Hide chart" : "Show chart"}
            <span className={`${styles.chevron} ${open ? styles.chevronOpen : ""}`}>
              <Icon name="chevron" size={16} />
            </span>
          </button>
        )}
      </div>

      {!latest ? (
        <p className={overview.chartEmpty}>Record income to see how much of it you keep each month.</p>
      ) : (
        <>
          <div className={styles.summary}>
            <div className={styles.headline}>
              {pct(latest.rate)} <span className={styles.headlineNote}>kept in {latest.label}</span>
            </div>
            {/* One pill: the average, with colour + icon for "above/below the guide"; the full sentence is in the label. */}
            <span
              className={`${styles.goal} ${metGuide ? styles.goalMet : styles.goalMissed}`}
              role="img"
              aria-label={guideText}
              title={guideText}
            >
              <Icon name={metGuide ? "check" : "alert"} size={13} />
              Avg {pct(average)}
            </span>
          </div>

          {open && (
            <div
              id="savings-chart"
              className={styles.chart}
              role="img"
              aria-label={`Savings rate by month: ${points.map((p) => `${p.label} ${pct(p.rate)}`).join(", ")}. Dashed line marks the ${TARGET}% guide.`}
            >
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={points} margin={{ left: 0, right: 16, top: 28, bottom: 0 }}>
                  <CartesianGrid vertical={false} stroke="var(--line)" />
                  <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={12.5} tick={{ fill: "var(--muted)" }} padding={{ left: 16, right: 8 }} />
                  <YAxis
                    domain={[floor, 100]}
                    ticks={[floor, 25, 50, 75, 100].filter((t, i, all) => all.indexOf(t) === i && t >= floor)}
                    tickFormatter={(v: number) => `${v}%`}
                    tickLine={false}
                    axisLine={false}
                    fontSize={12.5}
                    tick={{ fill: "var(--muted)" }}
                    width={44}
                  />
                  <ReferenceLine
                    y={TARGET}
                    stroke="var(--green)"
                    strokeDasharray="5 5"
                    label={{ value: `${TARGET}% guide`, position: "insideTopRight", fill: "var(--muted)", fontSize: 11.5 }}
                  />
                  <Tooltip
                    cursor={{ stroke: "var(--faint)", strokeDasharray: "3 3" }}
                    content={({ active, payload }) => {
                      const p = active ? (payload?.[0]?.payload as SavingsPoint | undefined) : undefined;
                      if (!p) return null;
                      return (
                        <div className={overview.tip}>
                          <strong>{p.month}</strong>
                          <span className={overview.tipSep}>|</span>
                          Kept <strong>{pct(p.rate)}</strong>
                          <span className={overview.tipSep}>|</span>
                          {money(Math.max(0, p.income - p.spending), true)} of {money(p.income, true)}
                        </div>
                      );
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="rate"
                    stroke="var(--pink)"
                    strokeWidth={2.75}
                    dot={{ r: 4, fill: "var(--pink)", stroke: "var(--surface)", strokeWidth: 2 }}
                    activeDot={{ r: 6, fill: "var(--pink)", stroke: "var(--surface)", strokeWidth: 2 }}
                  >
                    <LabelList dataKey="rate" position="top" offset={12} formatter={(v: unknown) => pct(Number(v))} fill="var(--ink-3)" fontSize={12} />
                  </Line>
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </>
      )}
    </section>
  );
}
