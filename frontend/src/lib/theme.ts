/**
 * Light / dark theme. The choice is per device (localStorage), like the
 * mobile app; "system" follows the operating system's setting.
 * index.html applies the saved theme before first paint to avoid a flash.
 */
import { useSyncExternalStore } from "react";

export type ThemePreference = "system" | "light" | "dark";
export type ResolvedTheme = "light" | "dark";

export const THEME_KEY = "finsight-theme";
export const THEME_OPTIONS: { value: ThemePreference; label: string }[] = [
  { value: "system", label: "System" },
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
];
const META_COLOR: Record<ResolvedTheme, string> = { light: "#F3F3F2", dark: "#141416" };

const listeners = new Set<() => void>();
const darkQuery = typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

function readPreference(): ThemePreference {
  try {
    const saved = localStorage.getItem(THEME_KEY);
    return saved === "light" || saved === "dark" ? saved : "system";
  } catch {
    return "system";
  }
}

export function resolveTheme(preference: ThemePreference): ResolvedTheme {
  if (preference !== "system") return preference;
  return darkQuery?.matches ? "dark" : "light";
}

function apply(preference: ThemePreference) {
  const resolved = resolveTheme(preference);
  document.documentElement.dataset.theme = resolved;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", META_COLOR[resolved]);
}

let current = readPreference();

export function setThemePreference(preference: ThemePreference) {
  try {
    if (preference === "system") localStorage.removeItem(THEME_KEY);
    else localStorage.setItem(THEME_KEY, preference);
  } catch {
    // Storage blocked: the choice still applies for this visit.
  }
  current = preference;
  apply(preference);
  listeners.forEach((notify) => notify());
}

darkQuery?.addEventListener("change", () => {
  if (current !== "system") return;
  apply(current);
  listeners.forEach((notify) => notify());
});

function subscribe(notify: () => void) {
  listeners.add(notify);
  return () => {
    listeners.delete(notify);
  };
}

/** The saved preference and the theme actually showing. */
export function useTheme(): { preference: ThemePreference; resolved: ResolvedTheme } {
  const preference = useSyncExternalStore(subscribe, () => current);
  const resolved = useSyncExternalStore(subscribe, () => resolveTheme(current));
  return { preference, resolved };
}
