"use client";

import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";

/** One finished load, labelled with the request that produced it. */
type Result<T> = { key: string; data: T | null; error: ApiError | null };

/**
 * Load data from the API when a component appears. While loading, data and error are both null.
 * Pass null as the path when there is nothing to load yet (e.g. no date chosen).
 */
export function useApiData<T>(path: string | null) {
  const [attempt, setAttempt] = useState(0); // "Try again" adds 1, which loads again
  const [result, setResult] = useState<Result<T> | null>(null);
  const key = path === null ? null : `${attempt}:${path}`;

  useEffect(() => {
    if (path === null || key === null) return;
    let ignore = false; // set when the path changes or the user leaves, so a late answer is dropped
    api<T>(path)
      .then((data) => {
        if (!ignore) setResult({ key, data, error: null });
      })
      .catch((err) => {
        if (ignore) return;
        const error =
          err instanceof ApiError ? err : new ApiError(0, "Something went wrong. Please try again.");
        setResult({ key, data: null, error });
      });
    return () => {
      ignore = true;
    };
  }, [path, key]);

  // A result for an older path or attempt doesn't count: until the new one arrives, we are loading.
  const current = result?.key === key ? result : null;
  return {
    data: current?.data ?? null,
    error: current?.error ?? null,
    // Show the updated object an action returned, without loading it again.
    setData: (data: T) => {
      if (key !== null) setResult({ key, data, error: null });
    },
    retry: () => setAttempt((n) => n + 1),
  };
}
