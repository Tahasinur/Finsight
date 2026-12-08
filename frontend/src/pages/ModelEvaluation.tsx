import { useQuery } from "@tanstack/react-query";
import { CartesianGrid, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { api } from "../api/client";
import { Card, DataTable, ErrorState, Loading, Metric, Notice, PageHeader, Section, ui } from "../components/ui";
import { percent } from "../lib/format";

export interface Classifiers {
  training_rows: number;
  test_rows: number;
  class_names: string[];
  models: { model: string; accuracy: number; precision: number; recall: number; f1: number; confusion_matrix: number[][] }[];
}

export interface Clustering {
  available: boolean;
  message?: string;
  inertia?: number;
  silhouette?: number | null;
  note?: string | null;
  observations?: number;
  distribution?: Record<string, unknown>[];
  points?: { month: string; profile: string; savings_ratio: number; discretionary_ratio: number }[];
}

interface Evaluation {
  classifiers: Classifiers;
  clustering: Clustering;
  budget: { constraints: number; feasible: boolean; status: string; statistics: { nodes_explored: number; forward_check_prunes: number; backtracks: number; feasible_solutions: number } } | null;
  goal: { nodes_explored: number; path_length: number; final_cost: number | null; feasible: boolean; path: Record<string, unknown>[] } | null;
  rules: { evaluated: number; triggered: number; rows: Record<string, unknown>[] } | null;
}

const PROFILE_COLORS: Record<string, string> = { "Heavy Consumer": "#f87171", "Balanced Consumer": "#f59e0b", "Light Consumer": "#10b981" };

export function ClassifierTable({ classifiers }: { classifiers: Classifiers }) {
  return (
    <DataTable
      rows={classifiers.models}
      columns={[
        { key: "model", label: "Model" },
        { key: "accuracy", label: "Accuracy", format: "percent" },
        { key: "precision", label: "Precision (macro)", format: "percent" },
        { key: "recall", label: "Recall (macro)", format: "percent" },
        { key: "f1", label: "F1 (macro)", format: "percent" },
      ]}
    />
  );
}

function ConfusionMatrix({ names, matrix, title }: { names: string[]; matrix: number[][]; title: string }) {
  const max = Math.max(1, ...matrix.flat());
  return (
    <div className={ui.tableWrap}>
      <table className={ui.table}>
        <caption className="visually-hidden">{title}: rows are actual classes, columns are predicted classes</caption>
        <thead>
          <tr>
            <th scope="col">Actual ↓ / Predicted →</th>
            {names.map((n) => (
              <th key={n} scope="col" className={ui.num}>
                {n}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => (
            <tr key={names[i]}>
              <th scope="row" style={{ textAlign: "left", padding: "9px 12px", fontWeight: 600 }}>
                {names[i]}
              </th>
              {row.map((value, j) => (
                <td key={j} className={ui.num} style={{ background: `rgb(13 92 78 / ${(value / max) * 0.55})`, color: value / max > 0.55 ? "#fff" : undefined, fontWeight: i === j ? 700 : 400 }}>
                  {value.toLocaleString()}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ModelEvaluation() {
  const query = useQuery({ queryKey: ["model-evaluation"], queryFn: () => api.get<Evaluation>("/admin/model-evaluation") });
  if (query.isPending) return <Loading label="Evaluating models…" />;
  if (query.isError) return <ErrorState error={query.error} />;
  const data = query.data;
  const c = data.clustering;
  const groups = Object.keys(PROFILE_COLORS).map((profile) => ({ profile, points: (c.points ?? []).filter((p) => p.profile === profile) }));

  return (
    <>
      <PageHeader title="Model Evaluation" caption="The methods, test results and limits behind the analysis tools." />

      <Section title="Purchase classifiers (Logistic Regression and KNN)">
        <Notice kind="warning">These metrics use synthetic labels and do not measure real-world accuracy.</Notice>
        <p className={ui.tableNote} style={{ margin: "8px 0 12px" }}>
          Holdout: {data.classifiers.test_rows.toLocaleString()} rows from the deterministic synthetic dataset; precision, recall and F1 are macro-averaged.
        </p>
        <ClassifierTable classifiers={data.classifiers} />
        <div className={ui.grid2} style={{ marginTop: 16 }}>
          {data.classifiers.models.map((m) => (
            <Card key={m.model} title={`${m.model} · confusion matrix`}>
              <ConfusionMatrix names={data.classifiers.class_names} matrix={m.confusion_matrix} title={`${m.model} confusion matrix`} />
            </Card>
          ))}
        </div>
      </Section>

      <Section title="K-Means spending patterns (your ledger)">
        {!c.available ? (
          <Notice>{c.message}</Notice>
        ) : (
          <>
            <div className={ui.grid3}>
              <Metric label="Inertia" value={c.inertia?.toFixed(3)} />
              <Metric label="Silhouette score" value={c.silhouette === null || c.silhouette === undefined ? "N/A" : c.silhouette.toFixed(3)} hint={c.note ?? undefined} />
              <Metric label="Monthly observations" value={c.observations?.toLocaleString()} />
            </div>
            <div className={ui.card} style={{ height: 340, marginTop: 16 }} role="img" aria-label="Scatter chart of monthly clusters">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 12, right: 20, bottom: 12, left: 8 }}>
                  <CartesianGrid stroke="var(--subtle)" />
                  <XAxis type="number" domain={[(min: number) => min - Math.abs(min) * 0.15 - 0.005, (max: number) => max + Math.abs(max) * 0.15 + 0.005]} dataKey="savings_ratio" name="Savings ratio" tickFormatter={(v) => percent(v, 0)} fontSize={12} />
                  <YAxis type="number" domain={[(min: number) => min - Math.abs(min) * 0.15 - 0.005, (max: number) => max + Math.abs(max) * 0.15 + 0.005]} dataKey="discretionary_ratio" name="Optional share" tickFormatter={(v) => percent(v, 1)} fontSize={12} width={64} />
                  <ZAxis range={[80, 80]} />
                  <Tooltip formatter={(v) => percent(Number(v))} />
                  <Legend />
                  {groups.map((g) => (
                    <Scatter key={g.profile} name={g.profile} data={g.points} fill={PROFILE_COLORS[g.profile]} />
                  ))}
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </>
        )}
      </Section>

      <div className={ui.grid2} style={{ marginTop: 28 }}>
        <Card title="Budget search (constraint satisfaction)">
          {!data.budget ? (
            <p className={ui.muted}>Run Budget Helper with your current ledger to evaluate it here.</p>
          ) : (
            <>
              <div className={ui.grid2}>
                <Metric label="Hard constraints" value={data.budget.constraints} />
                <Metric label="Solution found" value={data.budget.feasible ? "Yes" : "No"} />
                <Metric label="Search nodes" value={data.budget.statistics.nodes_explored.toLocaleString()} />
                <Metric label="Feasible solutions" value={data.budget.statistics.feasible_solutions.toLocaleString()} />
              </div>
              <p className={ui.tableNote}>
                {data.budget.status} · forward-check prunes {data.budget.statistics.forward_check_prunes.toLocaleString()} · backtracks {data.budget.statistics.backtracks.toLocaleString()}
              </p>
            </>
          )}
        </Card>
        <Card title="Goal route search (A*)">
          {!data.goal ? (
            <p className={ui.muted}>Plan a goal with your current ledger to evaluate it here.</p>
          ) : (
            <>
              <div className={ui.grid2}>
                <Metric label="States explored" value={data.goal.nodes_explored.toLocaleString()} />
                <Metric label="Path length" value={data.goal.path_length} />
                <Metric label="Final cost" value={data.goal.final_cost?.toFixed(2) ?? "N/A"} />
                <Metric label="Solution found" value={data.goal.feasible ? "Yes" : "No"} />
              </div>
              {data.goal.path.length > 0 && (
                <div style={{ marginTop: 12 }}>
                  <DataTable scroll rows={data.goal.path} columns={[{ key: "month", label: "Month", format: "month" }, { key: "g", label: "g(n)", format: "decimal" }, { key: "h", label: "h(n)", format: "decimal" }, { key: "f", label: "f(n)", format: "decimal" }]} />
                </div>
              )}
            </>
          )}
        </Card>
      </div>

      <Section title="Rule engine">
        {!data.rules ? (
          <p className={ui.muted}>Run Money Rules with your current ledger to evaluate it here.</p>
        ) : (
          <>
            <div className={ui.grid2}>
              <Metric label="Rules evaluated" value={data.rules.evaluated} />
              <Metric label="Rules triggered" value={data.rules.triggered} />
            </div>
            <div style={{ marginTop: 12 }}>
              <DataTable rows={data.rules.rows} columns={[{ key: "rule_id", label: "Rule" }, { key: "condition", label: "Condition" }, { key: "result", label: "Result" }, { key: "priority", label: "Priority" }]} />
            </div>
          </>
        )}
      </Section>
    </>
  );
}
