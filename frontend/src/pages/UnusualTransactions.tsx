import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { DataTable, ErrorState, Field, Loading, Metric, Notice, PageHeader, Section, ui } from "../components/ui";

interface Unusual {
  model_connected: boolean;
  model: {
    ready: boolean;
    checked: number;
    min_history: number;
    tested?: { precision: number; recall: number; roc_auc: number };
    flags: { date: string; description: string; category: string; amount: number; score: number; reason: string }[];
  } | null;
  multiplier: number;
  expense_count: number;
  repeat_descriptions: number;
  flagged: { date: string; description: string; category: string; amount: number; usual_amount: number; times_usual: number }[];
}

function ModelFlags({ data }: { data: Unusual }) {
  const model = data.model;
  if (!model) {
    return (
      <Notice kind="warning">
        The unusual-spend settings have not been trained on this computer yet. Run <code>python -m ml.train</code>, then reload. The rule check below still works.
      </Notice>
    );
  }
  if (!model.ready) {
    return <Notice>The model compares payments with your own history and needs at least {model.min_history} expenses. You have {model.checked}.</Notice>;
  }
  return (
    <>
      <div className={ui.grid3}>
        <Metric label="Payments compared" value={model.checked.toLocaleString()} />
        <Metric label="Flagged by the model" value={model.flags.length.toLocaleString()} />
        <Metric label="Method" value="Isolation Forest" hint="Fitted on your history only" />
      </div>
      <div style={{ marginTop: 16 }}>
        {model.flags.length === 0 ? (
          <Notice kind="success">Nothing looks out of character in your recorded payments.</Notice>
        ) : (
          <DataTable
            scroll
            rows={model.flags}
            columns={[
              { key: "date", label: "Date", format: "date" },
              { key: "description", label: "Description" },
              { key: "category", label: "Category" },
              { key: "amount", label: "Amount", format: "money" },
              { key: "reason", label: "Stands out because" },
            ]}
          />
        )}
      </div>
      <p className={ui.tableNote}>A flag means "worth a look", not fraud. Most flags are ordinary one-off purchases.</p>
      {model.tested && (
        <div style={{ marginTop: 12 }}>
          <Notice kind="warning">
            This is a weak detector. In testing on simulated card holders it caught {(model.tested.recall * 100).toFixed(0)}% of another person's purchases, and {(model.tested.precision * 100).toFixed(0)} in 100 flags were one of them (ROC-AUC {model.tested.roc_auc.toFixed(2)}, where 0.5 is guessing). No flag does not mean nothing is wrong: check your statement.
          </Notice>
        </div>
      )}
    </>
  );
}

export function UnusualTransactions() {
  const [multiplier, setMultiplier] = useState(1.5);
  const query = useQuery({
    queryKey: ["unusual", multiplier],
    queryFn: () => api.get<Unusual>(`/insights/unusual?multiplier=${multiplier}`),
    placeholderData: (previous) => previous,
  });

  return (
    <>
      <PageHeader title="Unusual Transactions" caption="Flags payments that look out of character for your account, such as a bill that suddenly costs far more." />
      {query.data && <ModelFlags data={query.data} />}

      <Section title="Rule check: repeat payments that suddenly cost more">
        <div className={ui.card} style={{ marginBottom: 16 }}>
          <Field label={`Flag a payment when it is at least ${multiplier.toFixed(1)}× its usual amount`} hint="Usual amount = the median of earlier payments with the same description. Needs at least 3 earlier payments.">
            {(id) => <input id={id} className={ui.range} type="range" min={1.2} max={3} step={0.1} value={multiplier} onChange={(e) => setMultiplier(Number(e.target.value))} />}
          </Field>
        </div>
        {query.isPending && <Loading />}
        {query.isError && <ErrorState error={query.error} />}
        {query.data && (
          <>
            <div className={ui.grid3}>
              <Metric label="Expenses checked" value={query.data.expense_count.toLocaleString()} />
              <Metric label="Descriptions with enough history" value={query.data.repeat_descriptions.toLocaleString()} />
              <Metric label="Flagged by the rule" value={query.data.flagged.length.toLocaleString()} />
            </div>
            <div style={{ marginTop: 16 }}>
              {query.data.expense_count === 0 ? (
                <Notice>Add expenses to run the rule check.</Notice>
              ) : query.data.flagged.length === 0 ? (
                <Notice kind="success">No repeat payment jumped to {multiplier.toFixed(1)}× its usual amount.</Notice>
              ) : (
                <DataTable
                  scroll
                  rows={query.data.flagged}
                  columns={[
                    { key: "date", label: "Date", format: "date" },
                    { key: "description", label: "Description" },
                    { key: "category", label: "Category" },
                    { key: "amount", label: "Amount", format: "money" },
                    { key: "usual_amount", label: "Usual amount", format: "money" },
                    { key: "times_usual", label: "Times usual", render: (r) => `${Number(r.times_usual).toFixed(1)}×` },
                  ]}
                />
              )}
            </div>
          </>
        )}
      </Section>
    </>
  );
}
