import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { DownloadPdf, Card, ErrorState, Loading, Notice, PageHeader, Pager, Segmented, ui, usePaged } from "../components/ui";
import styles from "./History.module.css";

interface Entry {
  id: string;
  type: "risk" | "purchase" | "budget" | "goals" | "rules";
  title: string;
  detail: string;
  created_at: string;
}

const KINDS: Record<Entry["type"], { label: string; to: string }> = {
  risk: { label: "Risk score", to: "/risk" },
  purchase: { label: "Purchase check", to: "/buy" },
  budget: { label: "Budget", to: "/budget" },
  goals: { label: "Goal plan", to: "/goals" },
  rules: { label: "Financial rules", to: "/rules" },
};

type Filter = "all" | Entry["type"];

/** The server stores UTC without a zone marker. */
function when(value: string): string {
  const date = new Date(`${value.replace(" ", "T")}Z`);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function History() {
  const [filter, setFilter] = useState<Filter>("all");
  const query = useQuery({ queryKey: ["history"], queryFn: () => api.get<{ entries: Entry[] }>("/history"), staleTime: 0 });
  const entries = (query.data?.entries ?? []).filter((entry) => filter === "all" || entry.type === filter);
  const pager = usePaged(entries, 20);
  const header = <PageHeader actions={<DownloadPdf href="summary.pdf" label="Download full report" />} title="Activity History" caption="Every result you have run, newest first. Download any of them as a PDF." />;

  if (query.isPending) return <>{header}<Loading /></>;
  if (query.isError) return <>{header}<ErrorState error={query.error} /></>;

  return (
    <>
      {header}
      <div className={styles.filters}>
        <Segmented<Filter>
          label="Show"
          value={filter}
          onChange={setFilter}
          options={[{ value: "all", label: "All" }, ...(Object.keys(KINDS) as Entry["type"][]).map((type) => ({ value: type, label: KINDS[type].label }))]}
        />
      </div>
      {entries.length === 0 ? (
        <Notice>Nothing here yet. Results appear after you run a risk score, a purchase check, a budget, a goal plan or a rule review.</Notice>
      ) : (
        <Card>
          <ul className={styles.list}>
            {pager.rows.map((entry) => (
              <li key={entry.id} className={styles.row}>
                <span className={ui.badge}>{KINDS[entry.type].label}</span>
                <div className={styles.text}>
                  <div className={styles.title}>{entry.title}</div>
                  <div className={ui.muted}>{entry.detail}</div>
                </div>
                <div className={styles.meta}>
                  <time>{when(entry.created_at)}</time>
                  <span className={styles.links}>
                    <Link to={KINDS[entry.type].to}>Open</Link>
                    <a href={`/api/reports/run/${entry.id}.pdf`} download>
                      PDF
                    </a>
                  </span>
                </div>
              </li>
            ))}
          </ul>
          <Pager {...pager} />
        </Card>
      )}
    </>
  );
}
