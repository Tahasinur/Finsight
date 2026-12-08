import { lazy, Suspense, useEffect, type ComponentType, type ReactElement } from "react";
import { AuthPage } from "./pages/AuthPage";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { useMe } from "./auth";
import { AppShell } from "./components/AppShell";
import { ErrorState, Loading, Notice, PageHeader } from "./components/ui";
import ui from "./components/ui.module.css";
import { pageBySlug, resolveSlug } from "./nav";

const AdminConsole = lazy(() => import("./pages/AdminConsole").then((m) => ({ default: m.AdminConsole })));
const BudgetHelper = lazy(() => import("./pages/BudgetHelper").then((m) => ({ default: m.BudgetHelper })));
const CleanMyData = lazy(() => import("./pages/CleanMyData").then((m) => ({ default: m.CleanMyData })));
const FinSightAI = lazy(() => import("./pages/FinSightAI").then((m) => ({ default: m.FinSightAI })));
const Goals = lazy(() => import("./pages/Goals").then((m) => ({ default: m.Goals })));
const ModelEvaluation = lazy(() => import("./pages/ModelEvaluation").then((m) => ({ default: m.ModelEvaluation })));
const MoneyRules = lazy(() => import("./pages/MoneyRules").then((m) => ({ default: m.MoneyRules })));
const Overview = lazy(() => import("./pages/Overview").then((m) => ({ default: m.Overview })));
const Profile = lazy(() => import("./pages/Profile").then((m) => ({ default: m.Profile })));
const RiskScore = lazy(() => import("./pages/RiskScore").then((m) => ({ default: m.RiskScore })));
const Settings = lazy(() => import("./pages/Settings").then((m) => ({ default: m.Settings })));
const ShouldIBuy = lazy(() => import("./pages/ShouldIBuy").then((m) => ({ default: m.ShouldIBuy })));
const SmartCategorization = lazy(() => import("./pages/SmartCategorization").then((m) => ({ default: m.SmartCategorization })));
const SpendingProfile = lazy(() => import("./pages/SpendingProfile").then((m) => ({ default: m.SpendingProfile })));
const Transactions = lazy(() => import("./pages/Transactions").then((m) => ({ default: m.Transactions })));
const UnusualTransactions = lazy(() => import("./pages/UnusualTransactions").then((m) => ({ default: m.UnusualTransactions })));

const PAGES: Record<string, ComponentType> = {
  overview: Overview,
  transactions: Transactions,
  data: CleanMyData,
  spending: SpendingProfile,
  risk: RiskScore,
  unusual: UnusualTransactions,
  categorize: SmartCategorization,
  buy: ShouldIBuy,
  budget: BudgetHelper,
  rules: MoneyRules,
  goals: Goals,
  ai: FinSightAI,
  settings: Settings,
  profile: Profile,
  admin: AdminConsole,
  "model-evaluation": ModelEvaluation,
};

/** Keeps old links working: /?nav=model-lab → /model-evaluation, /dashboard → /overview. */
function LegacyRedirect() {
  const location = useLocation();
  const params = new URLSearchParams(location.search);
  const fromQuery = resolveSlug(params.get("nav"));
  const fromPath = resolveSlug(location.pathname.replace(/^\//, ""));
  params.delete("nav");
  params.delete("u");
  const rest = params.toString();
  return <Navigate to={`/${fromQuery ?? fromPath ?? "overview"}${rest ? `?${rest}` : ""}`} replace />;
}

function PageTitle({ slug }: { slug: string }) {
  useEffect(() => {
    const page = pageBySlug(slug);
    document.title = page ? `${page.label} · FinSight AI` : "FinSight AI";
  }, [slug]);
  return null;
}

function AdminOnly({ slug, isAdmin, children }: { slug: string; isAdmin: boolean; children: ReactElement }) {
  if (pageBySlug(slug)?.adminOnly && !isAdmin) {
    return (
      <>
        <PageHeader title={pageBySlug(slug)!.label} />
        <Notice kind="warning">That page is only available to administrators.</Notice>
      </>
    );
  }
  return children;
}

export function App() {
  const me = useMe();
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    if (me.data === null && !["/login", "/register"].includes(location.pathname)) {
      const next = location.pathname + location.search;
      navigate(`/login${next && next !== "/" ? `?next=${encodeURIComponent(next)}` : ""}`, { replace: true });
    }
  }, [me.data, location.pathname, location.search, navigate]);

  if (me.isPending) return <Loading label="Opening FinSight…" />;
  if (me.isError) {
    return (
      <div style={{ padding: 32 }}>
        <ErrorState error={me.error} />
        <p style={{ marginTop: 12 }}>
          FinSight could not reach its server.{" "}
          <button type="button" className={ui.button} onClick={() => me.refetch()} disabled={me.isFetching}>
            {me.isFetching ? "Trying again…" : "Try again"}
          </button>
        </p>
      </div>
    );
  }

  const user = me.data;
  if (!user) {
    return (
      <Routes>
        <Route path="/register" element={<AuthPage mode="register" />} />
        <Route path="*" element={<AuthPage mode="login" />} />
      </Routes>
    );
  }

  return (
    <Routes>
      <Route path="/login" element={<Navigate to="/overview" replace />} />
      <Route path="/register" element={<Navigate to="/overview" replace />} />
      <Route element={<AppShell user={user} />}>
        {Object.entries(PAGES).map(([slug, Page]) => (
          <Route
            key={slug}
            path={`/${slug}`}
            element={
              <AdminOnly slug={slug} isAdmin={user.role === "admin"}>
                <Suspense fallback={<Loading />}>
                  <PageTitle slug={slug} />
                  <Page />
                </Suspense>
              </AdminOnly>
            }
          />
        ))}
        <Route path="*" element={<LegacyRedirect />} />
      </Route>
    </Routes>
  );
}
