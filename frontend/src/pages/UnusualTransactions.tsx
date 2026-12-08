import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { DataTable, ErrorState, Field, Loading, Metric, ModelPlaceholder, Notice, PageHeader, Section, ui } from "../components/ui";

interface Unusual {
  model_connected: false;
  multiplier: number;
  expense_count: number;
  repeat_descriptions: number;
  flagged: { date: string; description: string; category: string; amount: number; usual_amount: number; times_usual: number }[];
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
      <ModelPlaceholder title="The Unusual Transaction Flag model is not connected yet">
        An Isolation Forest compares each payment with your own history (amount, timing, merchant and category). It is scored offline against labelled identity-theft data. Once its saved model is wired in, flags from it will appear here. Until then <b>no model flags are shown</b>; the rule check below is a simple, transparent stand-in, not the model.
      </ModelPlaceholder>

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
