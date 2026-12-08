import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { api, errorText } from "../api/client";
import type { User } from "../api/types";
import { Icon } from "../components/Icon";
import { Card, ErrorState, Field, Loading, Notice, NumberField, PageHeader, Section, ui } from "../components/ui";
import { useAvatarVersion, useBumpAvatar } from "../lib/avatar";
import { initials } from "../lib/format";

interface ProfileData {
  user: User;
  transaction_count: number;
  initial_balance: number;
}

export function Profile() {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["profile"], queryFn: () => api.get<ProfileData>("/profile") });
  const [name, setName] = useState("");
  const [balance, setBalance] = useState(0);
  const [passwords, setPasswords] = useState({ current: "", next: "", confirm: "" });
  const avatarVersion = useAvatarVersion();
  const bumpAvatar = useBumpAvatar();
  const [message, setMessage] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    if (query.data) {
      setName(query.data.user.display_name);
      setBalance(query.data.initial_balance);
    }
  }, [query.data]);

  const refresh = (text: string) => {
    setMessage(text);
    setLocalError(null);
    // The starting balance also feeds the purchase check, so refresh everything.
    client.invalidateQueries({ predicate: (query) => query.queryKey[0] !== "avatar-version" });
  };
  const saveName = useMutation({ mutationFn: () => api.patch<User>("/profile", { display_name: name }), onSuccess: () => refresh("Profile saved.") });
  const saveBalance = useMutation({ mutationFn: () => api.put("/profile/starting-balance", { initial_balance: balance }), onSuccess: () => refresh("Starting balance saved.") });
  const upload = useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return api.post<User>("/profile/avatar", form);
    },
    onSuccess: () => {
      bumpAvatar();
      refresh("Profile picture updated.");
    },
  });
  const changePassword = useMutation({
    mutationFn: () => api.post("/profile/password", { current_password: passwords.current, new_password: passwords.next }),
    onSuccess: () => {
      setPasswords({ current: "", next: "", confirm: "" });
      refresh("Password updated.");
    },
  });

  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} />;
  const { user, transaction_count: count } = query.data;
  const error = localError ?? [saveName, saveBalance, upload, changePassword].find((m) => m.isError)?.error;

  return (
    <>
      <PageHeader title="Profile" caption="Your name, picture, starting balance and password." />
      {message && <Notice kind="success">{message}</Notice>}
      {error ? <Notice kind="error">{typeof error === "string" ? error : errorText(error)}</Notice> : null}

      <Card>
        <div style={{ display: "flex", alignItems: "center", gap: 18, flexWrap: "wrap" }}>
          <div style={{ width: 72, height: 72, borderRadius: "50%", background: "var(--brand-100)", color: "var(--brand-900)", display: "grid", placeItems: "center", font: "800 24px var(--font-display)", overflow: "hidden" }}>
            {user.has_avatar ? <img src={`/api/profile/avatar?v=${avatarVersion}`} alt="Your profile picture" style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : initials(user.display_name)}
          </div>
          <div style={{ flex: 1, minWidth: 200 }}>
            <h2 style={{ fontSize: 20 }}>{user.display_name}</h2>
            <p className={ui.muted}>
              {user.email} · <span style={{ textTransform: "capitalize" }}>{user.role}</span>
            </p>
            <p className={ui.tableNote}>
              Member since {user.created_at?.slice(0, 10) ?? "—"} · {count.toLocaleString()} transactions in your private ledger
            </p>
          </div>
          <label className={ui.button} style={{ cursor: "pointer" }}>
            <Icon name="upload" /> {upload.isPending ? "Uploading…" : "Change picture"}
            <input type="file" accept="image/png,image/jpeg,image/webp" className="visually-hidden" onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])} />
          </label>
        </div>
      </Card>

      <div className={ui.grid2} style={{ marginTop: 16 }}>
        <Card title="Display name">
          <form
            className={ui.form}
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              saveName.mutate();
            }}
          >
            <Field label="Display name">{(id) => <input id={id} className={ui.input} maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />}</Field>
            <div className={ui.actions}>
              <button type="submit" className={ui.primary} disabled={saveName.isPending}>
                Save profile
              </button>
            </div>
          </form>
        </Card>
        <Card title="Starting balance" subtitle="Your opening bank balance. The Overview adds every recorded flow to it.">
          <form
            className={ui.form}
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              saveBalance.mutate();
            }}
          >
            <NumberField label="Starting balance (USD)" value={balance} onChange={setBalance} />
            <div className={ui.actions}>
              <button type="submit" className={ui.primary} disabled={saveBalance.isPending}>
                Save starting balance
              </button>
            </div>
          </form>
        </Card>
      </div>

      <Section title="Change password">
        <Card>
          <form
            className={ui.form}
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              if (passwords.next !== passwords.confirm) {
                setMessage(null);
                setLocalError("The new passwords do not match.");
                return;
              }
              changePassword.mutate();
            }}
          >
            <div className={ui.fieldRow}>
              <Field label="Current password">{(id) => <input id={id} className={ui.input} type="password" autoComplete="current-password" value={passwords.current} onChange={(e) => setPasswords((p) => ({ ...p, current: e.target.value }))} />}</Field>
              <Field label="New password" hint="10 to 128 characters.">{(id) => <input id={id} className={ui.input} type="password" autoComplete="new-password" value={passwords.next} onChange={(e) => setPasswords((p) => ({ ...p, next: e.target.value }))} />}</Field>
              <Field label="Confirm new password">{(id) => <input id={id} className={ui.input} type="password" autoComplete="new-password" value={passwords.confirm} onChange={(e) => setPasswords((p) => ({ ...p, confirm: e.target.value }))} />}</Field>
            </div>
            <div className={ui.actions}>
              <button type="submit" className={ui.button} disabled={!passwords.current || !passwords.next || changePassword.isPending}>
                Update password
              </button>
            </div>
          </form>
        </Card>
      </Section>

      <Section title="Export my data">
        <a className={ui.button} href="/api/settings/export">
          <Icon name="download" /> Download profile, goals, preferences and ledger
        </a>
      </Section>
    </>
  );
}
