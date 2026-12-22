"use client";

import Link from "next/link";

/**
 * Last resort if a page crashes while rendering. Normal API errors are handled on each page,
 * so this should rarely appear.
 */
export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <main id="main" tabIndex={-1} className="page-center">
      <div className="card auth-card">
        <p className="brand">LeaveDesk</p>
        <h1>Something went wrong</h1>
        <p>The page couldn&apos;t be shown. Your saved requests are not affected.</p>
        <div className="form-actions">
          <button type="button" className="btn btn-primary" onClick={reset}>Try again</button>
          <Link href="/" className="btn btn-ghost">Go to LeaveDesk</Link>
        </div>
      </div>
    </main>
  );
}
