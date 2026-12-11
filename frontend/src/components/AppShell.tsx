import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import type { User } from "../api/types";
import { useSignOut } from "../auth";
import { useAvatarVersion } from "../lib/avatar";
import { initials } from "../lib/format";
import { setThemePreference, useTheme } from "../lib/theme";
import { sections, type NavPage } from "../nav";
import { prefetchPage, preloadPages } from "../routes";
import styles from "./AppShell.module.css";
import { Icon } from "./Icon";

/** Nav sections shown as dropdown menus in the top bar; the rest are plain links or live in the account menu. */
const MENU_SECTIONS: Record<string, string> = { Insights: "Insights", "Plan & decide": "Plan" };
const ACCOUNT_SECTIONS = new Set(["Account", "Admin"]);

function Brand() {
  return (
    <NavLink to="/overview" className={styles.brand} aria-label="FinSight AI home">
      <svg className={styles.logo} viewBox="0 0 32 32" aria-hidden="true">
        <defs>
          <linearGradient id="fs-logo" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#34d399" />
            <stop offset="1" stopColor="#047857" />
          </linearGradient>
        </defs>
        <rect width="32" height="32" rx="9" fill="url(#fs-logo)" />
        <path d="M8 21.5l5.5-5.5 4 3.5L24 12" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="24" cy="12" r="2.2" fill="#fff" />
      </svg>
      <span className={styles.brandName}>
        FinSight<span> AI</span>
      </span>
    </NavLink>
  );
}

function Avatar({ user }: { user: User }) {
  const avatarVersion = useAvatarVersion();
  return (
    <span className={styles.avatar}>
      {user.has_avatar ? <img src={`/api/profile/avatar?v=${user.user_id}-${avatarVersion}`} alt="" /> : initials(user.display_name)}
    </span>
  );
}

