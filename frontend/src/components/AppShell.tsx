import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { Overview, User } from "../api/types";
import { useSignOut } from "../auth";
import { initials } from "../lib/format";
import { sections } from "../nav";
import { prefetchPage, preloadPages } from "../routes";
import { useAvatarVersion } from "../lib/avatar";
import styles from "./AppShell.module.css";
import { Icon } from "./Icon";

function Brand() {
  return (
    <NavLink to="/overview" className={styles.brand} aria-label="FinSight AI home">
      <span className={styles.logo}>F</span>
      <span className={styles.brandName}>
        FinSight <span>AI</span>
      </span>
    </NavLink>
  );
}

export function AppShell({ user }: { user: User }) {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const signOut = useSignOut();
  const insight = useQuery({
    queryKey: ["overview", "Month"],
    queryFn: () => api.get<Overview>("/overview?period=Month"),
    select: (data) => data.insight,
  });

  const client = useQueryClient();
  const avatarVersion = useAvatarVersion();
  const isAdmin = user.role === "admin";

  useEffect(() => {
    setOpen(false);
    window.scrollTo(0, 0);
  }, [location.pathname]);

  useEffect(() => preloadPages(sections(isAdmin).flatMap((section) => section.pages.map((page) => page.slug))), [isAdmin]);

  // While the phone / tablet drawer is open: Escape closes it and the page behind stays still.
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [open]);

  const handleSignOut = () => signOut.mutate(undefined, { onSuccess: () => navigate("/login", { replace: true }) });

  return (
    <div className={styles.shell}>
      <div className={styles.topbar}>
        <Brand />
        <button type="button" className={styles.menuButton} onClick={() => setOpen((v) => !v)} aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open}>
          <Icon name={open ? "close" : "menu"} />
        </button>
      </div>
      {open && <div className={styles.backdrop} onClick={() => setOpen(false)} aria-hidden="true" />}

      <aside className={`${styles.sidebar} ${open ? styles.sidebarOpen : ""}`} aria-label="Main navigation">
        <Brand />
        <nav className={styles.nav}>
          {sections(isAdmin).map((section) => (
            <div key={section.title} role="group" aria-label={section.title}>
              <div className={styles.sectionTitle}>{section.title}</div>
              {section.pages.map((page) => (
                <NavLink
                  key={page.slug}
                  to={`/${page.slug}`}
                  title={page.label}
                  className={({ isActive }) => (isActive ? styles.active : styles.link)}
                  onPointerEnter={() => prefetchPage(client, page.slug)}
                  onFocus={() => prefetchPage(client, page.slug)}
                  onClick={() => setOpen(false)}
                >
                  <Icon name={page.icon} />
                  <span className={styles.linkText}>{page.label}</span>
                  {page.placeholder && <span className={styles.dot} title="Model not connected yet" aria-label="Model not connected yet" />}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        {insight.data && (
          <div className={styles.insight}>
            <div className={styles.insightTitle}>This month</div>
            {insight.data}
          </div>
        )}

        <div className={styles.userCard}>
          <div className={styles.avatar}>{user.has_avatar ? <img src={`/api/profile/avatar?v=${user.user_id}-${avatarVersion}`} alt="" /> : initials(user.display_name)}</div>
          <div className={styles.userText}>
            <div className={styles.userName}>{user.display_name}</div>
            <div className={styles.userRole}>{user.role}</div>
          </div>
          <button type="button" className={styles.signOut} onClick={handleSignOut} aria-label="Sign out" title="Sign out" disabled={signOut.isPending}>
            <Icon name="logout" />
          </button>
        </div>
      </aside>

      <main className={styles.main} id="main">
        <div className={styles.content}>
          <Outlet />
        </div>
      </main>
    </div>
  );
}
