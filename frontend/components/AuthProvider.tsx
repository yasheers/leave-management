"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, ApiError, type User } from "@/lib/api";

type AuthContextValue = {
  user: User | null; // null = signed out (once loading is false and there is no error)
  loading: boolean;
  error: string | null; // set when we could not find out whether the user is signed in
  retry: () => void;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

/** Ask the server who is signed in. 403 means "nobody", which is a normal answer, not an error. */
async function fetchCurrentUser(): Promise<User | null> {
  try {
    return await api<User>("/auth/me");
  } catch (err) {
    if (err instanceof ApiError && err.status === 403) return null;
    throw err;
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Ask the server who is signed in. State is only set in the callbacks, once the answer arrives.
  const loadUser = useCallback(
    () =>
      fetchCurrentUser()
        .then((current) => {
          setUser(current);
          setError(null);
        })
        .catch((err) => {
          setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
        })
        .finally(() => setLoading(false)),
    [],
  );

  // The session cookie is HttpOnly, so JavaScript can't read it: ask the API on first load.
  useEffect(() => {
    void loadUser();
  }, [loadUser]);

  // "Try again" after a failed first load.
  function retry() {
    setLoading(true);
    setError(null);
    void loadUser();
  }

  async function login(email: string, password: string) {
    const signedIn = await api<User>("/auth/login", { method: "POST", body: { email, password } });
    setError(null);
    setUser(signedIn);
  }

  async function logout() {
    try {
      await api<void>("/auth/logout", { method: "POST" });
    } catch (err) {
      // A 403 usually means the session had already expired. Check with the server before
      // telling the user they are signed out.
      const alreadySignedOut =
        err instanceof ApiError && err.status === 403 && (await fetchCurrentUser()) === null;
      if (!alreadySignedOut) throw err;
    }
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, error, retry, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside <AuthProvider>");
  return value;
}

/** The first page each role should see after signing in. */
export function homePathFor(user: User): string {
  return user.role === "MANAGER" ? "/review" : "/requests";
}
