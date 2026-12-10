import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, errorText } from "../api/client";
import type { User } from "../api/types";
import { ME_KEY } from "../auth";
import { Logo } from "../components/Logo";
import { Field, Notice, ui } from "../components/ui";
import styles from "./AuthPage.module.css";

const POINTS = [
  ["Risk score", "The chance of a missed card repayment, and what drives it."],
  ["Purchase check", "Whether a purchase fits your balance and your goals."],
  ["Spending insight", "Categories, unusual payments and your spending profile."],
];

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);
  const client = useQueryClient();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const isRegister = mode === "register";

  const submit = useMutation({
    mutationFn: () =>
      isRegister
        ? api.post<User>("/auth/register", { email, display_name: name, password })
        : api.post<User>("/auth/login", { email, password }),
    onSuccess: (user) => {
      client.setQueryData(ME_KEY, user);
      const next = params.get("next");
      navigate(next && next.startsWith("/") && !next.startsWith("//") ? next : "/overview", { replace: true });
    },
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    setLocalError(null);
    if (isRegister && password !== confirm) {
      setLocalError("The two passwords do not match.");
      return;
    }
    submit.mutate();
  };

  return (
    <div className={styles.wrap}>
      <section className={styles.hero} aria-label="About FinSight">
        <Link to="/" className={styles.home} aria-label="FinSight home">
          <Logo light animated size={36} />
        </Link>
        <div className={styles.message}>
          <h1 className={styles.headline}>Know where your money stands.</h1>
          <p className={styles.lead}>Track transactions, assess repayment risk and plan your goals, with every result explained.</p>
          <ul className={styles.points}>
            {POINTS.map(([title, text]) => (
              <li key={title}>
                <b>{title}</b>
                <span>{text}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className={styles.note}>Educational guidance, not financial advice.</p>
      </section>

      <section className={styles.panel}>
        <form className={styles.form} onSubmit={onSubmit} noValidate>
          <div>
            <h2 className={styles.formTitle}>{isRegister ? "Create your account" : "Sign in to FinSight"}</h2>
            <p className={ui.muted}>{isRegister ? "Your data stays on this FinSight installation." : "Access your FinSight dashboard."}</p>
          </div>
          {(localError || submit.isError) && <Notice kind="error">{localError ?? errorText(submit.error)}</Notice>}
          {isRegister && (
            <Field label="Display name">{(id) => <input id={id} className={ui.input} value={name} onChange={(e) => setName(e.target.value)} maxLength={80} autoComplete="name" required />}</Field>
          )}
          <Field label="Email">{(id) => <input id={id} className={ui.input} type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />}</Field>
          <Field label="Password" hint={isRegister ? "10 to 128 characters." : undefined}>
            {(id) => (
              <input id={id} className={ui.input} type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={isRegister ? "new-password" : "current-password"} required />
            )}
          </Field>
          {isRegister && (
            <Field label="Confirm password">
              {(id) => <input id={id} className={ui.input} type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" required />}
            </Field>
          )}
          <button type="submit" className={ui.primary} disabled={submit.isPending}>
            {submit.isPending ? "Please wait…" : isRegister ? "Create account" : "Sign in"}
          </button>
          <p className={styles.switch}>
            {isRegister ? (
              <>
                Already have an account? <Link to="/login">Sign in</Link>
              </>
            ) : (
              <>
                New to FinSight? <Link to="/register">Create an account</Link>
              </>
            )}
          </p>
        </form>
      </section>
    </div>
  );
}
