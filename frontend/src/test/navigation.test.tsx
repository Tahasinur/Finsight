import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "../components/AppShell";
import { ErrorBoundary } from "../components/ErrorBoundary";
import { mockApi } from "./helpers";

const user = { user_id: "u1", email: "a@b.test", display_name: "A", role: "user" as const, has_avatar: false, created_at: "" };

beforeEach(() => {
  mockApi({});
  // Recent Chrome returns a Promise from scrollTo; a component must not hand that back to React.
  vi.stubGlobal("scrollTo", vi.fn(() => Promise.resolve()));
});
afterEach(() => vi.unstubAllGlobals());

describe("moving between pages", () => {
  it("keeps rendering after several switches", async () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter initialEntries={["/overview"]}>
          <Routes>
            <Route element={<AppShell user={user} />}>
              {["overview", "transactions", "categorize", "risk", "buy"].map((slug) => (
                <Route key={slug} path={`/${slug}`} element={<h1>page {slug}</h1>} />
              ))}
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    for (const [link, heading] of [["Transactions", "page transactions"], ["Categorization", "page categorize"], ["Insights", "page risk"], ["Planning", "page buy"], ["Overview", "page overview"]]) {
      await userEvent.click(screen.getAllByRole("link", { name: link })[0]);
      expect(screen.getByRole("heading", { name: heading })).toBeInTheDocument();
    }
  });

  it("shows a message, not a blank screen, when a page crashes", () => {
    const quiet = vi.spyOn(console, "error").mockImplementation(() => {});
    function Broken(): never {
      throw new Error("boom");
    }
    render(
      <ErrorBoundary>
        <Broken />
      </ErrorBoundary>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("could not be shown");
    quiet.mockRestore();
  });
});
