import { lazy, Suspense, useEffect, type ComponentType, type ReactElement } from "react";
import { AuthPage } from "./pages/AuthPage";
import { Landing } from "./pages/Landing";
import { Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { useMe } from "./auth";
import { AppShell } from "./components/AppShell";
import { ErrorState, Loading, Notice, PageHeader } from "./components/ui";
import ui from "./components/ui.module.css";
import { PAGE_TITLES, pageBySlug, resolveSlug } from "./nav";
import { PAGE_LOADERS } from "./routes";

const PAGES: Record<string, ComponentType> = Object.fromEntries(Object.entries(PAGE_LOADERS).map(([slug, load]) => [slug, lazy(load)]));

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
    document.title = PAGE_TITLES[slug] ? `${PAGE_TITLES[slug]} · FinSight` : "FinSight";
  }, [slug]);
  return null;
}

function AdminOnly({ slug, isAdmin, children }: { slug: string; isAdmin: boolean; children: ReactElement }) {
  if (pageBySlug(slug)?.adminOnly && !isAdmin) {
    return (
      <>
        <PageHeader title={PAGE_TITLES[slug]} />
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
    if (me.data === null && !["/", "/login", "/register"].includes(location.pathname)) {
      const next = location.pathname + location.search;
      navigate(`/login${next && next !== "/" ? `?next=${encodeURIComponent(next)}` : ""}`, { replace: true });
    }
  }, [me.data, location.pathname, location.search, navigate]);

  if (me.isPending) return <Loading label="Opening FinSight" />;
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
        <Route path="/" element={<Landing />} />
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
