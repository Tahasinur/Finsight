import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { api, errorText } from "../api/client";
import type { Categories, Thresholds } from "../api/types";
import { Icon } from "../components/Icon";
import { Card, DataTable, ErrorState, Field, Loading, Notice, PageHeader, Section, Segmented, ui } from "../components/ui";
import { setThemePreference, THEME_OPTIONS, useTheme } from "../lib/theme";

interface SettingsData {
  preferences: { dashboard_period: string; initial_balance: number; overview_period: string };
  thresholds: Thresholds;
  categories: Categories;
  custom_categories: Categories;
  ledger_rows: number;
  module_status: { module: string; status: string; uses: string }[];
}

const PERIODS = ["This month", "Last 30 days", "Year to date"];
const SLIDERS: { key: keyof Thresholds; label: string; min: number; max: number; help: string }[] = [
  { key: "savings_low", label: "Minimum savings ratio alert", min: 1, max: 30, help: "Alerts when monthly savings fall below this share of income." },
  { key: "savings_healthy", label: "Healthy savings ratio target", min: 10, max: 50, help: "Positive note when savings reach this share." },
  { key: "discretionary", label: "Maximum optional-spending share", min: 5, max: 50, help: "Alerts when optional spending passes this share of expenses." },
  { key: "burn_rate_income", label: "Maximum 30-day spending pace vs income", min: 40, max: 120, help: "Alerts when estimated 30-day spending passes this share of income." },
  { key: "debt_income", label: "Maximum debt payments vs income", min: 5, max: 50, help: "Alerts when debt payments pass this share of income." },
];

