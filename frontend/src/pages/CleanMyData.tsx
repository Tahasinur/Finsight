import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Table } from "../api/types";
import { Card, ErrorState, FrameTable, Loading, Metric, Notice, PageHeader, Section, ui } from "../components/ui";
import { money, monthLabel, percent } from "../lib/format";

interface Cleaning {
  ok: boolean;
  error?: string;
  ledger_rows: number;
  missing_values: number;
  missing_by_column: Record<string, number>;
  encoded_count: number;
  normalized_count: number;
  feature_count: number;
  raw: Table;
  cleaned: Table;
  encoded: Table;
  normalized: Table;
  monthly: Table;
  model_features: Table;
  latest: { month: string; savings_ratio: number | null; monthly_burn_rate: number; discretionary_ratio: number | null } | null;
}

const STAGES = ["Your transactions", "Fill missing details", "Label categories", "Align number scales", "Add monthly context", "Ready to explore"];

export function CleanMyData() {
  const query = useQuery({ queryKey: ["data-cleaning"], queryFn: () => api.get<Cleaning>("/data/cleaning") });
  if (query.isPending) return <Loading label="Preparing your data…" />;
  if (query.isError) return <ErrorState error={query.error} />;
  const data = query.data;

  return (
    <>
      <PageHeader title="Clean My Data" caption="Check missing values and see how your transactions become ready for analysis. Your saved ledger is never changed here." />
      {!data.ok ? (
        <Notice kind="error">Preprocessing could not continue: {data.error}</Notice>
      ) : (
        <>
          <ol className={ui.actions} style={{ listStyle: "none", padding: 0, margin: "0 0 20px", fontSize: 13, fontWeight: 700, color: "var(--ink-3)" }} aria-label="Preparation steps">
            {STAGES.map((stage, index) => (
              <li key={stage} style={{ color: index === 0 || index === STAGES.length - 1 ? "var(--brand-700)" : undefined }}>
                {index > 0 && <span aria-hidden="true" style={{ color: "var(--faint)", marginRight: 10 }}>→</span>}
                {stage}
              </li>
            ))}
          </ol>
          <div className={ui.grid4}>
            <Metric label="Missing values detected" value={data.missing_values.toLocaleString()} />
            <Metric label="Category labels prepared" value={data.encoded_count.toLocaleString()} />
            <Metric label="Number fields aligned" value={data.normalized_count.toLocaleString()} />
            <Metric label="Details ready for analysis" value={data.feature_count.toLocaleString()} />
          </div>
          <div style={{ marginTop: 16 }}>
            {data.ledger_rows === 0 ? (
              <Notice>Add transactions to see them prepared for analysis.</Notice>
            ) : data.missing_values ? (
              <Notice kind="warning">Missing values are filled in for analysis only; your saved ledger is unchanged.</Notice>
            ) : (
              <Notice kind="success">No missing values were found in your ledger.</Notice>
            )}
          </div>

          <Section title="Before and after">
            <div className={ui.grid2}>
              <Card title="Raw transactions">
                <FrameTable {...data.raw} />
              </Card>
              <Card title="After missing-value handling">
                <FrameTable {...data.cleaned} />
              </Card>
            </div>
          </Section>

          <Section title="Monthly money snapshot">
            {data.latest ? (
              <>
                <div className={ui.grid3}>
                  <Metric label="Share of income left over" value={percent(data.latest.savings_ratio)} hint="Income less expenses, divided by income" />
                  <Metric label="Recent monthly spending pace" value={money(data.latest.monthly_burn_rate)} hint="Last 7 days of spending, scaled to 30 days" />
                  <Metric label="Optional spending share" value={percent(data.latest.discretionary_ratio)} hint="Optional expenses ÷ all expenses" />
                </div>
                <p className={ui.tableNote}>Latest transaction month: {monthLabel(data.latest.month)}</p>
                <div style={{ marginTop: 12 }}>
                  <FrameTable {...data.monthly} />
                </div>
              </>
            ) : (
              <Notice>Add transactions to calculate monthly metrics.</Notice>
            )}
          </Section>

          <Section title="Transaction and category labels">
            <FrameTable {...data.encoded} formats={Object.fromEntries(data.encoded.columns.map((c) => [c, "decimal" as const]))} />
          </Section>
          <Section title="Numbers aligned to a common scale">
            <FrameTable {...data.normalized} formats={Object.fromEntries(data.normalized.columns.map((c) => [c, "decimal" as const]))} />
          </Section>
          <Section title="Prepared analysis details">
            <details className={ui.details}>
              <summary>Show the {data.feature_count} prepared columns</summary>
              <FrameTable {...data.model_features} formats={Object.fromEntries(data.model_features.columns.map((c) => [c, "decimal" as const]))} />
            </details>
          </Section>
        </>
      )}
    </>
  );
}