/** One-tap switch between light and dark; Settings also offers "System". */
function ThemeToggle() {
  const { resolved } = useTheme();
  const next = resolved === "dark" ? "light" : "dark";
  return (
    <button type="button" className={styles.themeButton} onClick={() => setThemePreference(next)} aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`}>
      <Icon name={resolved === "dark" ? "sun" : "moon"} size={18} />
    </button>
  );
}

function PreviewTag({ page }: { page: NavPage }) {
  return page.placeholder ? <span className={styles.previewTag}>Preview</span> : null;
}

/** A disclosure menu: button + panel of links. Closes on outside click, Escape and navigation. */
function Menu({ id, label, active, open, onToggle, onClose, align = "start", trigger, children }: {
  id: string;
  label: string;
  active?: boolean;
  open: boolean;
  onToggle: () => void;
  onClose: () => void;
  align?: "start" | "end";
  trigger?: ReactNode;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onDown = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) onClose();
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
        ref.current?.querySelector<HTMLButtonElement>("button")?.focus();
      }
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open, onClose]);

  return (
    <div className={styles.menu} ref={ref}>
      <button
        type="button"
        className={trigger ? styles.avatarButton : active ? styles.pillActive : styles.pill}
        aria-expanded={open}
        aria-controls={id}
        aria-label={trigger ? label : undefined}
        onClick={onToggle}
      >
        {trigger ?? (
          <>
            {label}
            <svg className={styles.chevron} width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
              <path d="M3 4.5 6 7.5 9 4.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </>
        )}
      </button>
      {open && (
        <div id={id} className={`${styles.panel} ${align === "end" ? styles.panelEnd : ""}`}>
          {children}
        </div>
      )}
    </div>
  );
}

export function AppShell({ user }: { user: User }) {
  const [drawer, setDrawer] = useState(false);
  const [openMenu, setOpenMenu] = useState<string | null>(null);
  const location = useLocation();
  const navigate = useNavigate();
  const signOut = useSignOut();
  const drawerRef = useRef<HTMLDivElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const client = useQueryClient();
  const isAdmin = user.role === "admin";

  const all = sections(isAdmin);
  const currentSlug = location.pathname.replace(/^\//, "").split("/")[0];
  const primary = all.filter((section) => !ACCOUNT_SECTIONS.has(section.title));
  const account = all.filter((section) => ACCOUNT_SECTIONS.has(section.title)).flatMap((section) => section.pages);

  useEffect(() => {
    setDrawer(false);
    setOpenMenu(null);
    window.scrollTo(0, 0);
  }, [location.pathname]);

  // Load every page's code in the background so switching pages never waits on a chunk.
  useEffect(() => preloadPages(sections(isAdmin).flatMap((section) => section.pages.map((page) => page.slug))), [isAdmin]);

  // Mobile drawer: Escape closes it, focus moves in on open and back to the menu button on close.
  useEffect(() => {
    if (!drawer) return;
    drawerRef.current?.querySelector<HTMLElement>("a, button")?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDrawer(false);
    };
    document.addEventListener("keydown", onKey);
    const button = menuButtonRef.current;
    return () => {
      document.removeEventListener("keydown", onKey);
      button?.focus();
    };
  }, [drawer]);

  const handleSignOut = () => signOut.mutate(undefined, { onSuccess: () => navigate("/login", { replace: true }) });
  const toggle = (name: string) => setOpenMenu((current) => (current === name ? null : name));
  const close = () => setOpenMenu(null);
  // Fetch a page's data on hover or keyboard focus, before the click lands.
  const prefetch = (slug: string) => ({ onPointerEnter: () => prefetchPage(client, slug), onFocus: () => prefetchPage(client, slug) });

  return (
    <div className={styles.frame}>
      <a href="#main" className={styles.skip}>
        Skip to content
      </a>
      <header className={styles.topbar}>
        <Brand />

        <nav className={styles.nav} aria-label="Main navigation">
          {primary.map((section) => {
            const menuLabel = MENU_SECTIONS[section.title];
            if (!menuLabel) {
              return section.pages.map((page) => (
                <NavLink key={page.slug} to={`/${page.slug}`} {...prefetch(page.slug)} className={({ isActive }) => (isActive ? styles.pillActive : styles.pill)}>
                  {page.label}
                </NavLink>
              ));
            }
            const active = section.pages.some((page) => page.slug === currentSlug);
            return (
              <Menu key={section.title} id={`menu-${menuLabel}`} label={menuLabel} active={active} open={openMenu === menuLabel} onToggle={() => toggle(menuLabel)} onClose={close}>
                {section.pages.map((page) => (
                  <NavLink key={page.slug} to={`/${page.slug}`} {...prefetch(page.slug)} className={({ isActive }) => (isActive ? styles.itemActive : styles.item)}>
                    <span className={styles.itemIcon}>
                      <Icon name={page.icon} size={17} />
                    </span>
                    {page.label}
                    <PreviewTag page={page} />
                  </NavLink>
                ))}
              </Menu>
            );
          })}
        </nav>

        <div className={styles.tools}>
          <ThemeToggle />
          <Menu
            id="menu-account"
            label={`Account menu for ${user.display_name}`}
            open={openMenu === "account"}
            onToggle={() => toggle("account")}
            onClose={close}
            align="end"
            trigger={<Avatar user={user} />}
          >
            <div className={styles.who}>
              <div className={styles.whoName}>{user.display_name}</div>
              <div className={styles.whoRole}>{user.role}</div>
            </div>
            {account.map((page) => (
              <NavLink key={page.slug} to={`/${page.slug}`} {...prefetch(page.slug)} className={({ isActive }) => (isActive ? styles.itemActive : styles.item)}>
                <span className={styles.itemIcon}>
                  <Icon name={page.icon} size={17} />
                </span>
                {page.label}
              </NavLink>
            ))}
            <button type="button" className={styles.item} onClick={handleSignOut} disabled={signOut.isPending}>
              <span className={styles.itemIcon}>
                <Icon name="logout" size={17} />
              </span>
              Sign out
            </button>
          </Menu>
          <button
            ref={menuButtonRef}
            type="button"
            className={styles.menuButton}
            onClick={() => setDrawer(true)}
            aria-label="Open menu"
            aria-expanded={drawer}
            aria-controls="mobile-nav"
          >
            <Icon name="menu" />
          </button>
        </div>
      </header>

      {drawer && (
        <>
          <div className={styles.backdrop} onClick={() => setDrawer(false)} aria-hidden="true" />
          <div id="mobile-nav" className={styles.drawer} ref={drawerRef} role="dialog" aria-modal="true" aria-label="Menu">
            <div className={styles.drawerHead}>
              <Brand />
              <button type="button" className={styles.closeButton} onClick={() => setDrawer(false)} aria-label="Close menu">
                <Icon name="close" />
              </button>
            </div>
            {all.map((section) => (
              <div key={section.title} role="group" aria-label={section.title}>
                <div className={styles.drawerTitle}>{section.title}</div>
                {section.pages.map((page) => (
                  <NavLink key={page.slug} to={`/${page.slug}`} {...prefetch(page.slug)} className={({ isActive }) => (isActive ? styles.itemActive : styles.item)}>
                    <span className={styles.itemIcon}>
                      <Icon name={page.icon} size={17} />
                    </span>
                    {page.label}
                    <PreviewTag page={page} />
                  </NavLink>
                ))}
              </div>
            ))}
            <button type="button" className={styles.item} onClick={handleSignOut} disabled={signOut.isPending}>
              <span className={styles.itemIcon}>
                <Icon name="logout" size={17} />
              </span>
              Sign out
            </button>
          </div>
        </>
      )}

      <main className={styles.main} id="main" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}
