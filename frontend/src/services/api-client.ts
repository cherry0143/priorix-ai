const configured = import.meta.env.VITE_API_BASE_URL as string | undefined;
// "same-origin" is used by `npm run share`, where one address serves both the app and the API.
const BASE_URL = configured === "same-origin" ? window.location.origin : (configured?.replace(/\/$/, "") ?? "http://localhost:8000");
export const API_DOCS_URL = `${BASE_URL}/docs`;
export const API_BASE_URL = BASE_URL;
// The public demo's server may have to start first.
const TIMEOUT_MS = import.meta.env.VITE_SAVED_DEMO_URL ? 90_000 : 30_000;

export type ErrorKind = "http" | "network" | "timeout" | "invalid_response" | "outdated";

export class ApiError extends Error {
  constructor(
    readonly kind: ErrorKind,
    message: string,
    readonly status: number | null = null,
    readonly code: string | null = null,
    readonly fields: Record<string, string> = {},
    readonly details: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
  /** Reads may be retried after these; a 4xx answer will not change by asking again. */
  get transient() {
    return this.kind === "network" || this.kind === "timeout" || this.status === 503 || this.status === 429;
  }
}

const FALLBACK: Record<number, string> = {
  400: "The request was not valid.", 401: "You need to sign in to do this.", 403: "You do not have permission to do this.", 404: "This item no longer exists.",
  409: "This change conflicts with the current state.", 413: "The file or text is too large.", 422: "Some of the values are not valid.", 429: "Too many requests. Wait a moment and try again.",
  500: "The backend hit an unexpected problem.", 503: "A model or report the backend needs is not available.",
};

/** Turns any backend error body into one shape. Raw traces or HTML error pages are never shown. */
export function toApiError(status: number, body: unknown): ApiError {
  const error = (body as { error?: { code?: unknown; message?: unknown; details?: unknown } } | null)?.error;
  const fields: Record<string, string> = {};
  if (Array.isArray(error?.details)) {
    for (const item of error.details as { field?: unknown; message?: unknown }[]) {
      if (typeof item?.field === "string" && typeof item.message === "string") {
        fields[item.field.replace(/^(body|query|path)\.?/, "") || "form"] = item.message.replace(/^Value error, /, "");
      }
    }
  }
  const message = typeof error?.message === "string" ? error.message : (FALLBACK[status] ?? "The request failed.");
  return new ApiError("http", message, status, typeof error?.code === "string" ? error.code : null, fields, error?.details ?? null);
}

export type Query = Record<string, string | number | boolean | null | undefined>;
interface Options { query?: Query; body?: unknown; signal?: AbortSignal; method?: "GET" | "POST" | "PATCH"; as?: "json" | "text" }

export async function request<T>(path: string, { query, body, signal, method = body === undefined ? "GET" : "POST", as = "json" }: Options = {}): Promise<T> {
  if (import.meta.env.VITE_DEMO === "true") return (await (await import("@/demo/backend")).answer({ method, path, query: query ?? {}, body })) as T;
  const url = new URL(BASE_URL + path);
  for (const [key, value] of Object.entries(query ?? {})) if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  const form = body instanceof FormData;
  let response: Response;
  try {
    response = await fetch(url, {
      method, credentials: "include", signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      headers: body !== undefined && !form ? { "Content-Type": "application/json" } : undefined,
      body: body === undefined ? undefined : form ? body : JSON.stringify(body),
    });
  } catch (cause) {
    if (signal?.aborted) throw cause; // cancelled by the app: not an error to report
    if (timeout.aborted) throw new ApiError("timeout", "The backend took too long to answer.");
    throw new ApiError("network", `Cannot reach the backend at ${BASE_URL}. Check that it is running.`);
  }
  if (!response.ok) throw toApiError(response.status, await response.json().catch(() => null));
  if (as === "text") return (await response.text()) as T;
  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError("invalid_response", "The backend sent an answer that could not be read.", response.status);
  }
}
/** Fails with a useful message when the running backend predates fields this version needs. */
export function requireFields<T extends object>(data: T, sample: object | undefined, fields: string[]): T {
  if (sample && fields.some((field) => !(field in sample))) throw new ApiError("outdated", "The backend is running an older version than this app. Stop it with Ctrl+C in its terminal, start it again, then choose Try again.");
  return data;
}
export const V1 = "/api/v1";
