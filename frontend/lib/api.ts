// Small wrapper around fetch for calling the Django API.
// Requests go to /api/* on our own origin; Next.js proxies them to Django (see next.config.ts).

export type Role = "EMPLOYEE" | "MANAGER";

export type User = {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  role: Role;
  manager_name: string | null;
  annual_allowance: number;
};

export type FieldErrors = Record<string, string[]>;

export class ApiError extends Error {
  constructor(
    public status: number, // HTTP status, or 0 if the server could not be reached
    message: string, // safe to show to the user
    public fieldErrors: FieldErrors = {}, // e.g. { start_date: ["..."] }
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ApiOptions = { method?: string; body?: unknown };

export async function api<T>(path: string, { method = "GET", body }: ApiOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";

  if (method !== "GET") {
    // Django rejects unsafe requests unless this header matches the csrftoken cookie.
    if (!readCsrfCookie()) await send("/auth/csrf", { headers });
    headers["X-CSRFToken"] = readCsrfCookie();
  }

  const response = await send(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (!response.ok) throw await toApiError(response);
  if (response.status === 204) return undefined as T; // 204 No Content has no body to parse
  return (await response.json()) as T;
}

/** fetch() only rejects when no response arrives at all, so report that as a connection problem. */
async function send(path: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(`/api${path}`, { ...init, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check your connection and try again.");
  }
}

function readCsrfCookie(): string {
  return document.cookie.match(/(?:^|; )csrftoken=([^;]*)/)?.[1] ?? "";
}

/** Turn a DRF error response into one readable message plus per-field messages. */
async function toApiError(response: Response): Promise<ApiError> {
  const { status } = response;
  if (status >= 500) {
    return new ApiError(status, "Something went wrong on our side. Please try again in a moment.");
  }

  // The body may not be JSON (e.g. an HTML error page), so fall back to null.
  const data: unknown = await response.json().catch(() => null);
  if (typeof data !== "object" || data === null) {
    return new ApiError(status, "Something went wrong. Please try again.");
  }

  // Shape 1: { detail: "message" }
  if ("detail" in data && typeof data.detail === "string") {
    return new ApiError(status, data.detail);
  }

  // Shape 2: { field: ["message"], non_field_errors: ["message"] }
  const fieldErrors: FieldErrors = {};
  let generalMessage = "";
  for (const [field, value] of Object.entries(data)) {
    const messages = (Array.isArray(value) ? value : [value]).map(String);
    if (field === "non_field_errors") generalMessage = messages.join(" ");
    else fieldErrors[field] = messages;
  }
  return new ApiError(
    status,
    generalMessage || "Please check the highlighted fields and try again.",
    fieldErrors,
  );
}
