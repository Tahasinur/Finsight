import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthPage } from "../pages/AuthPage";
import { RiskScore } from "../pages/RiskScore";
import { Transactions } from "../pages/Transactions";
import { mockApi, renderPage } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

describe("sign in", () => {
  it("sends the email and password and leaves the sign-in page", async () => {
    const calls = mockApi({ "POST /auth/login": { user_id: "u1", email: "a@b.test", display_name: "A", role: "user", has_avatar: false, created_at: null } });
    renderPage("/login", <AuthPage mode="login" />);
    await userEvent.type(screen.getByLabelText("Email"), "a@b.test");
    await userEvent.type(screen.getByLabelText("Password"), "correct-horse-battery");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(screen.getByText("elsewhere")).toBeInTheDocument());
    expect(calls[0]).toMatchObject({ method: "POST", path: "/auth/login", body: { email: "a@b.test", password: "correct-horse-battery" } });
  });

  it("shows the server's message when the sign-in is refused", async () => {
    mockApi({ "POST /auth/login": new Response(JSON.stringify({ detail: "Email or password did not match an account." }), { status: 401 }) });
    renderPage("/login", <AuthPage mode="login" />);
    await userEvent.type(screen.getByLabelText("Email"), "a@b.test");
    await userEvent.type(screen.getByLabelText("Password"), "wrong-password-1");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("did not match an account");
    expect(screen.queryByText("elsewhere")).not.toBeInTheDocument();
  });

  it("will not register when the two passwords differ", async () => {
    const calls = mockApi({});
    renderPage("/register", <AuthPage mode="register" />);
    await userEvent.type(screen.getByLabelText("Display name"), "Ayesha");
    await userEvent.type(screen.getByLabelText("Email"), "a@b.test");
    await userEvent.type(screen.getByLabelText("Password"), "correct-horse-battery");
    await userEvent.type(screen.getByLabelText("Confirm password"), "something-else-entirely");
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("do not match");
    expect(calls).toHaveLength(0);
  });
});

describe("add a transaction", () => {
  it("posts the form and confirms", async () => {
    const calls = mockApi({
      "GET /transactions": { transactions: [], categories: { income: ["Salary"], expense: ["Food", "Housing"] } },
      "POST /transactions": { transaction_id: "t1" },
    });
    renderPage("/transactions", <Transactions />, "/transactions?add=1");
    await userEvent.type(await screen.findByLabelText("Amount (USD)"), "12.5");
    await userEvent.type(screen.getByLabelText("Description"), "Lunch");
    await userEvent.click(screen.getAllByRole("button", { name: /Add transaction/ }).at(-1)!);
    expect(await screen.findByText("Transaction added.")).toBeInTheDocument();
    const post = calls.find((c) => c.method === "POST");
    expect(post?.body).toMatchObject({ type: "expense", category: "Food", amount: 12.5, description: "Lunch" });
  });

  it("shows the server's reason when a transaction is refused", async () => {
    mockApi({
      "GET /transactions": { transactions: [], categories: { income: ["Salary"], expense: ["Food"] } },
      "POST /transactions": new Response(JSON.stringify({ detail: "'Nope' is not a expense category." }), { status: 400 }),
    });
    renderPage("/transactions", <Transactions />, "/transactions?add=1");
    await userEvent.type(await screen.findByLabelText("Amount (USD)"), "5");
    await userEvent.type(screen.getByLabelText("Description"), "x");
    await userEvent.click(screen.getAllByRole("button", { name: /Add transaction/ }).at(-1)!);
    expect(await screen.findByRole("alert")).toHaveTextContent("not a expense category");
  });
});

describe("risk score", () => {
  const history = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].map((month) => ({ month, bill: 500, paid: 500, status: "Paid on time" }));
  const form = { model_connected: true, status_options: ["Paid on time", "1 month late"], education_options: ["University"], credit_limit: 5000, age: 24, education: "University", history, latest: null };
  const result = { probability: 0.35, band: "Elevated", flagged: true, threshold: 0.18, base_rate: 0.22, model: "Stacking", test_roc_auc: 0.774, reasons: [{ factor: "Repayment record", effect: 0.21 }] };

  it("scores the history that was entered and explains the result", async () => {
    const calls = mockApi({ "GET /insights/risk": form, "POST /insights/risk/score": result });
    renderPage("/risk", <RiskScore />);
    await userEvent.click(await screen.findByRole("button", { name: "Calculate my risk score" }));
    expect(await screen.findByText("Elevated risk")).toBeInTheDocument();
    expect(screen.getByText("35%")).toBeInTheDocument();
    expect(screen.getByText("raises 21 pts")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")?.body).toMatchObject({ credit_limit: 5000, age: 24, education: "University" });
  });

  it("explains how to train when the model is missing", async () => {
    mockApi({ "GET /insights/risk": { ...form, model_connected: false } });
    renderPage("/risk", <RiskScore />);
    expect(await screen.findByText(/python -m ml.train/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Calculate my risk score" })).toBeDisabled();
  });
});
