import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import type { User } from "../api/types";
import { useSignOut } from "../auth";
import { useAvatarVersion } from "../lib/avatar";
import { initials } from "../lib/format";
import { areaOf, visibleAreas, type Area } from "../nav";
import { prefetchPage, preloadPages } from "../routes";
import styles from "./AppShell.module.css";
import { ErrorBoundary } from "./ErrorBoundary";
import { Icon, type AnyIcon } from "./Icon";
import { Logo, LogoMark } from "./Logo";

function Avatar({ user, version }: { user: User; version: number }) {
  return <span className={styles.avatar}>{user.has_avatar ? <img src={`/api/profile/avatar?v=${user.user_id}-${version}`} alt="" /> : initials(user.display_name)}</span>;
}

const MENU: { to: string; label: string; icon: AnyIcon }[] = [
  { to: "/profile", label: "Profile", icon: "user" },
  { to: "/settings", label: "Settings", icon: "gear" },
  { to: "/history", label: "Activity history", icon: "clock" },
];

/** The signed-in person's menu, opened from their picture. */
function AccountMenu({ user }: { user: User }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const version = useAvatarVersion();
  const location = useLocation();
  const navigate = useNavigate();
  const client = useQueryClient();
  const signOut = useSignOut();

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!open) return;
    box.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus();
    const onPointer = (event: PointerEvent) => !box.current?.contains(event.target as Node) && setOpen(false);
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        trigger.current?.focus();
      }
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const items = [...(box.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? [])];
        const at = items.indexOf(document.activeElement as HTMLElement);
        items[(at + (event.key === "ArrowDown" ? 1 : -1) + items.length) % items.length]?.focus();
      }
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className={styles.account} ref={box}>
      <button ref={trigger} type="button" className={styles.accountButton} aria-haspopup="menu" aria-expanded={open} aria-label="Account menu" onClick={() => setOpen((value) => !value)}>
        <Avatar user={user} version={version} />
        <span className={styles.accountName}>{user.display_name}</span>
        <Icon name="chevron" size={16} />
      </button>
      {open && (
        <div className={styles.menu} role="menu">
          <div className={styles.menuHead}>
            <div className={styles.menuName}>{user.display_name}</div>
            <div className={styles.menuEmail}>{user.email}</div>
          </div>
          {MENU.map((item) => (
            <Link key={item.to} to={item.to} role="menuitem" className={styles.menuItem} onPointerEnter={() => prefetchPage(client, item.to.slice(1))}>
              <Icon name={item.icon} size={16} />
              {item.label}
            </Link>
          ))}
          <button type="button" role="menuitem" className={styles.menuItem} disabled={signOut.isPending} onClick={() => signOut.mutate(undefined, { onSuccess: () => navigate("/login", { replace: true }) })}>
            <Icon name="logout" size={16} />
            Sign out
          </button>
        </div>
      )}
    </div>
  );
}

export function AppShell({ user }: { user: User }) {
  const location = useLocation();
  const client = useQueryClient();
  const isAdmin = user.role === "admin";
  const slug = location.pathname.split("/")[1] ?? "";
  const current = areaOf(slug);
  const areas = visibleAreas(isAdmin);
  const primary = areas.filter((area) => area.id !== "account");

  // Braces matter: scrollTo returns a Promise in recent browsers, and React would call it as a cleanup.
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);
  useEffect(() => preloadPages(visibleAreas(isAdmin).flatMap((area) => area.pages.map((page) => page.slug))), [isAdmin]);

  const areaLink = (area: Area, base: string, active: string) => {
    const first = area.pages[0].slug;
    return (
      <Link
        key={area.id}
        to={`/${first}`}
        className={current?.id === area.id ? active : base}
        aria-current={current?.id === area.id ? "page" : undefined}
        onPointerEnter={() => prefetchPage(client, first)}
        onFocus={() => prefetchPage(client, first)}
      >
        <Icon name={area.icon} />
        <span>{area.label}</span>
      </Link>
    );
  };

  return (
    <div className={styles.shell}>
      <a href="#main" className={styles.skip}>
        Skip to content
      </a>

      <aside className={styles.sidebar}>
        <Link to="/overview" className={styles.brand} aria-label="FinSight home">
          <Logo light animated />
        </Link>
        <nav className={styles.nav} aria-label="Main">
          {primary.map((area) => areaLink(area, styles.link, styles.active))}
        </nav>
        <p className={styles.footnote}>Educational guidance, not financial advice.</p>
      </aside>

      <div className={styles.column}>
        <header className={styles.topbar}>
          <Link to="/overview" className={styles.topBrand} aria-label="FinSight home">
            <LogoMark size={30} />
          </Link>
          <span className={styles.areaName}>{current?.label ?? "FinSight"}</span>
          <AccountMenu user={user} />
        </header>

        {current && current.pages.length > 1 && (
          <nav className={styles.tabs} aria-label={`${current.label} pages`}>
            {current.pages.map((page) => (
              <NavLink
                key={page.slug}
                to={`/${page.slug}`}
                className={({ isActive }) => (isActive ? styles.tabActive : styles.tab)}
                onPointerEnter={() => prefetchPage(client, page.slug)}
                onFocus={() => prefetchPage(client, page.slug)}
              >
                {page.label}
              </NavLink>
            ))}
          </nav>
        )}

        <main className={styles.main} id="main">
          <div className={styles.content} key={location.pathname}>
            <ErrorBoundary key={location.pathname}>
              <Outlet />
            </ErrorBoundary>
          </div>
        </main>
      </div>

      <nav className={styles.bottomNav} aria-label="Main">
        {primary.map((area) => areaLink(area, styles.bottomLink, styles.bottomActive))}
      </nav>
    </div>
  );
}
