import { useId, useState, type ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { areaOf } from "../nav";
import { PageArt, type ArtKind } from "./PageArt";
import { errorText } from "../api/client";
import { money, number as fmtNumber, percent } from "../lib/format";
import { Icon } from "./Icon";
import s from "./ui.module.css";

export { s as ui };

export function PageHeader({ title, caption, eyebrow, actions }: { title: string; caption?: ReactNode; eyebrow?: string; actions?: ReactNode }) {
  const slug = useLocation().pathname.split("/")[1] ?? "";
  const kind: ArtKind = areaOf(slug)?.id ?? "overview";
  return (
    <header className={s.pageHeader} data-area={kind}>
      <div className={s.headerText}>
        {eyebrow && <div className={s.eyebrow}>{eyebrow}</div>}
        <h1 className={s.title}>{title}</h1>
        {caption && <p className={s.caption}>{caption}</p>}
        {actions && <div className={s.actions}>{actions}</div>}
      </div>
      <div className={s.headerArt}>
        <PageArt kind={kind} />
      </div>
    </header>
  );
}

export function Card({ title, subtitle, action, children, className }: { title?: ReactNode; subtitle?: ReactNode; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={className ? `${s.card} ${className}` : s.card}>
      {(title || action) && (
        <div className={s.cardHeader}>
          <div>
            {title && <h2 className={s.cardTitle}>{title}</h2>}
            {subtitle && <p className={s.cardSubtitle}>{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

/** A saved result as a PDF. The server names the file. */
export function DownloadPdf({ href, label = "Download PDF" }: { href: string; label?: string }) {
  return (
    <a className={`${s.button} ${s.small}`} href={`/api/reports/${href}`} download>
      <Icon name="download" size={16} /> {label}
    </a>
  );
}

export function Section({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <section className={s.section}>
      <div className={s.cardHeader}>
        <h2 className={s.sectionTitle}>{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export function Metric({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: ReactNode; tone?: "up" | "down" }) {
  return (
    <div className={s.metric}>
      <div className={s.metricLabel}>{label}</div>
      <div className={s.metricValue}>{value}</div>
      {hint && <div className={`${s.metricHint} ${tone ? s[tone] : ""}`}>{hint}</div>}
    </div>
  );
}

type NoticeKind = "info" | "warning" | "error" | "success";
const NOTICE_CLASS: Record<NoticeKind, string> = { info: s.noticeInfo, warning: s.noticeWarning, error: s.noticeError, success: s.noticeSuccess };

export function Notice({ kind = "info", children }: { kind?: NoticeKind; children: ReactNode }) {
  return (
    <div className={NOTICE_CLASS[kind]} role={kind === "error" ? "alert" : "status"}>
      <div>{children}</div>
    </div>
  );
}

export function ModelPlaceholder({ title, children, status = "Model not connected yet" }: { title: string; children: ReactNode; status?: string }) {
  return (
    <div className={s.placeholder} data-testid="model-placeholder">
      <span className={s.placeholderBadge}>{status}</span>
      <div className={s.placeholderTitle}>{title}</div>
      <div className={s.placeholderBody}>{children}</div>
    </div>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className={s.loading} role="status" aria-busy="true">
      <span className="visually-hidden">{label}</span>
      <span className={s.skeletonTitle} aria-hidden="true" />
      <span className={s.skeletonRow} aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <span className={s.skeletonBlock} aria-hidden="true" />
    </div>
  );
}

export function ErrorState({ error }: { error: unknown }) {
  return <Notice kind="error">{errorText(error)}</Notice>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className={s.empty}>{children}</div>;
}

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div className={s.field}>
      <label className={s.label} htmlFor={id}>
        {label}
      </label>
      {children(id)}
      {hint && <span className={s.hint}>{hint}</span>}
    </div>
  );
}

export function NumberField({ label, value, onChange, min = 0, max, hint }: { label: string; value: number; onChange: (value: number) => void; min?: number; max?: number; hint?: ReactNode }) {
  return (
    <Field label={label} hint={hint}>
      {(id) => (
        <input
          id={id}
          className={s.input}
          type="number"
          inputMode="decimal"
          step="any"
          min={min}
          max={max}
          value={Number.isFinite(value) ? value : ""}
          onChange={(event) => onChange(event.target.value === "" ? 0 : Number(event.target.value))}
        />
      )}
    </Field>
  );
}

export function Segmented<T extends string>({ options, value, onChange, label }: { options: { value: T; label: string }[]; value: T; onChange: (value: T) => void; label: string }) {
  return (
    <div className={s.segmented} role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          className={option.value === value ? s.segmentActive : s.segment}
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

/** Long lists are shown a page at a time, which keeps them quick to draw and easy to read. */
export function usePaged<T>(all: T[], size = 25) {
  const [page, setPage] = useState(0);
  const pages = Math.max(1, Math.ceil(all.length / size));
  const current = Math.min(page, pages - 1);
  return { rows: all.slice(current * size, current * size + size), page: current, pages, total: all.length, size, setPage };
}

export function Pager({ page, pages, total, size, setPage }: Omit<ReturnType<typeof usePaged>, "rows">) {
  if (pages <= 1) return null;
  return (
    <nav className={s.pager} aria-label="Table pages">
      <span className={s.pagerText}>
        {(page * size + 1).toLocaleString()}–{Math.min(total, (page + 1) * size).toLocaleString()} of {total.toLocaleString()}
      </span>
      <button type="button" className={`${s.button} ${s.small}`} disabled={page === 0} onClick={() => setPage(page - 1)}>
        Previous
      </button>
      <button type="button" className={`${s.button} ${s.small}`} disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>
        Next
      </button>
    </nav>
  );
}

export type ColumnFormat = "money" | "percent" | "number" | "decimal" | "date" | "month" | "text";

export interface Column<Row> {
  key: string;
  label: string;
  format?: ColumnFormat;
  render?: (row: Row) => ReactNode;
}

function formatCell(value: unknown, format: ColumnFormat | undefined): ReactNode {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") {
    if (format === "money") return money(value);
    if (format === "percent") return percent(value);
    if (format === "decimal") return fmtNumber(value, 2);
    if (format === "number") return fmtNumber(value);
    return Number.isInteger(value) ? fmtNumber(value) : fmtNumber(value, 3);
  }
  if (typeof value === "boolean") return value ? "Yes" : "No";
  const text = String(value);
  if (format === "date") return text.slice(0, 10);
  if (format === "month") return new Date(`${text.slice(0, 10)}T00:00:00`).toLocaleDateString("en-GB", { month: "short", year: "numeric" });
  return text;
}

const NUMERIC: ColumnFormat[] = ["money", "percent", "number", "decimal"];

function cellClass(format: ColumnFormat | undefined): string | undefined {
  if (format && NUMERIC.includes(format)) return s.num;
  if (format === "date" || format === "month") return s.nowrap;
  return undefined;
}

export function DataTable<Row extends Record<string, unknown>>({ columns, rows, empty = "Nothing to show yet.", scroll, caption }: { columns: Column<Row>[]; rows: Row[]; empty?: ReactNode; scroll?: boolean; caption?: string }) {
  const pager = usePaged(rows);
  if (!rows.length) return <Empty>{empty}</Empty>;
  return (
    <>
    <div className={`${s.tableWrap} ${scroll ? s.scrollTable : ""}`}>
      <table className={columns.length <= 7 ? `${s.table} ${s.stackable}` : `${s.table} ${s.pinned}`}>
        {caption && <caption className="visually-hidden">{caption}</caption>}
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.key} scope="col" className={cellClass(column.format)}>
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {pager.rows.map((row, index) => (
            <tr key={pager.page * pager.size + index}>
              {columns.map((column) => (
                <td key={column.key} data-label={column.label} className={cellClass(column.format)}>
                  {column.render ? column.render(row) : formatCell(row[column.key], column.format)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
    <Pager {...pager} />
    </>
  );
}

/** Generic table for backend frames whose columns are only known at runtime. */
export function FrameTable({ columns, rows, total, formats = {} }: { columns: string[]; rows: Record<string, unknown>[]; total: number; formats?: Record<string, ColumnFormat> }) {
  const guess = (name: string): ColumnFormat | undefined => {
    if (formats[name]) return formats[name];
    if (/^(date|month)$/.test(name)) return name === "month" ? "month" : "date";
    if (/amount|income|expenses|balance|burn_rate/.test(name)) return "money";
    if (/ratio|share/.test(name)) return "percent";
    return undefined;
  };
  return (
    <>
      <DataTable columns={columns.map((name) => ({ key: name, label: name.replace(/_/g, " "), format: guess(name) }))} rows={rows} scroll />
      {total > rows.length && <p className={s.tableNote}>Showing the first {rows.length.toLocaleString()} of {total.toLocaleString()} rows.</p>}
    </>
  );
}

export function StaleNotice({ stale, what }: { stale?: boolean; what: string }) {
  if (!stale) return null;
  return <Notice kind="warning">Your transactions changed since this {what} was run. Run it again for an up-to-date result.</Notice>;
}
