import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../api/client";
import type { Transaction } from "../api/types";
import { Card, DataTable, ErrorState, Field, Loading, Metric, ModelPlaceholder, Notice, PageHeader, Section, ui } from "../components/ui";

interface Categorization {
  model_connected: false;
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
  const suggest = useMutation({ mutationFn: () => api.post<{ suggestion: null; message: string }>("/insights/categorization/suggest", { description }) });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (description.trim()) suggest.mutate();
  };

  return (
    <>
      <PageHeader title="Smart Categorization" caption="Suggests a category for each transaction from its description, so imported bank files need less manual tidying." />
      <ModelPlaceholder title="Category suggestions are not connected yet">
        The description classifier is trained offline and checked against a real bank ledger it never saw. Once its saved model is wired in, each transaction below gets a suggested category with a confidence you can accept or ignore. Until then <b>no suggestions are shown</b>.
      </ModelPlaceholder>

      <Card title="Try a description">
        <form className={ui.form} onSubmit={submit}>
          <Field label="Transaction description" hint="You can type here now; suggestions start once the model is connected.">
            {(id) => <input id={id} className={ui.input} placeholder="e.g. TESCO STORES 3297 LONDON" maxLength={200} value={description} onChange={(e) => setDescription(e.target.value)} />}
          </Field>
          <div className={ui.actions}>
            <button type="submit" className={ui.primary} disabled={!description.trim() || suggest.isPending}>
              Suggest a category
            </button>
          </div>
          {suggest.data && <Notice>{suggest.data.message}</Notice>}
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
            <Section title="Transactions waiting for a category">
              {query.data.waiting.length === 0 ? (
                <Notice kind="success">Every transaction already has a specific category.</Notice>
              ) : (
                <DataTable
                  scroll
                  rows={query.data.waiting as (Transaction & Record<string, unknown>)[]}
                  columns={[
                    { key: "date", label: "Date", format: "date" },
                    { key: "description", label: "Description" },
                    { key: "type", label: "Type" },
                    { key: "amount", label: "Amount", format: "money" },
                    { key: "category", label: "Current category" },
                    { key: "suggested", label: "Suggested category", render: () => <span className={ui.muted}>Model not connected</span> },
                  ]}
                />
              )}
            </Section>
          </>
        ))}
    </>
  );
}
