import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "../components/AppShell";
import { DataTable } from "../components/ui";
import { render } from "@testing-library/react";
import { mockApi, renderPage } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

const user = { user_id: "u1", email: "a@b.test", display_name: "Ayesha Rahman", role: "user" as const, has_avatar: false, created_at: "" };

describe("navigation", () => {
  it("shows a few areas, hides admin from ordinary accounts and opens the account menu", async () => {
    mockApi({});
    renderPage("/transactions", <AppShell user={user} />);
    for (const area of ["Overview", "Transactions", "Insights", "Planning"]) expect(screen.getAllByRole("link", { name: area }).length).toBeGreaterThan(0);
    expect(screen.queryByRole("link", { name: "Admin" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Categorization" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Account menu" }));
    for (const item of ["Profile", "Settings", "Activity history", "Sign out"]) expect(screen.getByRole("menuitem", { name: item })).toBeInTheDocument();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });
});

describe("long tables", () => {
  it("show one page at a time", async () => {
    render(<DataTable columns={[{ key: "n", label: "Row" }]} rows={Array.from({ length: 60 }, (_, i) => ({ n: `item-${i + 1}` }))} />);
    expect(screen.getByText("item-25")).toBeInTheDocument();
    expect(screen.queryByText("item-26")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("item-26")).toBeInTheDocument();
    expect(screen.getByText("26–50 of 60")).toBeInTheDocument();
  });
});
