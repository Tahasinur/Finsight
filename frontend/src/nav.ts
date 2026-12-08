// Sidebar layout (option A). Slugs match the old Streamlit ?nav= values so links keep working.

export type IconName =
  | "home"
  | "list"
  | "broom"
  | "pie"
  | "gauge"
  | "alert"
  | "tag"
  | "cart"
  | "wallet"
  | "rules"
  | "flag"
  | "spark"
  | "gear"
  | "user"
  | "shield"
  | "chart";

export interface NavPage {
  slug: string;
  label: string;
  icon: IconName;
  section: string;
  adminOnly?: boolean;
  placeholder?: boolean;
}

export const NAV_PAGES: NavPage[] = [
  { slug: "overview", label: "Overview", icon: "home", section: "Workspace" },
  { slug: "transactions", label: "Transactions", icon: "list", section: "Workspace" },
  { slug: "data", label: "Clean My Data", icon: "broom", section: "Workspace" },
  { slug: "spending", label: "Spending Profile", icon: "pie", section: "Insights", placeholder: true },
  { slug: "risk", label: "Risk Score", icon: "gauge", section: "Insights", placeholder: true },
  { slug: "unusual", label: "Unusual Transactions", icon: "alert", section: "Insights", placeholder: true },
  { slug: "categorize", label: "Smart Categorization", icon: "tag", section: "Insights", placeholder: true },
  { slug: "buy", label: "Should I Buy This?", icon: "cart", section: "Plan & decide" },
  { slug: "budget", label: "Budget Helper", icon: "wallet", section: "Plan & decide" },
  { slug: "rules", label: "Money Rules", icon: "rules", section: "Plan & decide" },
  { slug: "goals", label: "Goals", icon: "flag", section: "Plan & decide" },
  { slug: "ai", label: "FinSight AI", icon: "spark", section: "FinSight AI" },
  { slug: "settings", label: "Settings", icon: "gear", section: "Account" },
  { slug: "profile", label: "Profile", icon: "user", section: "Account" },
  { slug: "admin", label: "Admin Console", icon: "shield", section: "Admin", adminOnly: true },
  { slug: "model-evaluation", label: "Model Evaluation", icon: "chart", section: "Admin", adminOnly: true },
];

export const PAGE_ALIASES: Record<string, string> = {
  dashboard: "overview",
  "spending-insights": "spending",
  "spending-profile": "spending",
  goal: "goals",
  summary: "ai",
  "model-lab": "model-evaluation",
  "data-processing": "data",
  clean: "data",
};

export function resolveSlug(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const slug = raw.trim().toLowerCase();
  const resolved = PAGE_ALIASES[slug] ?? slug;
  return NAV_PAGES.some((page) => page.slug === resolved) ? resolved : null;
}

export function pageBySlug(slug: string): NavPage | undefined {
  return NAV_PAGES.find((page) => page.slug === slug);
}

export function sections(isAdmin: boolean): { title: string; pages: NavPage[] }[] {
  const grouped: { title: string; pages: NavPage[] }[] = [];
  for (const page of NAV_PAGES) {
    if (page.adminOnly && !isAdmin) continue;
    const last = grouped[grouped.length - 1];
    if (last && last.title === page.section) last.pages.push(page);
    else grouped.push({ title: page.section, pages: [page] });
  }
  return grouped;
}
