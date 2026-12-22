"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { homePathFor, useAuth } from "@/components/AuthProvider";
import { ApiError } from "@/lib/api";

/**
 * Only follow ?next to a page on this site. Otherwise a link such as /login?next=//evil.example
 * could send someone to a fake site straight after they sign in (an "open redirect").
 */
function safeNextPath(next: string | null): string | null {
  if (!next || !next.startsWith("/") || next.startsWith("//")) return null;
  // Browsers also read "/\evil.example" as "//evil.example", so check where it really leads.
  try {
    const url = new URL(next, window.location.origin);
    return url.origin === window.location.origin ? next : null;
  } catch {
    return null;
  }
}

function LoginForm() {
  const { user, loading, login } = useAuth();
  const router = useRouter();
  const next = useSearchParams().get("next");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Covers both cases: already signed in when the page opens, and just signed in with the form.
  useEffect(() => {
    if (user) router.replace(safeNextPath(next) ?? homePathFor(user));
  }, [user, next, router]);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password); // sets the user, which triggers the redirect above
    } catch (err) {
      if (err instanceof ApiError) {
        // Prefer a specific field message, e.g. "Enter a valid email address."
        setError(Object.values(err.fieldErrors)[0]?.[0] ?? err.message);
      } else {
        setError("Something went wrong. Please try again.");
      }
      setSubmitting(false);
    }
  }

  // Sign-in errors are about both fields together, so both point to the one message.
  const errorProps = error ? { "aria-invalid": true, "aria-describedby": "login-error" } : {};

  if (loading || user) return <p className="muted" role="status">Loading…</p>;

  return (
    <div className="card auth-card">
      <p className="brand">LeaveDesk</p>
      <h1>Sign in</h1>
      {error && <p id="login-error" role="alert" className="alert alert-error">{error}</p>}
      <form onSubmit={handleSubmit}>
        <div className="field">
          <label htmlFor="email">Email</label>
          <input
            id="email"
            type="email"
            autoComplete="username"
            required
            {...errorProps}
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            {...errorProps}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </div>
        <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
          {submitting ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </div>
  );
}

export default function LoginPage() {
  return (
    <main id="main" tabIndex={-1} className="page-center">
      {/* useSearchParams needs Suspense because this page is pre-rendered at build time,
          when the query string is not known yet. */}
      <Suspense fallback={<p className="muted">Loading…</p>}>
        <LoginForm />
      </Suspense>
    </main>
  );
}
