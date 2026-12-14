// The one way the front end talks to the API. Cookies travel automatically
// (same origin); no token is ever read or stored by JavaScript.

export type ApiErrorBody = { code: string; message: string; field: string | null };

/** A non-2xx response, carrying the API's error shape. status 0 = network failure. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly field: string | null;

  constructor(status: number, body: ApiErrorBody) {
    super(body.message);
    this.status = status;
    this.code = body.code;
    this.field = body.field;
  }
}

/** What every screen says when the server can't be reached (an ApiError with status 0). */
export const CONNECTION_ERROR_MESSAGE = "無法連線到伺服器，請檢查網路後再試一次。";

export function isConnectionError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 0;
}

export async function api<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      method: init.method ?? "GET",
      credentials: "same-origin",
      headers: init.body === undefined ? undefined : { "Content-Type": "application/json" },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
    });
  } catch {
    throw new ApiError(0, { code: "network_error", message: "無法連線到伺服器", field: null });
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const body: ApiErrorBody =
      data && typeof data.code === "string"
        ? data
        : { code: "http_error", message: "請求失敗", field: null };
    throw new ApiError(response.status, body);
  }
  return data as T;
}
