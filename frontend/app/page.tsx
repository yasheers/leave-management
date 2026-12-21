"use client";

import { useEffect, useState } from "react";

type Health = { status: string; database: string };

export default function Home() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/health")
      .then(async (res) => {
        if (!res.ok) throw new Error(`API responded ${res.status}`);
        setHealth(await res.json());
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <main className="container">
      <h1>Leave Management</h1>
      <p>Skeleton check: frontend → API → database.</p>
      {error && <p role="alert" className="error">API unreachable: {error}</p>}
      {!error && !health && <p>Checking API…</p>}
      {health && (
        <p className="ok">
          API status: <strong>{health.status}</strong> · database: <strong>{health.database}</strong>
        </p>
      )}
    </main>
  );
}
