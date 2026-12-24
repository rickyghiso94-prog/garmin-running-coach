import { useState, type FormEvent } from "react";
import { api } from "../api";
import { IconRun } from "../components/Icons";

/** Accesso all'app online. La password si imposta solo dal terminale del server. */
export function Login({ onDone }: { onDone: () => void }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    api.login(password)
      .then(() => { setPassword(""); onDone(); })
      .catch((err: Error) => setError(err.message))
      .finally(() => setBusy(false));
  };

  return (
    <div className="login">
      <form className="login-card" onSubmit={submit}>
        <span className="brand-mark big"><IconRun size={26} /></span>
        <h1>Running Coach</h1>
        <p className="muted small">App personale: accesso riservato.</p>
        <input type="password" autoComplete="current-password" placeholder="Password" value={password} autoFocus
          onChange={(e) => setPassword(e.target.value)} />
        <button className="btn primary" disabled={busy || !password}>{busy ? "Accesso…" : "Entra"}</button>
        {error && <p className="error small">{error}</p>}
      </form>
    </div>
  );
}
