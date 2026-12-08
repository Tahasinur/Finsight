import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { api, errorText } from "../api/client";
import { Card, DataTable, ErrorState, Loading, ModelPlaceholder, Notice, NumberField, PageHeader, Section, ui } from "../components/ui";
import { number, percent } from "../lib/format";

interface Month {
  month: string;
  bill: number;
  paid: number;
  status: string;
}

interface RiskForm {
  model_connected: false;
  status_options: string[];
  history: Month[];
}

const PERCENT_FEATURES = new Set(["Latest utilisation", "Average utilisation", "Peak utilisation", "Payment ratio", "Bill trend (per month, share of limit)"]);

export function RiskScore() {
  const query = useQuery({ queryKey: ["risk-form"], queryFn: () => api.get<RiskForm>("/insights/risk") });
  const [limit, setLimit] = useState(5000);
  const [history, setHistory] = useState<Month[]>([]);
  useEffect(() => {
    if (query.data) setHistory(query.data.history);
  }, [query.data]);

  const features = useMutation({
    mutationFn: () => api.post<{ score: null; features: Record<string, number> }>("/insights/risk/features", { credit_limit: limit, history }),
  });

  const update = (index: number, patch: Partial<Month>) => setHistory((rows) => rows.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    features.mutate();
  };

  return (
    <>
      <PageHeader title="Risk Score" caption="How likely you are to fall behind on card repayments next month, from your last six months of card history." />
      <ModelPlaceholder title="The Risk Score model is not connected to the app yet">
        It is being trained offline on 30,000 real card holders (UCI Default of Credit Card Clients). Until the trained model is saved to <code>artifacts/</code> and wired in, this page collects your inputs and shows the features the model will read, but <b>no score is calculated</b>. Sex and marital status are never used.
      </ModelPlaceholder>
      {query.isPending && <Loading />}
      {query.isError && <ErrorState error={query.error} />}
      {query.data && (
        <Card title="Your card history" subtitle="Prefilled from your monthly spending, assuming each bill was paid in full. Edit any value.">
          <form className={ui.form} onSubmit={submit}>
            <div style={{ maxWidth: 260 }}>
              <NumberField label="Card credit limit (USD)" value={limit} onChange={setLimit} min={1} />
            </div>
            <div className={ui.tableWrap}>
              <table className={ui.table}>
                <caption className="visually-hidden">Six months of card bills and payments</caption>
                <thead>
                  <tr>
                    <th scope="col">Month</th>
                    <th scope="col" className={ui.num}>Bill amount</th>
                    <th scope="col" className={ui.num}>Amount paid</th>
                    <th scope="col">Repayment status</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((row, index) => (
                    <tr key={row.month}>
                      <th scope="row" style={{ fontWeight: 600, textAlign: "left", padding: "9px 12px" }}>{row.month}</th>
                      <td className={ui.num}>
                        <input className={ui.input} style={{ maxWidth: 140 }} type="number" min={0} step="0.01" aria-label={`${row.month} bill amount`} value={row.bill} onChange={(e) => update(index, { bill: Number(e.target.value) || 0 })} />
                      </td>
                      <td className={ui.num}>
                        <input className={ui.input} style={{ maxWidth: 140 }} type="number" min={0} step="0.01" aria-label={`${row.month} amount paid`} value={row.paid} onChange={(e) => update(index, { paid: Number(e.target.value) || 0 })} />
                      </td>
                      <td>
                        <select className={ui.input} aria-label={`${row.month} repayment status`} value={row.status} onChange={(e) => update(index, { status: e.target.value })}>
                          {query.data.status_options.map((option) => (
                            <option key={option}>{option}</option>
                          ))}
                        </select>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className={ui.actions}>
              <button type="submit" className={ui.primary} disabled={features.isPending}>
                {features.isPending ? "Building…" : "Build model inputs"}
              </button>
            </div>
          </form>
        </Card>
      )}
      {features.isError && <Notice kind="error">{errorText(features.error)}</Notice>}
      {features.data && (
        <Section title="What the model would read">
          <Notice>No risk score yet: the model is not connected. These are the engineered inputs it will use.</Notice>
          <div style={{ marginTop: 12 }}>
            <DataTable
              rows={Object.entries(features.data.features).map(([name, value]) => ({ name, value }))}
              columns={[
                { key: "name", label: "Input" },
                { key: "value", label: "Value", render: (r) => (PERCENT_FEATURES.has(String(r.name)) ? percent(Number(r.value)) : number(Number(r.value))) },
              ]}
            />
          </div>
        </Section>
      )}
    </>
  );
}
