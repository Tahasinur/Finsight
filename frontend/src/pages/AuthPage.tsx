import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, errorText } from "../api/client";
import type { User } from "../api/types";
import { ME_KEY } from "../auth";
import { Field, Notice, ui } from "../components/ui";
import styles from "./AuthPage.module.css";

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
      <section className={styles.hero}>
        <div className={styles.brand}>
          <span className={styles.logo}>F</span> FinSight AI
        </div>
        <div>
          <div className={styles.eyebrow}>Personal finance, made explainable</div>
          <h1 className={styles.headline}>Make your next money decision with more context.</h1>
          <p className={styles.lead}>Bring your own transactions. See where your money goes, check a purchase before you make it, and plan budgets and goals with methods you can inspect.</p>
        </div>
        <ol className={styles.steps} aria-label="How FinSight works">
          {[
            ["Transactions", "Your account, your private ledger"],
            ["Models & algorithms", "Clustering, classifiers, search"],
            ["Traceable guidance", "Inputs, methods and limits shown"],
          ].map(([title, text], index) => (
            <li key={title} className={styles.step}>
              <span className={styles.stepNumber}>0{index + 1}</span>
              <div>
                <div className={styles.stepTitle}>{title}</div>
                <div className={styles.stepText}>{text}</div>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className={styles.panel}>
        <form className={styles.form} onSubmit={onSubmit} noValidate>
          <div>
            <h2 className={styles.formTitle}>{isRegister ? "Create your account" : "Welcome back"}</h2>
            <p className={ui.muted}>{isRegister ? "Your data stays on this FinSight installation." : "Sign in to your FinSight workspace."}</p>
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
