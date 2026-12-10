// Information architecture: a few areas in the menu, related pages as tabs inside each.
// Slugs are the URLs, so old links keep working when a page moves between areas.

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
  | "chart"
  | "clock";

export interface NavPage {
  slug: string;
  label: string;
  adminOnly?: boolean;
}

export interface Area {
  id: "overview" | "transactions" | "insights" | "planning" | "account" | "admin";
  label: string;
  icon: IconName;
  pages: NavPage[];
  adminOnly?: boolean;
}

export const AREAS: Area[] = [
  { id: "overview", label: "Overview", icon: "home", pages: [{ slug: "overview", label: "Overview" }] },
  {
    id: "transactions",
    label: "Transactions",
    icon: "list",
    pages: [
      { slug: "transactions", label: "Ledger" },
      { slug: "categorize", label: "Categorization" },
      { slug: "unusual", label: "Unusual activity" },
      { slug: "data", label: "Data preparation" },
    ],
  },
  {
    id: "insights",
    label: "Insights",
    icon: "chart",
    pages: [
      { slug: "risk", label: "Risk score" },
      { slug: "spending", label: "Spending profile" },
      { slug: "ai", label: "Financial brief" },
    ],
  },
  {
    id: "planning",
    label: "Planning",
    icon: "flag",
    pages: [
      { slug: "buy", label: "Purchase check" },
      { slug: "budget", label: "Budget" },
      { slug: "goals", label: "Goals" },
      { slug: "rules", label: "Financial rules" },
    ],
  },
  {
    id: "account",
    label: "Account",
    icon: "user",
    pages: [
      { slug: "profile", label: "Profile" },
      { slug: "settings", label: "Settings" },
      { slug: "history", label: "Activity history" },
    ],
  },
  {
    id: "admin",
    label: "Admin",
    icon: "shield",
    adminOnly: true,
    pages: [
      { slug: "admin", label: "Console", adminOnly: true },
      { slug: "model-evaluation", label: "Model Lab", adminOnly: true },
    ],
  },
];

export const NAV_PAGES: NavPage[] = AREAS.flatMap((area) => area.pages);

/** Page headings and browser tab titles. */
export const PAGE_TITLES: Record<string, string> = {
  overview: "Overview",
  transactions: "Transactions",
  categorize: "Categorization",
  unusual: "Unusual Activity",
  data: "Data Preparation",
  risk: "Risk Score",
  spending: "Spending Profile",
  ai: "Financial Brief",
  buy: "Purchase Check",
  budget: "Budget Planner",
  goals: "Goals",
  rules: "Financial Rules",
  profile: "Profile",
  settings: "Settings",
  history: "Activity History",
  admin: "Admin Console",
  "model-evaluation": "Model Lab",
};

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

export function areaOf(slug: string): Area | undefined {
  return AREAS.find((area) => area.pages.some((page) => page.slug === slug));
}

export function visibleAreas(isAdmin: boolean): Area[] {
  return AREAS.filter((area) => isAdmin || !area.adminOnly);
}
