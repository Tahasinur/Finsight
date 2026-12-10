import type { QueryClient } from "@tanstack/react-query";
import type { ComponentType } from "react";
import { api } from "./api/client";

type Loader = () => Promise<{ default: ComponentType }>;

export const PAGE_LOADERS: Record<string, Loader> = {
  overview: () => import("./pages/Overview").then((m) => ({ default: m.Overview })),
  transactions: () => import("./pages/Transactions").then((m) => ({ default: m.Transactions })),
  data: () => import("./pages/CleanMyData").then((m) => ({ default: m.CleanMyData })),
  spending: () => import("./pages/SpendingProfile").then((m) => ({ default: m.SpendingProfile })),
  risk: () => import("./pages/RiskScore").then((m) => ({ default: m.RiskScore })),
  unusual: () => import("./pages/UnusualTransactions").then((m) => ({ default: m.UnusualTransactions })),
  categorize: () => import("./pages/SmartCategorization").then((m) => ({ default: m.SmartCategorization })),
  buy: () => import("./pages/ShouldIBuy").then((m) => ({ default: m.ShouldIBuy })),
  budget: () => import("./pages/BudgetHelper").then((m) => ({ default: m.BudgetHelper })),
  rules: () => import("./pages/MoneyRules").then((m) => ({ default: m.MoneyRules })),
  goals: () => import("./pages/Goals").then((m) => ({ default: m.Goals })),
  ai: () => import("./pages/FinSightAI").then((m) => ({ default: m.FinSightAI })),
  settings: () => import("./pages/Settings").then((m) => ({ default: m.Settings })),
  history: () => import("./pages/History").then((m) => ({ default: m.History })),
  profile: () => import("./pages/Profile").then((m) => ({ default: m.Profile })),
  admin: () => import("./pages/AdminConsole").then((m) => ({ default: m.AdminConsole })),
  "model-evaluation": () => import("./pages/ModelLab").then((m) => ({ default: m.ModelLab })),
};

// Query key and URL must match the useQuery call on each page.
const PAGE_DATA: Record<string, [readonly unknown[], string]> = {
  overview: [["overview", "default"], "/overview"],
  transactions: [["transactions"], "/transactions"],
  data: [["data-cleaning"], "/data/cleaning"],
  spending: [["spending"], "/insights/spending"],
  risk: [["risk-form"], "/insights/risk"],
  categorize: [["categorization"], "/insights/categorization"],
  buy: [["purchase"], "/plan/purchase"],
  budget: [["budget"], "/plan/budget"],
  rules: [["rules"], "/plan/rules"],
  goals: [["goals"], "/plan/goals"],
  ai: [["ai-brief"], "/ai/brief"],
  settings: [["settings"], "/settings"],
  profile: [["profile"], "/profile"],
  history: [["history"], "/history"],
  admin: [["admin-console"], "/admin/console"],
  "model-evaluation": [["model-lab"], "/admin/model-lab"],
};

/** Called when someone is about to open a page (hover, focus, touch). */
export function prefetchPage(client: QueryClient, slug: string): void {
  void PAGE_LOADERS[slug]?.().catch(() => undefined);
  const data = PAGE_DATA[slug];
  if (data) void client.prefetchQuery({ queryKey: data[0], queryFn: () => api.get(data[1]) });
}

/** Downloads page code in the background so the first visit to each page doesn't wait for it. */
export function preloadPages(slugs: string[]): () => void {
  const timer = window.setTimeout(() => slugs.forEach((slug) => void PAGE_LOADERS[slug]?.().catch(() => undefined)), 800);
  return () => window.clearTimeout(timer);
}