export function Settings() {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["settings"], queryFn: () => api.get<SettingsData>("/settings") });
  const [period, setPeriod] = useState("This month");
  const [thresholds, setThresholds] = useState<Thresholds | null>(null);
  const [category, setCategory] = useState({ name: "", category_type: "expense" });
  const [replaceLedger, setReplaceLedger] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const theme = useTheme();

  useEffect(() => {
    if (query.data) {
      setPeriod(PERIODS.includes(query.data.preferences.dashboard_period) ? query.data.preferences.dashboard_period : "This month");
      setThresholds(query.data.thresholds);
    }
  }, [query.data?.preferences, query.data?.thresholds]);

  const done = (text: string) => {
    setMessage(text);
    client.invalidateQueries();
  };
  const savePeriod = useMutation({ mutationFn: () => api.put("/settings/preferences", { dashboard_period: period }), onSuccess: () => done("Your Overview default period was saved.") });
  const saveThresholds = useMutation({ mutationFn: () => api.put("/settings/thresholds", thresholds), onSuccess: () => done("Rule thresholds updated. Money Rules will use them on its next check.") });
  const addCategory = useMutation({
    mutationFn: () => api.post("/settings/categories", category),
    onSuccess: () => {
      done(`Added the ${category.category_type} category "${category.name.trim()}".`);
      setCategory((c) => ({ ...c, name: "" }));
    },
  });
  const removeCategory = useMutation({ mutationFn: (name: string) => api.del(`/settings/categories/${encodeURIComponent(name)}`), onSuccess: () => done("Category deleted.") });
  const loadDemo = useMutation({
    mutationFn: () => api.post<{ ledger_rows: number }>("/settings/demo-data"),
    onSuccess: (r) => {
      setReplaceLedger(false);
      done(`Your ledger now holds the ${r.ledger_rows.toLocaleString()} example transactions.`);
    },
  });
  const clearAll = useMutation({
    mutationFn: () => api.del("/settings/data"),
    onSuccess: () => {
      setConfirmClear(false);
      done("Your financial data was cleared. Your account is still active.");
    },
  });

  if (query.isPending || !thresholds) return query.isError ? <ErrorState error={query.error} /> : <Loading />;
  const data = query.data!;
  const anyError = [savePeriod, saveThresholds, addCategory, removeCategory, loadDemo, clearAll].find((m) => m.isError)?.error;
  const custom = [...data.custom_categories.income.map((name) => ({ name, type: "Income" })), ...data.custom_categories.expense.map((name) => ({ name, type: "Expense" }))];

  return (
    <>
      <PageHeader title="Settings" caption="Personal preferences, custom categories, rule thresholds and data controls." />
      {message && <Notice kind="success">{message}</Notice>}
      {anyError ? <Notice kind="error">{errorText(anyError)}</Notice> : null}

      <Section title="Appearance">
        <Card title="Theme" subtitle="System follows your device's light or dark setting. The choice is saved on this device.">
          <Segmented label="Theme" options={THEME_OPTIONS} value={theme.preference} onChange={setThemePreference} />
        </Card>
      </Section>
      <Section title="Preferences">
        <Card>
          <form
            className={ui.form}
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              savePeriod.mutate();
            }}
          >
            <div style={{ maxWidth: 320 }}>
              <Field label="Overview default period" hint="The period the Overview opens with. Currency is USD throughout.">
                {(id) => (
                  <select id={id} className={ui.input} value={period} onChange={(e) => setPeriod(e.target.value)}>
                    {PERIODS.map((p) => (
                      <option key={p}>{p}</option>
                    ))}
                  </select>
                )}
              </Field>
            </div>
            <div className={ui.actions}>
              <button type="submit" className={ui.primary} disabled={savePeriod.isPending}>
                Save preferences
              </button>
            </div>
          </form>
        </Card>
      </Section>

      <Section title="Custom categories">
        <div className={ui.grid2}>
          <Card title="Add a category">
            <form
              className={ui.form}
              onSubmit={(e: FormEvent) => {
                e.preventDefault();
                addCategory.mutate();
              }}
            >
              <Field label="Category name">{(id) => <input id={id} className={ui.input} maxLength={50} placeholder="e.g. Pet Care" value={category.name} onChange={(e) => setCategory((c) => ({ ...c, name: e.target.value }))} />}</Field>
              <Field label="Type">
                {(id) => (
                  <select id={id} className={ui.input} value={category.category_type} onChange={(e) => setCategory((c) => ({ ...c, category_type: e.target.value }))}>
                    <option value="expense">Expense</option>
                    <option value="income">Income</option>
                  </select>
                )}
              </Field>
              <div className={ui.actions}>
                <button type="submit" className={ui.primary} disabled={!category.name.trim() || addCategory.isPending}>
                  Add category
                </button>
              </div>
            </form>
          </Card>
          <Card title="Your custom categories">
            <DataTable
              rows={custom}
              empty="No custom categories yet. All default categories are active."
              columns={[
                { key: "name", label: "Name" },
                { key: "type", label: "Type" },
                {
                  key: "delete",
                  label: "",
                  render: (r) => (
                    <button type="button" className={`${ui.ghost} ${ui.small}`} aria-label={`Delete ${r.name}`} onClick={() => removeCategory.mutate(String(r.name))}>
                      <Icon name="trash" size={16} />
                    </button>
                  ),
                },
              ]}
            />
          </Card>
        </div>
      </Section>

      <Section title="Money Rules thresholds">
        <Card>
          <form
            className={ui.form}
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              saveThresholds.mutate();
            }}
          >
            <div className={ui.fieldRow}>
              {SLIDERS.map((slider) => {
                const value = Math.round(thresholds[slider.key] * 100);
                return (
                  <Field key={slider.key} label={`${slider.label}: ${value}%`} hint={slider.help}>
                    {(id) => <input id={id} className={ui.range} type="range" min={slider.min} max={slider.max} value={value} onChange={(e) => setThresholds((t) => (t ? { ...t, [slider.key]: Number(e.target.value) / 100 } : t))} />}
                  </Field>
                );
              })}
            </div>
            <div className={ui.actions}>
              <button type="submit" className={ui.primary} disabled={saveThresholds.isPending}>
                Save thresholds
              </button>
            </div>
          </form>
        </Card>
      </Section>

      <div className={ui.grid2} style={{ marginTop: 28 }}>
        <Card title="Example data" subtitle="The bundled sample is illustrative only and is copied into your private ledger only when you choose.">
          {data.ledger_rows > 0 && (
            <label className={ui.checkbox} style={{ marginBottom: 12 }}>
              <input type="checkbox" checked={replaceLedger} onChange={(e) => setReplaceLedger(e.target.checked)} />
              Replace my {data.ledger_rows.toLocaleString()} transactions with the example ledger
            </label>
          )}
          <div className={ui.actions}>
            <button type="button" className={ui.primary} disabled={(data.ledger_rows > 0 && !replaceLedger) || loadDemo.isPending} onClick={() => loadDemo.mutate()}>
              Load example data
            </button>
          </div>
        </Card>
        <Card title="Privacy" subtitle="FinSight stores your account, goals, preferences and transactions locally. It does not connect to banks or send transactions to a cloud service.">
          <a className={ui.button} href="/api/settings/export">
            <Icon name="download" /> Export my data
          </a>
        </Card>
      </div>

      <Section title="Module status">
        <DataTable rows={data.module_status} columns={[{ key: "module", label: "Module" }, { key: "status", label: "Status" }, { key: "uses", label: "Uses" }]} />
      </Section>

      <Section title="Clear all my financial data">
        <Card>
          <p className={ui.muted} style={{ marginBottom: 12 }}>
            This clears your transactions, goals, saved preferences and profile picture. It keeps your login.
          </p>
          <label className={ui.checkbox} style={{ marginBottom: 12 }}>
            <input type="checkbox" checked={confirmClear} onChange={(e) => setConfirmClear(e.target.checked)} />I understand this cannot be undone
          </label>
          <div className={ui.actions}>
            <button type="button" className={ui.danger} disabled={!confirmClear || clearAll.isPending} onClick={() => clearAll.mutate()}>
              Clear all my data
            </button>
          </div>
        </Card>
      </Section>
    </>
  );
}
