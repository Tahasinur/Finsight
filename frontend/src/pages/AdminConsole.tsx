import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, errorText } from "../api/client";
import { Icon } from "../components/Icon";
import { Card, DataTable, ErrorState, Loading, Metric, Notice, PageHeader, Section, ui } from "../components/ui";

interface Console {
  stats: { user_count: number; admin_count: number; private_ledger_count: number; transaction_row_count: number };
  users: Record<string, unknown>[];
  example_ledger: { rows: number };
}

export function AdminConsole() {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["admin-console"], queryFn: () => api.get<Console>("/admin/console") });
  const copy = useMutation({ mutationFn: () => api.post<{ ledger_rows: number }>("/admin/copy-example"), onSuccess: () => client.invalidateQueries() });

  if (query.isPending) return <Loading label="Loading system stats…" />;
  if (query.isError) return <ErrorState error={query.error} />;
  const data = query.data;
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

      <Section title="Models">
        <Notice>
          How each model was built and scored is in the <Link to="/model-evaluation">Model Lab</Link>.
        </Notice>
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
