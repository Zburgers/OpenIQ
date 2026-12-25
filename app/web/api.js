// Thin client for the HTTP API in app/CONTRACT.md.

export class ApiError extends Error {
  constructor(status, body) {
    super(body?.message || `The server answered ${status}.`);
    this.status = status;
    this.body = body;
  }
}

/** Throws ApiError for an HTTP error, any other error when the server was not reached. */
export async function call(path, { method = "GET", body, keepalive = false } = {}) {
  const res = await fetch(`/api${path}`, {
    method,
    keepalive,
    cache: "no-store",
    headers: method === "POST" ? { "Content-Type": "application/json" } : {},
    body: method === "POST" ? JSON.stringify(body ?? {}) : undefined,
    signal: AbortSignal.timeout(15000),
  });
  let data = null;
  try {
    data = await res.json();
  } catch (err) {
    if (res.ok) throw err;
  }
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

export const post = (path, body, opts) => call(path, { ...opts, method: "POST", body });
export const sessionPath = (sid) => `/sessions/${encodeURIComponent(sid)}`;
export const elementUrl = (n) => `/api/elements/${n}.svg`;
export const stemUrl = (sid, token) =>
  `/api${sessionPath(sid)}/stem/${encodeURIComponent(token)}.svg`;
