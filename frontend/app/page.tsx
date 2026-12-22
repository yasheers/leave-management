"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { homePathFor, useAuth } from "@/components/AuthProvider";

/** "/" has no content of its own: it sends people to sign in, or to their home page. */
export default function Home() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading) router.replace(user ? homePathFor(user) : "/login");
  }, [user, loading, router]);

  return <main id="main" tabIndex={-1} className="page-center muted" role="status">Loading…</main>;
}
