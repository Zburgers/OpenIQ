// What has been done so far, gathered from the server and this browser.
import { ApiError, call, optional, sessionPath } from "./api.js";

const STORE = "openiq.session";
export const store = {
  get() { try { return localStorage.getItem(STORE); } catch { return null; } },
  set(id) { try { localStorage.setItem(STORE, id); } catch { /* resume is a convenience */ } },
  clear() { try { localStorage.removeItem(STORE); } catch { /* as above */ } },
};

/** The server's unfinished scored sitting, or the session this browser last used. */
export async function savedSession(meta) {
  if (meta.open_session) return meta.open_session;
  const id = store.get();
  if (!id) return null;
  try {
    return await call(sessionPath(id));
  } catch (err) {
    if (!(err instanceof ApiError && err.status === 404)) throw err;
    store.clear();
    return null;
  }
}

export async function overview() {
  const [meta, results] = await Promise.all([call("/meta"), optional("/results")]);
  const saved = await savedSession(meta);
  const matrix = results?.matrix ?? [];
  const latestSid = matrix[0]?.session_id ?? (saved?.stage === "complete" ? saved.session_id : null);
  return { meta, matrix, personality: results?.personality ?? [], saved, latestSid };
}

export const getReport = (sid) => call(`${sessionPath(sid)}/report`);
export const getPersonality = (id) => call(`/personality/results/${encodeURIComponent(id)}`);
