"use client";

import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";

/**
 * Load data from the API when a component appears. While loading, data and error are both null.
 * Pass null as the path when there is nothing to load yet (e.g. no date chosen).
 */
export function useApiData<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [attempt, setAttempt] = useState(0); // changing this makes the effect run again

  useEffect(() => {
    setData(null);
    setError(null);
    if (path === null) return;

    let ignore = false; // set when the user leaves, so a late response is dropped
    api<T>(path)
      .then((result) => {
        if (!ignore) setData(result);
      })
      .catch((err) => {
        if (ignore) return;
        setError(
          err instanceof ApiError
            ? err
            : new ApiError(0, "Something went wrong. Please try again."),
        );
      });
    return () => {
      ignore = true;
    };
  }, [path, attempt]);

  // setData lets a page show the updated object an action returned, without loading it again.
  return { data, error, setData, retry: () => setAttempt((n) => n + 1) };
}
