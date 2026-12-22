"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { homePathFor, useAuth } from "@/components/AuthProvider";
import { ApiError, type Role } from "@/lib/api";

const NAV_LINKS: Record<Role, { href: string; label: string }[]> = {
  EMPLOYEE: [{ href: "/requests", label: "My requests" }],
  MANAGER: [{ href: "/review", label: "Team requests" }],
};

const ROLE_LABELS: Record<Role, string> = { EMPLOYEE: "Employee", MANAGER: "Manager" };

type AppShellProps = { role: Role; title: string; children: React.ReactNode };

/**
 * Frame for every signed-in page: top bar plus a role guard.
 * The guard is only for convenience. Real access control is enforced by the API (A1–A6).
 */
export function AppShell({ role, title, children }: AppShellProps) {
  const { user, loading, error, retry, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [busy, setBusy] = useState(false);
  const [signOutError, setSignOutError] = useState<string | null>(null);
  // True after "Sign out" is clicked. A ref, not state, because the redirect effect below must
  // see the new value straight away and changing it should not cause a render.
  const signingOut = useRef(false);

  useEffect(() => {
    if (loading || error) return;
    if (!user) {
      // Session missing or expired: come back to this page after signing in. After a deliberate
      // sign-out, leave ?next off, so the next person doesn't land on the previous user's page.
      router.replace(
        signingOut.current ? "/login" : `/login?next=${encodeURIComponent(pathname)}`,
      );
    } else if (user.role !== role) {
      router.replace(homePathFor(user));
    }
  }, [user, loading, error, role, pathname, router]);

  async function handleSignOut() {
    signingOut.current = true;
    setBusy(true);
    setSignOutError(null);
    try {
      await logout(); // clears the user, which triggers the redirect above
    } catch (err) {
      signingOut.current = false;
      setBusy(false);
      setSignOutError(err instanceof ApiError ? err.message : "Couldn't sign you out. Try again.");
    }
  }

  if (error) {
    return (
      <main id="main" tabIndex={-1} className="page-center">
        <div className="card auth-card">
          <h1>We couldn&apos;t load LeaveDesk</h1>
          <p role="alert" className="alert alert-error">{error}</p>
          <button type="button" className="btn btn-primary" onClick={retry}>Try again</button>
        </div>
      </main>
    );
  }

  // Also shown while a redirect is in progress, so the wrong page never flashes up.
  if (loading || !user || user.role !== role) {
    return <main id="main" tabIndex={-1} className="page-center muted" role="status">Loading…</main>;
  }

  return (
    <>
      <header className="topbar">
        <span className="brand">LeaveDesk</span>
        <nav aria-label="Main">
          {NAV_LINKS[user.role].map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className="nav-link"
              // "page" on the page itself, "true" on pages below it such as /requests/new.
              aria-current={
                pathname === link.href
                  ? "page"
                  : pathname.startsWith(`${link.href}/`)
                    ? "true"
                    : undefined
              }
            >
              {link.label}
            </Link>
          ))}
        </nav>
        <div className="user-menu">
          <span>{user.full_name}</span>
          <span className="role-tag">{ROLE_LABELS[user.role]}</span>
          <button type="button" className="btn btn-ghost" onClick={handleSignOut} disabled={busy}>
            {busy ? "Signing out…" : "Sign out"}
          </button>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="page">
        {signOutError && <p role="alert" className="alert alert-error">{signOutError}</p>}
        <h1>{title}</h1>
        {children}
      </main>
    </>
  );
}
