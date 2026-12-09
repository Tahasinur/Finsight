import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api, errorText } from "../api/client";
import { percent } from "../lib/format";
import type { Transaction } from "../api/types";
import { Card, DataTable, ErrorState, Field, Loading, Metric, Notice, PageHeader, Section, ui } from "../components/ui";

interface Suggestion extends Record<string, unknown> {
  transaction_id: string;
  date: string;
  description: string;
  type: "income" | "expense";
  amount: number;
  category: string;
  suggested: string;
  is_new_category: boolean;
  confidence: number;
}

interface Categorization {
  model_connected: boolean;
  suggestions: Suggestion[];
  transactions: number;
  distinct_descriptions: number;
  categories_in_use: number;
  need_category: number;
  by_category: { type: string; category: string; transactions: number; distinct_descriptions: number }[];
  waiting: Transaction[];
}

export function SmartCategorization() {
  const [description, setDescription] = useState("");
  const query = useQuery({ queryKey: ["categorization"], queryFn: () => api.get<Categorization>("/insights/categorization") });
  const [kind, setKind] = useState("expense");
  const client = useQueryClient();
  const suggest = useMutation({
    mutationFn: () =>
      api.post<{ suggestion: string | null; confidence?: number; source?: string; is_new_category?: boolean; message?: string }>("/insights/categorization/suggest", { description, type: kind }),
  });
  // Accepting a suggestion edits that one transaction, creating the category first if the account lacks it.
  const apply = useMutation({
    mutationFn: async (s: Suggestion) => {
      if (s.is_new_category) {
        await api.post("/settings/categories", { name: s.suggested, category_type: s.type }).catch((error) => {
          if (!errorText(error).includes("already exists")) throw error;
        });
      }
      await api.put(`/transactions/${s.transaction_id}`, { date: s.date.slice(0, 10), type: s.type, category: s.suggested, amount: s.amount, description: s.description });
    },
    onSuccess: () => client.invalidateQueries(),
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (description.trim()) suggest.mutate();
  };

  return (
    <>
      <PageHeader title="Smart Categorization" caption="Suggests a category from each description. Imported bank files are categorised the same way; nothing changes until you accept it." />
      {query.data && !query.data.model_connected && (
        <div style={{ marginBottom: 16 }}>
          <Notice kind="warning">
            The description classifier has not been trained on this computer yet. Run <code>python -m ml.train</code>, then reload.
          </Notice>
        </div>
      )}

      <Card title="Try a description">
        <form className={ui.form} onSubmit={submit}>
          <div className={ui.fieldRow}>
            <Field label="Transaction description">
              {(id) => <input id={id} className={ui.input} placeholder="e.g. TESCO STORES 3297 LONDON" maxLength={200} value={description} onChange={(e) => setDescription(e.target.value)} />}
            </Field>
            <Field label="Type">
              {(id) => (
                <select id={id} className={ui.input} value={kind} onChange={(e) => setKind(e.target.value)}>
                  <option value="expense">Money out</option>
                  <option value="income">Money in</option>
                </select>
              )}
            </Field>
          </div>
          <div className={ui.actions}>
            <button type="submit" className={ui.primary} disabled={!description.trim() || suggest.isPending}>
              Suggest a category
            </button>
          </div>
          {suggest.isError && <Notice kind="error">{errorText(suggest.error)}</Notice>}
          {suggest.data &&
            (suggest.data.suggestion ? (
              <Notice kind="success">
                Suggested category: <b>{suggest.data.suggestion}</b> · {percent(suggest.data.confidence, 0)} confident{suggest.data.source === "your history" ? ", from how you categorised this merchant before" : ""}
                {suggest.data.is_new_category ? " (not one of your categories yet)" : ""}
              </Notice>
            ) : (
              <Notice>{suggest.data.message}</Notice>
            ))}
        </form>
      </Card>

      {query.isPending && <Loading />}
      {query.isError && <ErrorState error={query.error} />}
      {query.data &&
        (query.data.transactions === 0 ? (
          <div style={{ marginTop: 16 }}>
            <Notice>Add or import transactions to see how your ledger is categorized.</Notice>
          </div>
        ) : (
          <>
            <div className={ui.grid4} style={{ marginTop: 20 }}>
              <Metric label="Transactions" value={query.data.transactions.toLocaleString()} />
              <Metric label="Distinct descriptions" value={query.data.distinct_descriptions.toLocaleString()} />
              <Metric label="Categories in use" value={query.data.categories_in_use.toLocaleString()} />
              <Metric label="Need a category" value={query.data.need_category.toLocaleString()} />
            </div>
            <Section title="How your ledger is categorized today">
              <DataTable
                rows={query.data.by_category}
                columns={[
                  { key: "type", label: "Type" },
                  { key: "category", label: "Category" },
                  { key: "transactions", label: "Transactions", format: "number" },
                  { key: "distinct_descriptions", label: "Distinct descriptions", format: "number" },
                ]}
              />
            </Section>
            <Section title="Suggestions for your ledger">
              {apply.isError && <Notice kind="error">{errorText(apply.error)}</Notice>}
              {!query.data.model_connected ? (
                <Notice>Suggestions appear once the model is trained.</Notice>
              ) : query.data.suggestions.length === 0 ? (
                <Notice kind="success">The model is not confidently disagreeing with any of your categories.</Notice>
              ) : (
                <DataTable
                  scroll
                  rows={query.data.suggestions}
                  columns={[
                    { key: "date", label: "Date", format: "date" },
                    { key: "description", label: "Description" },
                    { key: "category", label: "Current" },
                    { key: "suggested", label: "Suggested", render: (r) => <b>{r.suggested}</b> },
                    { key: "confidence", label: "Confidence", format: "percent" },
                    {
                      key: "apply",
                      label: "",
                      render: (r) => (
                        <button type="button" className={`${ui.button} ${ui.small}`} disabled={apply.isPending} onClick={() => apply.mutate(r)}>
                          Use it
                        </button>
                      ),
                    },
                  ]}
                />
              )}
            </Section>
          </>
        ))}
    </>
  );
}
