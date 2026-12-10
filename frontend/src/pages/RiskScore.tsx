import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api/client";
import type { RiskResult } from "../api/types";
import { DownloadPdf, Card, ErrorState, Field, Loading, Metric, Notice, NumberField, PageHeader, Section, ui } from "../components/ui";
import { number, percent } from "../lib/format";
import styles from "./Models.module.css";

interface Month {
  month: string;
  bill: number;
  paid: number;
  status: string;
}

interface RiskForm {
  model_connected: boolean;
  status_options: string[];
  education_options: string[];
  credit_limit: number;
  age: number;
  education: string;
  history: Month[];
  latest: RiskResult | null;
}

const PERCENT_FEATURES = new Set(["Latest utilisation", "Average utilisation", "Peak utilisation", "Payment ratio", "Bill trend (per month, share of limit)"]);
const BAND_CLASS: Record<string, string> = { Low: styles.good, Moderate: styles.caution, Elevated: styles.warn, High: styles.bad };

export function RiskScore() {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["risk-form"], queryFn: () => api.get<RiskForm>("/insights/risk") });
  const [limit, setLimit] = useState(5000);
  const [age, setAge] = useState(24);
  const [education, setEducation] = useState("University");
  const [history, setHistory] = useState<Month[]>([]);

  useEffect(() => {
    if (!query.data) return;
    setLimit(query.data.credit_limit);
    setAge(query.data.age);
    setEducation(query.data.education);
    setHistory(query.data.history);
  }, [query.data?.history]);

  const score = useMutation({
    mutationFn: () => api.post<RiskResult>("/insights/risk/score", { credit_limit: limit, age, education, history }),
    onSuccess: () => {
      // The segment and the purchase check both read the saved card history.
      client.invalidateQueries({ queryKey: ["spending"] });
      client.invalidateQueries({ queryKey: ["purchase"] });
    },
  });

  const update = (index: number, patch: Partial<Month>) => setHistory((rows) => rows.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    score.mutate();
  };

  const header = <PageHeader title="Risk Score" caption="Estimated chance of a missed card repayment next month, based on six months of history." />;
  if (query.isPending) return <>{header}<Loading /></>;
  if (query.isError) return <>{header}<ErrorState error={query.error} /></>;
  const form = query.data;
  const result = score.data ?? form.latest;

  return (
    <>
      {header}
      {!form.model_connected && (
        <Notice kind="warning">
          The risk model has not been trained on this computer yet. Run <code>python -m ml.train</code>, then reload.
        </Notice>
      )}

      <Card title="Your card history" subtitle="Prefilled from your monthly spending, assuming each bill was paid in full. Use any currency; edit any value.">
        <form className={ui.form} onSubmit={submit}>
          {score.isError && <Notice kind="error">{errorText(score.error)}</Notice>}
          <div className={ui.fieldRow}>
            <NumberField label="Card credit limit" value={limit} onChange={setLimit} min={1} />
            <NumberField label="Your age" value={age} onChange={(v) => setAge(Math.round(v))} min={18} max={100} />
            <Field label="Education">
              {(id) => (
                <select id={id} className={ui.input} value={education} onChange={(e) => setEducation(e.target.value)}>
                  {form.education_options.map((option) => (
                    <option key={option}>{option}</option>
                  ))}
                </select>
              )}
            </Field>
          </div>
          <div className={ui.tableWrap}>
            <table className={`${ui.table} ${ui.stackable}`}>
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
                    <th scope="row" className={ui.rowHead}>{row.month}</th>
                    <td data-label="Bill amount" className={ui.num}>
                      <input className={ui.input} style={{ maxWidth: 140 }} type="number" min={0} step="0.01" inputMode="decimal" aria-label={`${row.month} bill amount`} value={row.bill} onChange={(e) => update(index, { bill: Number(e.target.value) || 0 })} />
                    </td>
                    <td data-label="Amount paid" className={ui.num}>
                      <input className={ui.input} style={{ maxWidth: 140 }} type="number" min={0} step="0.01" inputMode="decimal" aria-label={`${row.month} amount paid`} value={row.paid} onChange={(e) => update(index, { paid: Number(e.target.value) || 0 })} />
                    </td>
                    <td data-label="Status">
                      <select className={ui.input} aria-label={`${row.month} repayment status`} value={row.status} onChange={(e) => update(index, { status: e.target.value })}>
                        {form.status_options.map((option) => (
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
            <button type="submit" className={ui.primary} disabled={score.isPending || !form.model_connected}>
              {score.isPending ? "Scoring…" : "Calculate risk score"}
            </button>
          </div>
        </form>
      </Card>

      {result && <Result result={result} />}
    </>
  );
}

function Result({ result }: { result: RiskResult }) {
  const largest = Math.max(0.01, ...result.reasons.map((r) => Math.abs(r.effect)));
  return (
    <Section title="Your result" action={<DownloadPdf href="latest/risk.pdf" />}>
      <div className={`${styles.verdict} ${BAND_CLASS[result.band] ?? styles.caution}`} role="status">
        <div className={styles.verdictLabel}>{result.band} risk</div>
        <div className={styles.verdictValue}>{percent(result.probability, 0)}</div>
        <div>estimated chance of a missed card payment next month</div>
      </div>
      <div className={ui.grid3} style={{ marginTop: 16 }}>
        <Metric label="Average card holder in the data" value={percent(result.base_rate, 0)} />
        <Metric label="Warning line" value={percent(result.threshold, 0)} hint={result.flagged ? "Your estimate is above it." : "Your estimate is below it."} />
        <Metric label="Model test ROC-AUC" value={number(result.test_roc_auc, 3)} hint={`${result.model}, calibrated. 0.5 is guessing, 1.0 is perfect.`} />
      </div>

      <Card title="What moved your score" subtitle="Each line compares your value with a typical card holder's, one group at a time." className={ui.section}>
        <ul className={styles.factors}>
          {result.reasons.map((reason) => (
            <li key={reason.factor} className={styles.factor}>
              <span>{reason.factor}</span>
              <span className={styles.track} aria-hidden="true">
                <span className={reason.effect > 0 ? styles.up : styles.down} style={{ width: `${(Math.abs(reason.effect) / largest) * 100}%` }} />
              </span>
              <span className={styles.effect}>
                {Math.abs(reason.effect) < 0.005 ? "no change" : `${reason.effect > 0 ? "raises" : "lowers"} ${Math.abs(reason.effect * 100).toFixed(0)} ${Math.round(Math.abs(reason.effect * 100)) === 1 ? "pt" : "pts"}`}
              </span>
            </li>
          ))}
        </ul>
      </Card>

      {result.features && (
        <details className={ui.details} style={{ marginTop: 16 }}>
          <summary>Summary of the history the model read</summary>
          <ul className={ui.list}>
            {Object.entries(result.features).map(([name, value]) => (
              <li key={name}>
                {name}: <b>{PERCENT_FEATURES.has(name) ? percent(value) : number(value)}</b>
              </li>
            ))}
          </ul>
        </details>
      )}
      <p className={ui.tableNote}>
        Learned from 30,000 card holders in Taiwan (2005). Sex and marital status are never used. Educational guidance, not financial advice. See your <Link to="/spending">Spending Profile</Link> or <Link to="/buy">check a purchase</Link>.
      </p>
    </Section>
  );
}
