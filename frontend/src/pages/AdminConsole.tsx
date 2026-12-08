import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, errorText } from "../api/client";
import { Icon } from "../components/Icon";
import { Card, DataTable, ErrorState, Loading, Metric, Notice, PageHeader, Section, ui } from "../components/ui";
import { ClassifierTable, type Classifiers, type Clustering } from "./ModelEvaluation";

interface Console {
  stats: { user_count: number; admin_count: number; private_ledger_count: number; transaction_row_count: number };
  users: Record<string, unknown>[];
  classifiers: Classifiers;
  example_ledger: { rows: number; clustering: Clustering };
  synthetic_rows: number | null;
}

const PROFILE_COLORS: Record<string, string> = { "Heavy Consumer": "#f87171", "Balanced Consumer": "#f59e0b", "Light Consumer": "#10b981" };

export function AdminConsole() {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["admin-console"], queryFn: () => api.get<Console>("/admin/console") });
  const copy = useMutation({ mutationFn: () => api.post<{ ledger_rows: number }>("/admin/copy-example"), onSuccess: () => client.invalidateQueries() });

  if (query.isPending) return <Loading label="Loading system stats…" />;
  if (query.isError) return <ErrorState error={query.error} />;
  const data = query.data;
  const clustering = data.example_ledger.clustering;
  const distribution = clustering.available
    ? Object.entries(
        (clustering.distribution ?? []).reduce<Record<string, number>>((acc, row) => {
          acc[String(row.profile)] = (acc[String(row.profile)] ?? 0) + Number(row.months);
          return acc;
        }, {}),
      ).map(([profile, months]) => ({ profile, months }))
    : [];

  return (
    <>
      <PageHeader title="Admin Console" caption="Local system health and aggregate account counts. Other users' transaction details are never shown here." />
      <div className={ui.grid4}>
        <Metric label="Accounts" value={data.stats.user_count.toLocaleString()} />
        <Metric label="Admin accounts" value={data.stats.admin_count.toLocaleString()} />
        <Metric label="Private ledgers" value={data.stats.private_ledger_count.toLocaleString()} />
        <Metric label="Transaction rows" value={data.stats.transaction_row_count.toLocaleString()} />
      </div>

      <Section title="Accounts">
        <DataTable
          scroll
          rows={data.users}
          columns={[
            { key: "display_name", label: "Name" },
            { key: "email", label: "Email" },
            { key: "role", label: "Role" },
            { key: "created_at", label: "Joined", format: "date" },
            { key: "transaction_count", label: "Transactions", format: "number" },
            { key: "latest_activity", label: "Last active", format: "date" },
            { key: "total_volume", label: "Total volume", format: "money" },
          ]}
        />
      </Section>

      <Section title="Demo model evaluation">
        <p className={ui.muted} style={{ marginBottom: 12 }}>
          Purchase metrics use synthetic labels. The clustering view uses only the bundled example ledger, never other users' data.
        </p>
        <div className={ui.grid2}>
          <Card title="Purchase classifiers">
            <ClassifierTable classifiers={data.classifiers} />
          </Card>
          <Card title="Example ledger · months per pattern">
            {clustering.available ? (
              <>
                <div style={{ height: 220 }} role="img" aria-label="Bar chart of months per spending pattern in the example ledger">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={distribution} margin={{ left: 0, right: 8, top: 8 }}>
                      <XAxis dataKey="profile" fontSize={12} tickLine={false} />
                      <YAxis allowDecimals={false} fontSize={12} width={32} tickLine={false} axisLine={false} />
                      <Tooltip />
                      <Bar dataKey="months" name="Months" radius={[4, 4, 0, 0]}>
                        {distribution.map((row) => (
                          <Cell key={row.profile} fill={PROFILE_COLORS[row.profile] ?? "var(--chart-1)"} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <p className={ui.tableNote}>
                  K-Means inertia {clustering.inertia?.toFixed(3)} · silhouette {clustering.silhouette?.toFixed(3) ?? "N/A"}
                </p>
              </>
            ) : (
              <Notice>{clustering.message}</Notice>
            )}
          </Card>
        </div>
      </Section>

      <Section title="Sample data">
        {copy.isError && <Notice kind="error">{errorText(copy.error)}</Notice>}
        {copy.isSuccess && <Notice kind="success">The example transactions were copied into your own admin ledger.</Notice>}
        <div className={ui.grid2} style={{ marginTop: 12 }}>
          <Card title="Example transactions" subtitle={`Bundled illustrative ledger: ${data.example_ledger.rows.toLocaleString()} rows.`}>
            <div className={ui.actions}>
              <button type="button" className={ui.primary} disabled={copy.isPending} onClick={() => window.confirm("Replace your own ledger with the example transactions?") && copy.mutate()}>
                Copy to my ledger
              </button>
              <a className={ui.button} href="/api/admin/example.csv">
                <Icon name="download" /> Download
              </a>
            </div>
          </Card>
          <Card title="Purchase training set" subtitle={data.synthetic_rows === null ? "Generated the first time the purchase models load." : `Synthetic labelled rows: ${data.synthetic_rows.toLocaleString()}`}>
            {data.synthetic_rows !== null && (
              <a className={ui.button} href="/api/admin/synthetic.csv">
                <Icon name="download" /> Download synthetic training data
              </a>
            )}
          </Card>
        </div>
      </Section>

      <Section title="Admin role setup">
        <details className={ui.details}>
          <summary>How to make an account an administrator</summary>
          <p className={ui.muted}>Set FINSIGHT_ADMIN_EMAIL before registering the first administrator, or set it and sign in with that email. Never expose admin creation in public sign-up.</p>
          <pre style={{ background: "var(--subtle)", padding: 12, borderRadius: 8, overflowX: "auto" }}>$env:FINSIGHT_ADMIN_EMAIL = 'admin@example.com'</pre>
        </details>
      </Section>
    </>
  );
}
