import { useQuery } from "@tanstack/react-query";
import { CartesianGrid, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Card, DataTable, ErrorState, FrameTable, Loading, Metric, Notice, PageHeader, Section, ui } from "../components/ui";
import { monthLabel, percent } from "../lib/format";

interface MonthRow extends Record<string, unknown> {
  month: string;
  profile: string;
  cluster: number;
  transaction_frequency: number;
  average_transaction_amount: number;
  savings_ratio: number;
  discretionary_ratio: number;
  spending_variance: number;
  monthly_burn_rate: number;
}

interface Segment {
  segment: number;
  name: string;
  you: Record<string, number>;
  segments: ({ segment: number; name: string; size: number; share: number; outcome_rate?: number } & Record<string, unknown>)[];
  algorithm: string;
  people: number;
}

const BEHAVIOUR: { key: string; label: string; format: "percent" | "number" }[] = [
  { key: "utilization_mean", label: "Average share of limit used", format: "percent" },
  { key: "payment_ratio", label: "Share of bills paid back", format: "percent" },
  { key: "late_payment_count", label: "Late months (of 6)", format: "number" },
  { key: "months_paid_in_full", label: "Months paid in full", format: "number" },
  { key: "avg_spend_ratio", label: "New spending as share of limit", format: "percent" },
];

function SegmentView({ connected, segment }: { connected: boolean; segment: Segment | null }) {
  if (!connected) {
    return (
      <Notice kind="warning">
        The segment model has not been trained on this computer yet. Run <code>python -m ml.train</code>, then reload.
      </Notice>
    );
  }
  if (!segment) {
    return (
      <Notice>
        Your segment is worked out from your card history. <Link to="/risk">Fill in the Risk Score page</Link> once and it appears here.
      </Notice>
    );
  }
  const mine = segment.segments.find((s) => s.segment === segment.segment);
  const show = (value: unknown, format: "percent" | "number") => (typeof value !== "number" ? "—" : format === "percent" ? percent(value, 0) : value.toFixed(0));
  return (
    <>
      <div className={ui.grid3}>
        <Metric label="Your segment" value={segment.name} hint={`One of ${segment.segments.length} learned from ${segment.people.toLocaleString()} card holders`} />
        <Metric label="Card holders like you" value={percent(mine?.share, 0)} />
        <Metric label="Missed next payment, in your segment" value={percent(mine?.outcome_rate, 0)} hint="Observed in the data. Not used to build the segments." />
      </div>
      <Card title="You compared with your segment" className={ui.section}>
        <DataTable
          rows={BEHAVIOUR.map((b) => ({ measure: b.label, you: show(segment.you[b.key], b.format), typical: show(mine?.[b.key], b.format) }))}
          columns={[
            { key: "measure", label: "Measure" },
            { key: "you", label: "You" },
            { key: "typical", label: "Typical in segment" },
          ]}
        />
      </Card>
      <Card title="All segments" className={ui.section}>
        <DataTable
          rows={segment.segments}
          columns={[
            { key: "name", label: "Segment" },
            { key: "share", label: "Share of people", format: "percent" },
            { key: "utilization_mean", label: "Limit used", format: "percent" },
            { key: "late_payment_count", label: "Late months", format: "number" },
            { key: "outcome_rate", label: "Missed next payment", format: "percent" },
          ]}
        />
      </Card>
    </>
  );
}

interface Spending {
  model_connected: boolean;
  segment: Segment | null;
  status: "empty" | "insufficient" | "ok";
  message?: string;
  monthly?: Record<string, unknown>[];
  latest_profile?: string;
  latest_cluster?: number;
  latest_month?: string;
  observations?: number;
  pattern_shift?: number | null;
  months?: MonthRow[];
  patterns?: Record<string, unknown>[];
}

const PROFILE_COLORS: Record<string, string> = { "Heavy Consumer": "#f87171", "Balanced Consumer": "#f59e0b", "Light Consumer": "#10b981" };

const COLUMNS = [
  { key: "transaction_frequency", label: "Transactions per month", format: "decimal" as const },
  { key: "average_transaction_amount", label: "Typical purchase", format: "money" as const },
  { key: "savings_ratio", label: "Income left over", format: "percent" as const },
  { key: "discretionary_ratio", label: "Optional spending share", format: "percent" as const },
  { key: "spending_variance", label: "Day-to-day variation", format: "number" as const },
  { key: "monthly_burn_rate", label: "Monthly spending pace", format: "money" as const },
];

export function SpendingProfile() {
  const query = useQuery({ queryKey: ["spending"], queryFn: () => api.get<Spending>("/insights/spending") });

  return (
    <>
      <PageHeader title="Spending Profile" caption="Which kind of spender your account looks like, and how your months compare with each other." />
      {query.isPending && <Loading label="Comparing your months…" />}
      {query.isError && <ErrorState error={query.error} />}
      {query.data && (
        <>
          <SegmentView connected={query.data.model_connected} segment={query.data.segment} />
          <div className={ui.section}>
            <Body data={query.data} />
          </div>
        </>
      )}
    </>
  );
}

