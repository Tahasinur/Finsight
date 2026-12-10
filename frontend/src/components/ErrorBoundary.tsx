import { Component, type ReactNode } from "react";
import ui from "./ui.module.css";

const RELOADED_KEY = "finsight-reloaded-for";

/** A page's code file can disappear when the app is rebuilt while a tab is still open. */
export function isMissingChunk(error: unknown): boolean {
  return /dynamically imported module|Importing a module script failed|Failed to fetch.*\.js/i.test(String((error as Error)?.message ?? error));
}

/** Keeps one broken page from blanking the whole app. Give it a `key` so moving elsewhere clears it. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { error: unknown }> {
  state: { error: unknown } = { error: null };

  static getDerivedStateFromError(error: unknown) {
    return { error };
  }

  componentDidCatch(error: unknown) {
    // Fetch the new version once; the guard stops a reload loop if that doesn't help.
    if (isMissingChunk(error) && sessionStorage.getItem(RELOADED_KEY) !== window.location.pathname) {
      sessionStorage.setItem(RELOADED_KEY, window.location.pathname);
      window.location.reload();
    }
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className={ui.noticeError} role="alert">
        <div>
          <p>
            <b>This page could not be shown.</b> Your data is safe. Reload to try again.
          </p>
          <p style={{ marginTop: 10 }}>
            <button type="button" className={ui.button} onClick={() => window.location.reload()}>
              Reload
            </button>
          </p>
        </div>
      </div>
    );
  }
}
