import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import { Card, DataTable, ErrorState, Loading, Metric, Notice, PageHeader, Section, ui, type Column } from "../components/ui";
import { number, percent } from "../lib/format";
import styles from "./Models.module.css";

type Row = Record<string, unknown>;
interface Point {
  x: number;
  y: number;
}
interface Importance {
  feature: string;
  importance: number;
}

interface Risk {
  quick: boolean;
  rows: number;
  train_rows: number;
  test_rows: number;
  default_rate: number;
  cv_folds: number;
  cv: Row[];
  tuning: Row[];
  statistics: { statistic: number; p_value: number; critical_difference: number; folds: number; ranks: Row[]; note: string };
  ablation: Row[];
  chosen_model: string;
  threshold: number;
  costs: { missed_default: number; false_alarm: number };
  cost_curve: { threshold: number; cost: number }[];
  test: Row[];
  final_test: Record<string, number>;
  confusion_matrix: number[][];
  curves: { roc: Point[]; pr: Point[]; calibration: Point[] };
  permutation: Record<string, Importance[]>;
  shap: Record<string, Importance[]>;
  shap_rows: number;
}

interface Clustering {
  quick?: boolean;
  rows: number;
  chosen_k: Record<string, number>;
  final_algorithm: string;
  scores: Row[];
  dbscan: Record<string, number | null>;
  stability: Record<string, { ari_mean: number; ari_std: number }>;
  profiles: Row[];
}

interface Categorizer {
  quick: boolean;
  chosen_model: string;
  train_rows: number;
  cv: Row[];
  synthetic_test: { rows: number; accuracy: number; macro_f1: number };
  real_test: { rows: number; accuracy: number; macro_f1: number } | null;
  real_baseline: { rows: number; accuracy: number; macro_f1: number } | null;
  real_weight: number;
  real_train_rows: number;
  real_weight_cv: Row[];
  real_by_label: Row[];
  real_by_confidence: Row[];
}

interface Anomaly {
  quick: boolean;
  evaluation_users: number;
  evaluation_payments: number;
  injected_rate: number;
  tuning: Row[];
  evaluation: Row[];
  params: Record<string, number>;
}

interface Lab {
  risk: Risk | null;
  clustering: Clustering | null;
  clustering_accounts: Clustering | null;
  categorizer: Categorizer | null;
  anomaly: Anomaly | null;
}

const TABS = ["Risk Score", "Segments", "Categories", "Unusual spend", "Planning tools"] as const;
type Tab = (typeof TABS)[number];

const decimals = (key: string, label: string): Column<Row> => ({ key, label, render: (r) => (typeof r[key] === "number" ? (r[key] as number).toFixed(3) : "—") });
const text = (key: string, label: string): Column<Row> => ({ key, label });

function Curve({ title, points, x, y, diagonal }: { title: string; points: Point[]; x: string; y: string; diagonal?: boolean }) {
  return (
    <Card title={title} subtitle={`${y} against ${x.toLowerCase()}`}>
      <div className={styles.chart} role="img" aria-label={`${title}: ${y} against ${x}`}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ left: 0, right: 12, top: 8, bottom: 4 }}>
            <CartesianGrid stroke="var(--subtle)" />
            <XAxis type="number" dataKey="x" domain={[0, 1]} tickFormatter={(v) => Number(v).toFixed(1)} fontSize={12} />
            <YAxis type="number" domain={[0, 1]} fontSize={12} width={36} />
            <Tooltip formatter={(v) => [Number(v).toFixed(3), y]} labelFormatter={(v) => `${x} ${Number(v).toFixed(3)}`} />
            {diagonal && <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="var(--faint)" strokeDasharray="5 4" />}
            <Line isAnimationActive={false} dataKey="y" stroke="var(--chart-1)" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

