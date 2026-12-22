import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Page not found" };

/** Shown for any address that doesn't exist. */
export default function NotFound() {
  return (
    <main id="main" tabIndex={-1} className="page-center">
      <div className="card auth-card">
        <p className="brand">LeaveDesk</p>
        <h1>Page not found</h1>
        <p>This page doesn&apos;t exist. Check the address, or go back to your requests.</p>
        <Link href="/" className="btn btn-primary">Go to LeaveDesk</Link>
      </div>
    </main>
  );
}
