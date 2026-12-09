import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { api, errorText } from "../api/client";
import type { Categories, Transaction } from "../api/types";
import { Icon } from "../components/Icon";
import { Card, DataTable, ErrorState, Field, Loading, Notice, PageHeader, Section, ui } from "../components/ui";
import { money, todayIso } from "../lib/format";

interface Draft {
  date: string;
  type: "income" | "expense";
  category: string;
  amount: string;
  description: string;
}

interface InspectResult {
  rows: number;
  columns: string[];
  standard: boolean;
  suggested: Record<"date" | "amount" | "description" | "type" | "category", string>;
  type_options: string[];
  category_options: string[];
  preview: Record<string, string>[];
}

const EMPTY: Draft = { date: todayIso(), type: "expense", category: "", amount: "", description: "" };

function TransactionForm({ categories, initial, submitLabel, onSubmit, onCancel, pending, error }: { categories: Categories; initial: Draft; submitLabel: string; onSubmit: (draft: Draft) => void; onCancel?: () => void; pending: boolean; error: unknown }) {
  const [draft, setDraft] = useState<Draft>(initial);
  const options = categories[draft.type];
  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setDraft((d) => ({ ...d, [key]: value }));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSubmit({ ...draft, category: draft.category || options[0] || "" });
  };
  return (
    <form className={ui.form} onSubmit={submit}>
      {error ? <Notice kind="error">{errorText(error)}</Notice> : null}
      <div className={ui.fieldRow}>
        <Field label="Date">{(id) => <input id={id} className={ui.input} type="date" value={draft.date} onChange={(e) => set("date", e.target.value)} required />}</Field>
        <Field label="Type">
          {(id) => (
            <select id={id} className={ui.input} value={draft.type} onChange={(e) => setDraft((d) => ({ ...d, type: e.target.value as Draft["type"], category: "" }))}>
              <option value="expense">Expense</option>
              <option value="income">Income</option>
            </select>
          )}
        </Field>
        <Field label="Category">
          {(id) => (
            <select id={id} className={ui.input} value={draft.category || options[0] || ""} onChange={(e) => set("category", e.target.value)}>
              {options.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Amount (USD)">{(id) => <input id={id} className={ui.input} type="number" min="0.01" step="0.01" inputMode="decimal" value={draft.amount} onChange={(e) => set("amount", e.target.value)} required />}</Field>
      </div>
      <Field label="Description">{(id) => <input id={id} className={ui.input} value={draft.description} maxLength={200} onChange={(e) => set("description", e.target.value)} required />}</Field>
      <div className={ui.actions}>
        <button type="submit" className={ui.primary} disabled={pending}>
          {pending ? "Saving…" : submitLabel}
        </button>
        {onCancel && (
          <button type="button" className={ui.button} onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}

function ImportPanel({ onDone }: { onDone: (count: number) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [mapping, setMapping] = useState<InspectResult["suggested"] | null>(null);
  const inspect = useMutation({
    mutationFn: (selected: File) => {
      const form = new FormData();
      form.append("file", selected);
      return api.post<InspectResult>("/transactions/import/inspect", form);
    },
    onSuccess: (result) => setMapping(result.suggested),
  });
  const run = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.append("file", file!);
      if (inspect.data && !inspect.data.standard && mapping) {
        form.append("date_column", mapping.date);
        form.append("amount_column", mapping.amount);
        form.append("type_column", mapping.type);
        form.append("category_column", mapping.category);
        form.append("description_column", mapping.description);
      }
      return api.post<{ imported: number }>("/transactions/import", form);
    },
    onSuccess: (result) => {
      onDone(result.imported);
      setFile(null);
      setMapping(null);
      inspect.reset();
    },
  });
  const info = inspect.data;
  const choose = (key: keyof InspectResult["suggested"], options: string[]) => (
    <Field label={{ date: "Date column", amount: "Amount column", description: "Description column", type: "Transaction type", category: "Category" }[key]}>
      {(id) => (
        <select id={id} className={ui.input} value={mapping?.[key] ?? ""} onChange={(e) => setMapping((m) => (m ? { ...m, [key]: e.target.value } : m))}>
          {options.map((option) => (
            <option key={option}>{option}</option>
          ))}
        </select>
      )}
    </Field>
  );

  return (
    <div className={ui.stack}>
      <p className={ui.muted}>Upload a CSV to append rows to your ledger. Standard FinSight files (date, type, category, amount, description) import directly; other bank exports can be mapped.</p>
      <Field label="CSV file">
        {(id) => (
          <input
            id={id}
            className={ui.input}
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => {
              const selected = e.target.files?.[0] ?? null;
              setFile(selected);
              run.reset();
              if (selected) inspect.mutate(selected);
            }}
          />
        )}
      </Field>
      {inspect.isPending && <Loading label="Reading the file…" />}
      {inspect.isError && <Notice kind="error">{errorText(inspect.error)}</Notice>}
      {info && info.standard && <Notice kind="success">Standard FinSight format detected · {info.rows.toLocaleString()} rows.</Notice>}
      {info && !info.standard && mapping && (
        <>
          <Notice>Custom format detected ({info.rows.toLocaleString()} rows). Match your columns to FinSight fields:</Notice>
          <div className={ui.fieldRow}>
            {choose("date", info.columns)}
            {choose("amount", info.columns)}
            {choose("description", info.columns)}
            {choose("type", [...info.type_options, ...info.columns])}
            {choose("category", [...info.category_options, ...info.columns])}
          </div>
          <DataTable columns={info.columns.map((c) => ({ key: c, label: c }))} rows={info.preview} caption="First five rows of the file" />
        </>
      )}
      {run.isError && <Notice kind="error">{errorText(run.error)}</Notice>}
      {info && (
        <div className={ui.actions}>
          <button type="button" className={ui.primary} onClick={() => run.mutate()} disabled={run.isPending || !file}>
            <Icon name="upload" /> {run.isPending ? "Importing…" : `Import ${info.rows.toLocaleString()} rows`}
          </button>
        </div>
      )}
    </div>
  );
}

export function Transactions() {
  const client = useQueryClient();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<"all" | "income" | "expense">("all");
  const [editing, setEditing] = useState<Transaction | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const showAdd = params.get("add") === "1";
  const showImport = params.get("import") === "1";

  const query = useQuery({ queryKey: ["transactions"], queryFn: () => api.get<{ transactions: Transaction[]; categories: Categories }>("/transactions") });
  const refresh = () => client.invalidateQueries();
  const toBody = (d: Draft) => ({ ...d, amount: Number(d.amount) });

  const create = useMutation({
    mutationFn: (d: Draft) => api.post("/transactions", toBody(d)),
    onSuccess: () => {
      setMessage("Transaction added.");
      setParams({}, { replace: true });
      refresh();
    },
  });
  const update = useMutation({
    mutationFn: (d: Draft) => api.put(`/transactions/${editing!.transaction_id}`, toBody(d)),
    onSuccess: () => {
      setMessage("Transaction updated.");
      setEditing(null);
      refresh();
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.del(`/transactions/${id}`),
    onSuccess: () => {
      setMessage("Transaction deleted.");
      refresh();
    },
  });

  const rows = useMemo(() => {
    const all = query.data?.transactions ?? [];
    const needle = search.trim().toLowerCase();
    return all.filter(
      (tx) =>
        (typeFilter === "all" || tx.type === typeFilter) &&
        (!needle || `${tx.description ?? ""} ${tx.category ?? ""}`.toLowerCase().includes(needle)),
    );
  }, [query.data, search, typeFilter]);

  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  const { transactions, categories } = query.data;
  const income = rows.filter((t) => t.type === "income").reduce((s, t) => s + (t.amount ?? 0), 0);
  const spend = rows.filter((t) => t.type === "expense").reduce((s, t) => s + (t.amount ?? 0), 0);

  return (
    <>
      <PageHeader
        title="Transactions"
        caption="Your private ledger. Every page in FinSight reads from these rows."
        actions={
          <>
            <button type="button" className={ui.button} onClick={() => setParams(showImport ? {} : { import: "1" })}>
              <Icon name="upload" /> Import CSV
            </button>
            <a className={ui.button} href="/api/transactions/export">
              <Icon name="download" /> Export
            </a>
            <button type="button" className={ui.primary} onClick={() => setParams(showAdd ? {} : { add: "1" })}>
              <Icon name="plus" /> Add transaction
            </button>
          </>
        }
      />
      {message && <Notice kind="success">{message}</Notice>}

      {showAdd && (
        <Section title="Add a transaction">
          <Card>
            <TransactionForm categories={categories} initial={EMPTY} submitLabel="Add transaction" onSubmit={(d) => create.mutate(d)} onCancel={() => setParams({})} pending={create.isPending} error={create.error} />
          </Card>
        </Section>
      )}
      {showImport && (
        <Section title="Import transactions">
          <Card>
            <ImportPanel
              onDone={(count) => {
                setMessage(`Imported ${count.toLocaleString()} transactions.`);
                setParams({});
                refresh();
              }}
            />
          </Card>
        </Section>
      )}
      {editing && (
        <Section title="Edit transaction">
          <Card>
            <TransactionForm
              key={editing.transaction_id}
              categories={categories}
              initial={{ date: editing.date ?? todayIso(), type: editing.type ?? "expense", category: editing.category ?? "", amount: String(editing.amount ?? ""), description: editing.description ?? "" }}
              submitLabel="Save changes"
              onSubmit={(d) => update.mutate(d)}
              onCancel={() => setEditing(null)}
              pending={update.isPending}
              error={update.error}
            />
          </Card>
        </Section>
      )}

      <Section title={`Ledger · ${transactions.length.toLocaleString()} rows`}>
        <div className={ui.actions} style={{ marginBottom: 12 }}>
          <input className={ui.input} style={{ maxWidth: 320 }} type="search" placeholder="Search description or category" aria-label="Search transactions" value={search} onChange={(e) => setSearch(e.target.value)} />
          <select className={ui.input} style={{ maxWidth: 160 }} aria-label="Filter by type" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value as typeof typeFilter)}>
            <option value="all">All types</option>
            <option value="income">Income</option>
            <option value="expense">Expenses</option>
          </select>
          <span className={ui.muted}>
            {rows.length.toLocaleString()} shown · income {money(income)} · spending {money(spend)}
          </span>
        </div>
        {remove.isError && <Notice kind="error">{errorText(remove.error)}</Notice>}
        <DataTable<Transaction & Record<string, unknown>>
          scroll
          cardsOnMobile
          caption="Transactions"
          rows={rows as (Transaction & Record<string, unknown>)[]}
          empty={transactions.length ? "No transactions match these filters." : "No transactions yet. Add one, import a CSV, or load the example data in Settings."}
          columns={[
            { key: "date", label: "Date", format: "date", mobile: "meta" },
            { key: "description", label: "Description", mobile: "primary" },
            { key: "category", label: "Category", mobile: "meta" },
            { key: "type", label: "Type", mobile: "meta", render: (r) => <span className={r.type === "income" ? ui.badgeGood : ui.badge}>{r.type ?? "—"}</span> },
            {
              key: "amount",
              label: "Amount",
              format: "money",
              mobile: "value",
              render: (r) => (r.amount === null ? "—" : <span className={r.type === "income" ? ui.up : undefined}>{`${r.type === "income" ? "+" : "−"}${money(r.amount)}`}</span>),
            },
            {
              key: "actions",
              label: "",
              mobile: "actions",
              render: (r) => (
                <span className={ui.actions} style={{ flexWrap: "nowrap" }}>
                  <button type="button" className={`${ui.ghost} ${ui.small}`} aria-label={`Edit ${r.description ?? "transaction"}`} onClick={() => { setEditing(r); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
                    <Icon name="edit" size={16} />
                  </button>
                  <button
                    type="button"
                    className={`${ui.ghost} ${ui.small}`}
                    aria-label={`Delete ${r.description ?? "transaction"}`}
                    onClick={() => window.confirm(`Delete "${r.description ?? "this transaction"}" (${money(r.amount)})? This cannot be undone.`) && remove.mutate(r.transaction_id)}
                  >
                    <Icon name="trash" size={16} />
                  </button>
                </span>
              ),
            },
          ]}
        />
      </Section>
    </>
  );
}