function Body({ data }: { data: Spending }) {
  if (data.status === "empty") return <Notice>Add transactions across at least three months to see your month-by-month pattern.</Notice>;
  if (data.status === "insufficient") {
    return (
      <>
        <Notice>There is not enough varied monthly activity to compare spending patterns yet.</Notice>
        {data.monthly && data.monthly.length > 0 && (
          <Section title="Available monthly features">
            <FrameTable columns={Object.keys(data.monthly[0])} rows={data.monthly} total={data.monthly.length} />
          </Section>
        )}
      </>
    );
  }
  const months = data.months ?? [];
  const latest = months[months.length - 1];
  const groups = Object.keys(PROFILE_COLORS).map((profile) => ({ profile, points: months.filter((m) => m.profile === profile) }));

  return (
    <>
      <h2 style={{ fontSize: 18, marginBottom: 12 }}>Your month-by-month pattern</h2>
      <div className={ui.grid3}>
        <Metric label="Latest month looks like" value={data.latest_profile} hint={`${monthLabel(data.latest_month)} · pattern ${(data.latest_cluster ?? 0) + 1} of 3`} />
        <Metric label="Monthly observations" value={(data.observations ?? 0).toLocaleString()} />
        <Metric
          label="Pattern shift"
          value={data.pattern_shift === null || data.pattern_shift === undefined ? "—" : `${data.pattern_shift >= 0 ? "+" : ""}${data.pattern_shift.toFixed(2)}`}
          hint="Positive means recent months look closer to the heavier-spending pattern. It is not a diagnosis."
        />
      </div>
      {(data.observations ?? 0) < 6 && (
        <div style={{ marginTop: 12 }}>
          <Notice kind="warning">This is exploratory: fewer than six months of history are available.</Notice>
        </div>
      )}

      <Section title="Savings vs optional spending, by month">
        <div className={ui.card} style={{ height: 380 }} role="img" aria-label="Scatter chart of each month's savings ratio against optional spending share">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 12, right: 20, bottom: 12, left: 8 }}>
              <CartesianGrid stroke="var(--subtle)" />
              <XAxis type="number" domain={[(min: number) => min - Math.abs(min) * 0.15 - 0.005, (max: number) => max + Math.abs(max) * 0.15 + 0.005]} dataKey="savings_ratio" name="Income left over" tickFormatter={(v) => percent(v, 0)} fontSize={12} />
              <YAxis type="number" domain={[(min: number) => min - Math.abs(min) * 0.15 - 0.005, (max: number) => max + Math.abs(max) * 0.15 + 0.005]} dataKey="discretionary_ratio" name="Optional spending" tickFormatter={(v) => percent(v, 1)} fontSize={12} width={64} />
              <ZAxis range={[90, 90]} />
              <Tooltip
                cursor={{ strokeDasharray: "3 3" }}
                content={({ payload }) => {
                  const point = payload?.[0]?.payload as MonthRow | undefined;
                  if (!point) return null;
                  return (
                    <div className={ui.card} style={{ padding: "8px 12px", fontSize: 13 }}>
                      <b>{monthLabel(point.month)}</b> · {point.profile}
                      <br />
                      Left over {percent(point.savings_ratio)} · optional {percent(point.discretionary_ratio)}
                    </div>
                  );
                }}
              />
              <Legend />
              {groups.map((group) => (
                <Scatter isAnimationActive={false} key={group.profile} name={group.profile} data={group.points} fill={PROFILE_COLORS[group.profile]} />
              ))}
              {latest && <Scatter isAnimationActive={false} name="Latest month" data={[latest]} fill="var(--brand-900)" shape="star" />}
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </Section>

      <Section title="What each pattern looks like">
        <DataTable rows={data.patterns ?? []} columns={[{ key: "cluster", label: "Pattern", render: (r) => Number(r.cluster) + 1 }, { key: "profile", label: "Consumer type" }, ...COLUMNS]} />
      </Section>

      <Section title="Month-by-month details">
        <DataTable rows={months} scroll columns={[{ key: "month", label: "Month", format: "month" }, { key: "profile", label: "Consumer type" }, ...COLUMNS]} />
      </Section>

      <Section title="How to read this">
        <details className={ui.details}>
          <summary>About these labels</summary>
          <p className={ui.muted}>
            The label compares your monthly transaction count, usual purchase size, amount saved, optional spending, changes in daily costs and recent spending pace. Heavy, Balanced and Light describe this
            account's own history relative to itself. They are not personal judgments or a financial-risk rating.
          </p>
        </details>
      </Section>
    </>
  );
}
