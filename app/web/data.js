// What has been done so far, gathered from the server and this browser.
import { ApiError, call, optional, sessionPath } from "./api.js";
import { showOwner } from "./ui.js";

let profileId = null;
/** The profile this page was opened under. Sent with every save, so a stale tab cannot save into another one. */
export const currentProfile = () => profileId;

export async function loadMeta() {
  const meta = await call("/meta");
  profileId = meta.profile.id;
  showOwner(meta.profile.name, meta.form_id === "dev");
  return meta;
}

const STORE = "openiq.session";
const PERSONALITY = "openiq.personality";
export const personalityKey = (id) => `${PERSONALITY}.${id}`;
const storeKey = () => `${STORE}.${profileId}`;
export const store = {
  get() { try { return localStorage.getItem(storeKey()); } catch { return null; } },
  set(id) { try { localStorage.setItem(storeKey(), id); } catch { /* resume is a convenience */ } },
  clear() { try { localStorage.removeItem(storeKey()); } catch { /* as above */ } },
};

/** Remove what this browser keeps for a deleted profile. */
export function forget(id) {
  try {
    localStorage.removeItem(`${STORE}.${id}`);
    localStorage.removeItem(personalityKey(id));
  } catch { /* nothing kept */ }
}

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
  const [meta, results, tasks] = await Promise.all([loadMeta(), optional("/results"), call("/tasks")]);
  const saved = await savedSession(meta);
  const matrix = results?.matrix ?? [];
  const latestSid = matrix[0]?.session_id ?? (saved?.stage === "complete" ? saved.session_id : null);
  return { meta, matrix, personality: results?.personality ?? [], tasks, saved, latestSid };
}

export const getReport = (sid) => call(`${sessionPath(sid)}/report`);
export const getPersonality = (id) => call(`/personality/results/${encodeURIComponent(id)}`);