function Bars({ title, subtitle, values }: { title: string; subtitle?: string; values: Importance[] }) {
  return (
    <Card title={title} subtitle={subtitle}>
      <div style={{ height: 28 * values.length + 40 }} role="img" aria-label={title}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={values} layout="vertical" margin={{ left: 0, right: 12 }}>
            <XAxis type="number" fontSize={11} />
            <YAxis type="category" dataKey="feature" width={140} fontSize={11} interval={0} tickLine={false} />
            <Tooltip formatter={(v) => Number(v).toFixed(4)} />
            <Bar isAnimationActive={false} dataKey="importance" fill="var(--chart-1)" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

function RiskTab({ risk }: { risk: Risk }) {
  const [model, setModel] = useState("Final (calibrated)");
  const test = risk.final_test;
  const [[tn, fp], [fn, tp]] = risk.confusion_matrix;
  return (
    <>
      <p className={ui.muted} style={{ marginBottom: 12 }}>
        {risk.rows.toLocaleString()} card holders ({percent(risk.default_rate)} defaulted). {risk.train_rows.toLocaleString()} for training, {risk.test_rows.toLocaleString()} locked away and scored once. Chosen by cross-validation: <b>{risk.chosen_model}</b>, then isotonic calibration.
      </p>
      <div className={ui.grid4}>
        <Metric label="ROC-AUC" value={number(test.roc_auc, 3)} />
        <Metric label="PR-AUC" value={number(test.pr_auc, 3)} />
        <Metric label="Brier score" value={number(test.brier, 3)} hint="Lower is better" />
        <Metric label="F1 at the warning line" value={number(test.f1, 3)} />
        <Metric label="Recall" value={percent(test.recall)} hint="Defaulters caught" />
        <Metric label="Precision" value={percent(test.precision)} hint="Warnings that were right" />
        <Metric label="Balanced accuracy" value={percent(test.balanced_accuracy)} />
        <Metric label="Accuracy" value={percent(test.accuracy)} />
      </div>

      <Section title="Fair contest: cross-validation on training data">
        <DataTable
          scroll
          rows={[...risk.cv].sort((a, b) => Number(b.roc_auc_mean) - Number(a.roc_auc_mean))}
          columns={[text("model", "Model"), text("family", "Family"), decimals("roc_auc_mean", "ROC-AUC mean"), decimals("roc_auc_std", "± std"), decimals("pr_auc_mean", "PR-AUC mean"), decimals("brier_mean", "Brier")]}
        />
        <p className={ui.tableNote}>{risk.cv_folds} folds (repeated stratified K-fold).</p>
      </Section>

      <Section title="Every model on the locked test split">
        <DataTable
          scroll
          rows={risk.test}
          columns={[text("model", "Model"), decimals("roc_auc", "ROC-AUC"), decimals("pr_auc", "PR-AUC"), decimals("brier", "Brier"), decimals("accuracy", "Accuracy"), decimals("balanced_accuracy", "Balanced acc."), decimals("precision", "Precision"), decimals("recall", "Recall"), decimals("f1", "F1")]}
        />
        <p className={ui.tableNote}>Threshold 0.5 here. Reported once at the end; nothing was chosen using these numbers.</p>
      </Section>

      <div className={ui.grid3} style={{ marginTop: 28 }}>
        <Curve title="ROC curve" points={risk.curves.roc} x="False positive rate" y="True positive rate" diagonal />
        <Curve title="Precision-recall" points={risk.curves.pr} x="Recall" y="Precision" />
        <Curve title="Calibration" points={risk.curves.calibration} x="Predicted" y="Observed" diagonal />
      </div>

      <div className={ui.grid2} style={{ marginTop: 16 }}>
        <Card title="Confusion matrix at the warning line" subtitle={`Threshold ${risk.threshold.toFixed(2)}: a missed default costs ${risk.costs.missed_default}×, a false alarm ${risk.costs.false_alarm}×.`}>
          <DataTable
            rows={[
              { actual: "Paid", ok: tn, flagged: fp },
              { actual: "Defaulted", ok: fn, flagged: tp },
            ]}
            columns={[
              { key: "actual", label: "Actually" },
              { key: "ok", label: "Not warned", format: "number" },
              { key: "flagged", label: "Warned", format: "number" },
            ]}
          />
        </Card>
        <Card title="Cost by threshold" subtitle="Out-of-fold predictions on training data">
          <div className={styles.chart} role="img" aria-label="Expected cost per person at each threshold">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={risk.cost_curve} margin={{ left: 0, right: 12, top: 8 }}>
                <CartesianGrid stroke="var(--subtle)" />
                <XAxis type="number" dataKey="threshold" domain={[0, 1]} fontSize={12} />
                <YAxis fontSize={12} width={36} />
                <Tooltip formatter={(v) => [Number(v).toFixed(3), "Cost"]} />
                <ReferenceLine x={risk.threshold} stroke="var(--chart-3)" strokeDasharray="5 4" />
                <Line isAnimationActive={false} dataKey="cost" stroke="var(--chart-1)" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Section title="Tuning">
        <DataTable rows={risk.tuning} columns={[text("model", "Model"), text("method", "Search"), { key: "trials", label: "Trials", format: "number" }, decimals("cv_roc_auc", "Best CV ROC-AUC"), { key: "params", label: "Best settings", render: (r) => Object.entries(r.params as Record<string, unknown>).map(([k, v]) => `${k.replace("model__", "")}=${typeof v === "number" ? Number(v.toPrecision(3)) : v}`).join(", ") }]} />
      </Section>

      <Section title="Statistical tests">
        <p className={ui.muted} style={{ marginBottom: 12 }}>
          Friedman χ² = {risk.statistics.statistic.toFixed(1)}, p = {risk.statistics.p_value < 0.001 ? "< 0.001" : risk.statistics.p_value.toFixed(3)}. Nemenyi critical difference {risk.statistics.critical_difference.toFixed(2)} mean ranks over {risk.statistics.folds} folds. {risk.statistics.note}
        </p>
        <DataTable scroll rows={risk.statistics.ranks} columns={[text("model", "Model"), { key: "mean_rank", label: "Mean rank", format: "decimal" }, { key: "differs_from_best", label: "Clearly worse than the best" }]} />
      </Section>

      <Section title="Ablation: do cluster features help?">
        <DataTable rows={risk.ablation} columns={[text("features", "Extra features"), text("model", "Model"), decimals("roc_auc_mean", "CV ROC-AUC"), decimals("roc_auc_std", "± std")]} />
      </Section>

      <Section title="Explanations">
        <div className={ui.actions} style={{ marginBottom: 12 }}>
          <label>
            <span className="visually-hidden">Model for the explanations</span>
            <select className={ui.input} value={model} onChange={(e) => setModel(e.target.value)}>
              {Object.keys(risk.permutation).map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>
          </label>
        </div>
        <div className={ui.grid2}>
          <Bars title="Permutation importance" subtitle="Drop in test ROC-AUC when a feature is shuffled" values={risk.permutation[model] ?? []} />
          <Bars title="SHAP" subtitle={`Mean |SHAP value| for the same model, ${risk.shap_rows.toLocaleString()} test rows`} values={risk.shap[model] ?? []} />
        </div>
      </Section>
    </>
  );
}

function SegmentsTab({ data, accounts }: { data: Clustering; accounts: Clustering | null }) {
  return (
    <>
      <p className={ui.muted} style={{ marginBottom: 12 }}>
        {data.rows.toLocaleString()} training card holders, clustered on repayment behaviour. Final model: <b>{data.final_algorithm}</b> with {data.chosen_k[data.final_algorithm]} segments.
      </p>
      <Section title="Four algorithms, three validity indices">
        <DataTable scroll rows={data.scores} columns={[text("algorithm", "Algorithm"), { key: "k", label: "k", format: "number" }, decimals("silhouette", "Silhouette ↑"), { key: "calinski_harabasz", label: "Calinski-Harabasz ↑", format: "number" }, decimals("davies_bouldin", "Davies-Bouldin ↓")]} />
        <p className={ui.tableNote}>
          DBSCAN: {data.dbscan.n_clusters} clusters, {percent(data.dbscan.noise_share as number)} noise. Stability (adjusted Rand index):{" "}
          {Object.entries(data.stability).map(([name, s]) => `${name} ${s.ari_mean.toFixed(2)}`).join(", ")}.
        </p>
      </Section>
      <Section title="Segment pictures">
        <div className={ui.grid2}>
          {[
            ["uci_behaviour_indices", "Validity indices by number of segments"],
            ["uci_behaviour_pca", "Segments on the first two principal components"],
            ["uci_behaviour_centres", "Segment centres (standardised)"],
          ].map(([name, title]) => (
            <Card key={name} title={title}>
              <img className={styles.figure} src={`/api/admin/figures/clustering/${name}.png`} alt={title} loading="lazy" />
            </Card>
          ))}
        </div>
      </Section>
      {accounts && (
        <Section title="Bank accounts (Berka): research view">
          <p className={ui.muted} style={{ marginBottom: 12 }}>
            {accounts.rows.toLocaleString()} real Czech bank accounts clustered on how the account is used (cash, card, transfers, loan payments). Final model: <b>{accounts.final_algorithm}</b> with {accounts.chosen_k[accounts.final_algorithm]} segments. Not applied to your ledger: its bank-specific codes have no clean equivalent in a personal ledger.
          </p>
          <DataTable scroll rows={accounts.profiles} columns={[text("name", "Segment"), { key: "size", label: "Accounts", format: "number" }, { key: "share", label: "Share", format: "percent" }, { key: "outflow_to_inflow", label: "Spent of what came in", format: "percent" }, { key: "share_cash", label: "Cash share", format: "percent" }, { key: "share_card", label: "Card share", format: "percent" }, { key: "outcome_rate", label: "Bad loan rate", format: "percent" }]} />
        </Section>
      )}
      <Section title="Segment profiles">
        <DataTable rows={data.profiles} columns={[text("name", "Segment"), { key: "size", label: "People", format: "number" }, { key: "utilization_mean", label: "Limit used", format: "percent" }, { key: "payment_ratio", label: "Paid back", format: "percent" }, { key: "late_payment_count", label: "Late months", format: "number" }, { key: "outcome_rate", label: "Defaulted", format: "percent" }]} />
      </Section>
    </>
  );
}

function CategoriesTab({ data }: { data: Categorizer }) {
  return (
    <>
      <p className={ui.muted} style={{ marginBottom: 12 }}>
        TF-IDF on words and characters. Trained on {data.train_rows.toLocaleString()} synthetic descriptions; no merchant is on both sides of a split. Chosen: <b>{data.chosen_model}</b>.
      </p>
      <div className={ui.grid4}>
        <Metric label="Unseen merchants, accuracy" value={percent(data.synthetic_test.accuracy)} hint={`${data.synthetic_test.rows.toLocaleString()} synthetic rows`} />
        <Metric label="Unseen merchants, macro F1" value={number(data.synthetic_test.macro_f1, 3)} />
        <Metric label="Real ledger, accuracy" value={data.real_test ? percent(data.real_test.accuracy) : "Not run"} hint={data.real_baseline ? `${percent(data.real_baseline.accuracy)} before learning from real rows` : undefined} />
        <Metric label="Real ledger, macro F1" value={data.real_test ? number(data.real_test.macro_f1, 3) : "Not run"} />
      </div>
      {data.real_test && (
        <p className={ui.tableNote} style={{ marginTop: 8 }}>
          Real ledger: half of its merchants ({data.real_train_rows.toLocaleString()} rows, repeated ×{data.real_weight}) were used to learn the UK bank style; the score is on the other half, whose merchants the model never saw ({data.real_test.rows.toLocaleString()} rows).
        </p>
      )}
      {!data.real_test && (
        <div style={{ marginTop: 12 }}>
          <Notice kind="warning">
            The real-ledger check needs <code>data/raw/moneydata_open_bank_transactions.xlsx</code>. Download it in a browser from data.mendeley.com/datasets/dnxtg6n4rv, then run <code>python -m ml.train categorizer</code>.
          </Notice>
        </div>
      )}
      <Section title="Model comparison (grouped cross-validation)">
        <DataTable rows={data.cv} columns={[text("model", "Model"), decimals("accuracy_mean", "Accuracy"), decimals("accuracy_std", "± std"), decimals("macro_f1_mean", "Macro F1")]} />
      </Section>
      {data.real_test && (
        <>
          <Section title="Real ledger by category">
            <DataTable rows={data.real_by_label} columns={[text("category", "Category"), decimals("precision", "Precision"), decimals("recall", "Recall"), decimals("f1", "F1"), { key: "rows", label: "Rows", format: "number" }]} />
          </Section>
          <Section title="Does confidence mean something?">
            <DataTable rows={data.real_by_confidence} columns={[{ key: "min_confidence", label: "Confidence at least", format: "percent" }, { key: "share", label: "Share of rows", format: "percent" }, { key: "accuracy", label: "Accuracy", format: "percent" }]} />
          </Section>
        </>
      )}
    </>
  );
}

function AnomalyTab({ data }: { data: Anomaly }) {
  return (
    <>
      <p className={ui.muted} style={{ marginBottom: 12 }}>
        Tested on {data.evaluation_users.toLocaleString()} simulated card holders ({data.evaluation_payments.toLocaleString()} payments) with another person's purchases mixed in ({percent(data.injected_rate)} of rows).
      </p>
      <Section title="Isolation Forest against a simple rule">
        <DataTable rows={data.evaluation} columns={[text("method", "Method"), decimals("roc_auc", "ROC-AUC"), decimals("pr_auc", "PR-AUC"), decimals("precision", "Precision"), decimals("recall", "Recall"), { key: "flag_rate", label: "Share flagged", format: "percent" }]} />
        <p className={ui.tableNote}>These are injected anomalies in synthetic data. They describe how the method behaves, not how well it finds real fraud.</p>
      </Section>
      <Section title="Settings tried on separate tuning users">
        <DataTable rows={data.tuning} columns={[{ key: "n_estimators", label: "Trees", format: "number" }, { key: "max_samples", label: "Samples per tree", format: "number" }, decimals("roc_auc", "ROC-AUC"), decimals("pr_auc", "PR-AUC")]} />
      </Section>
    </>
  );
}

interface Planning {
  budget: { constraints: number; feasible: boolean; status: string; statistics: { nodes_explored: number; forward_check_prunes: number; backtracks: number; feasible_solutions: number } } | null;
  goal: { nodes_explored: number; path_length: number; final_cost: number | null; feasible: boolean; path: Row[] } | null;
  rules: { evaluated: number; triggered: number; rows: Row[] } | null;
}

function PlanningTab() {
  const query = useQuery({ queryKey: ["model-evaluation"], queryFn: () => api.get<Planning>("/admin/model-evaluation") });
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  const { budget, goal, rules } = query.data;
  return (
    <>
      <p className={ui.muted} style={{ marginBottom: 12 }}>The search and rule tools are not learned models. These are the statistics from your latest run of each, on your own ledger.</p>
      <div className={ui.grid2}>
        <Card title="Budget search (constraint satisfaction)">
          {!budget ? (
            <p className={ui.muted}>Run Budget Planner with your current ledger to see it here.</p>
          ) : (
            <>
              <div className={ui.grid2}>
                <Metric label="Hard constraints" value={budget.constraints} />
                <Metric label="Solution found" value={budget.feasible ? "Yes" : "No"} />
                <Metric label="Search nodes" value={budget.statistics.nodes_explored.toLocaleString()} />
                <Metric label="Feasible solutions" value={budget.statistics.feasible_solutions.toLocaleString()} />
              </div>
              <p className={ui.tableNote}>
                {budget.status} · forward-check prunes {budget.statistics.forward_check_prunes.toLocaleString()} · backtracks {budget.statistics.backtracks.toLocaleString()}
              </p>
            </>
          )}
        </Card>
        <Card title="Goal route search (A*)">
          {!goal ? (
            <p className={ui.muted}>Plan a goal with your current ledger to see it here.</p>
          ) : (
            <>
              <div className={ui.grid2}>
                <Metric label="States explored" value={goal.nodes_explored.toLocaleString()} />
                <Metric label="Path length" value={goal.path_length} />
                <Metric label="Final cost" value={goal.final_cost?.toFixed(2) ?? "N/A"} />
                <Metric label="Solution found" value={goal.feasible ? "Yes" : "No"} />
              </div>
              {goal.path.length > 0 && (
                <div style={{ marginTop: 12 }}>
                  <DataTable scroll rows={goal.path} columns={[{ key: "month", label: "Month", format: "month" }, { key: "g", label: "g(n)", format: "decimal" }, { key: "h", label: "h(n)", format: "decimal" }, { key: "f", label: "f(n)", format: "decimal" }]} />
                </div>
              )}
            </>
          )}
        </Card>
      </div>
      <Section title="Rule engine">
        {!rules ? (
          <p className={ui.muted}>Run Financial Rules with your current ledger to see it here.</p>
        ) : (
          <>
            <div className={ui.grid2}>
              <Metric label="Rules evaluated" value={rules.evaluated} />
              <Metric label="Rules triggered" value={rules.triggered} />
            </div>
            <div style={{ marginTop: 12 }}>
              <DataTable rows={rules.rows} columns={[text("rule_id", "Rule"), text("condition", "Condition"), text("result", "Result"), text("priority", "Priority")]} />
            </div>
          </>
        )}
      </Section>
    </>
  );
}

export function ModelLab() {
  const [tab, setTab] = useState<Tab>("Risk Score");
  const query = useQuery({ queryKey: ["model-lab"], queryFn: () => api.get<Lab>("/admin/model-lab") });
  const header = <PageHeader title="Model Lab" caption="How every model was built and scored, straight from the training script's output." />;
  if (query.isPending) return <>{header}<Loading /></>;
  if (query.isError) return <>{header}<ErrorState error={query.error} /></>;
  const lab = query.data;

  const missing = (
    <Notice kind="warning">
      Not trained yet. Run <code>python -m ml.train</code> and reload.
    </Notice>
  );
  const views: Record<Tab, [{ quick?: boolean } | null, () => ReactNode]> = {
    "Planning tools": [{}, () => <PlanningTab />],
    "Risk Score": [lab.risk, () => <RiskTab risk={lab.risk!} />],
    Segments: [lab.clustering, () => <SegmentsTab data={lab.clustering!} accounts={lab.clustering_accounts} />],
    Categories: [lab.categorizer, () => <CategoriesTab data={lab.categorizer!} />],
    "Unusual spend": [lab.anomaly, () => <AnomalyTab data={lab.anomaly!} />],
  };
  const [data, view] = views[tab];

  return (
    <>
      {header}
      <div className={styles.tabs} role="group" aria-label="Model">
        {TABS.map((name) => (
          <button key={name} type="button" aria-pressed={tab === name} className={tab === name ? styles.tabActive : styles.tab} onClick={() => setTab(name)}>
            {name}
          </button>
        ))}
      </div>
      {data?.quick && <Notice kind="warning">These files come from a quick smoke run; the numbers are not meaningful.</Notice>}
      {data ? view() : missing}
    </>
  );
}
