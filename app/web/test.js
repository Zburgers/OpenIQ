// The matrix reasoning test: start page, instructions, practice and scored items.
import { ApiError, call, elementUrl, post, sessionPath, stemUrl } from "./api.js";
import { currentProfile, savedSession, store } from "./data.js";
import { button, h, primary } from "./dom.js";
import {
  aliveCheck, announce, confirmDialog, go, guarded, keepDraft, link, page, plural, primaryLink, reason, show as render,
} from "./ui.js";

const N_ELEMENTS = 20;
const DRAFT = "openiq.draft";

let sid = null;
let scoring = false; // true only while a scored item is on screen
let alive = () => true; // false once the person has left the test for another route

function show(node, { scored = false, ...options } = {}) {
  render(node, options);
  scoring = scored;
}
/** Called on every route change, so leaving an item stops focus-loss reports. */
export const stopScoring = () => { scoring = false; };

/** The answer being built, kept so a refresh does not lose it. One slot per item token, so an old tab cannot touch a newer item. */
const draft = {
  get(token) {
    try {
      const saved = JSON.parse(localStorage.getItem(`${DRAFT}.${token}`));
      return saved && /^[01]{20}$/.test(saved.code) ? { toggles: 0, ...saved } : null;
    } catch { return null; }
  },
  set(token, code, ms, toggles) {
    // Two tabs on one item: the one with more edits wins.
    if ((this.get(token)?.toggles ?? 0) > toggles) return;
    try { localStorage.setItem(`${DRAFT}.${token}`, JSON.stringify({ code, ms, toggles })); } catch { /* convenience */ }
  },
  clear(token) {
    try { localStorage.removeItem(`${DRAFT}.${token}`); } catch { /* convenience */ }
  },
};

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(`Could not load ${src}`));
    img.src = src;
  });
}

/** The palette is the same for every item, so loading it early reveals nothing. */
export const loadPalette = () =>
  Promise.all(Array.from({ length: N_ELEMENTS }, (_, i) => loadImage(elementUrl(i + 1))));

const layer = (n) => h("img", { src: elementUrl(n), alt: "", draggable: "false" });

export function cell(code, label, size) {
  const chosen = [...code].flatMap((c, i) => (c === "1" ? [i + 1] : []));
  return h("span", { class: "cell", role: "img", "aria-label": label, style: size && `--size:${size}` },
    chosen.map(layer));
}

function deviceInfo() {
  const ua = navigator.userAgent;
  const coarse = matchMedia("(pointer: coarse)").matches;
  const shortSide = Math.min(screen.width, screen.height);
  const families = [[/Edg/, "Edge"], [/OPR/, "Opera"], [/Firefox|FxiOS/, "Firefox"],
    [/Chrome|CriOS/, "Chrome"], [/Safari/, "Safari"]];
  return {
    device_class: !coarse ? "desktop" : shortSide < 600 ? "phone" : "tablet",
    input_method: coarse ? "touch" : "mouse",
    viewport: `${innerWidth}x${innerHeight}`,
    ua_family: families.find(([re]) => re.test(ua))?.[1] ?? "Other",
  };
}

function reportEvent(type) {
  if (!scoring) return;
  post(`${sessionPath(sid)}/events`, { type }, { keepalive: true }).catch(() => {});
}
window.addEventListener("blur", () => reportEvent("focus_loss"));
document.addEventListener("visibilitychange", () => {
  if (document.hidden) reportEvent("visibility_hidden");
});

// ---------- start

export async function testStart(current) {
  const meta = await call("/meta");
  const saved = await savedSession(meta);
  if (!current()) return;
  if (!meta.n_scored) return showMissing();
  showStart(meta, saved);
}

function showMissing() {
  show(page(
    h("h1", {}, "The puzzles are not installed"),
    h("p", { class: "lead" }, "The reasoning test uses the Open Matrices Item Bank. Its files are not part of OpenIQ, and OpenIQ could not download them."),
    h("section", {},
      h("h2", {}, "How to add them"),
      h("ol", {},
        h("li", {}, "Get the files from the authors: ", h("a", { href: "https://osf.io/4km79/", rel: "noreferrer", target: "_blank" }, "osf.io/4km79"), ". The site may ask you to sign in or request access."),
        h("li", {}, "Put them in external/downloads/omib/ inside the OpenIQ folder. The README lists the four file names."),
        h("li", {}, "Start OpenIQ again. It checks the files and builds the test."))),
    h("p", {}, "The personality questionnaire works without them."),
    h("div", { class: "row" }, primaryLink("Go to the personality questionnaire", "personality"), link("Home", ""))),
  { title: "Reasoning test" });
}

/** Who the result will be saved for. */
export const savingAs = (name) => h("p", {}, "This will be saved for ", h("strong", {}, name), ". ", h("a", { href: "#/profiles" }, "Not you?"));

function savedPanel(saved) {
  if (saved.stage === "complete") {
    return h("div", { class: "panel" },
      h("h2", {}, "Your last session is complete"),
      h("div", {}, primaryLink("View result", `result/${encodeURIComponent(saved.session_id)}`)));
  }
  const where = saved.stage === "practice" ? "practice item" : "item";
  return h("div", { class: "panel" },
    h("h2", {}, "You have an unfinished session"),
    h("p", {}, `It stopped at ${where} ${saved.position} of ${saved.total}. Earlier answers are saved.`),
    saved.stage === "scored" && h("p", {}, "To start over, resume it and choose End test first."),
    h("div", {}, primaryLink("Resume", "test/run")));
}

function showStart(meta, saved) {
  const locked = saved?.stage === "scored";
  const begin = (saved ? button : primary)("Start the test", () => guarded(create), { disabled: true });
  const consent = h("input", { type: "checkbox", onchange: () => { begin.disabled = !consent.checked; } });

  async function create(current) {
    begin.disabled = true;
    await loadPalette();
    let created;
    try {
      created = await post("/sessions", { consent: true, device: deviceInfo(), profile_id: currentProfile() });
    } catch (err) {
      // The start page reloads with the right profile and sitting.
      if (["session_open", "profile_changed"].includes(err.body?.error)) return current() && go("test");
      throw err;
    }
    store.set(created.session_id);
    if (current()) go("test/run");
  }

  show(page(
    h("h1", {}, "Reasoning test"),
    h("p", { class: "lead" },
      `${meta.n_scored} matrix puzzles. In each one, work out the rules of a 3 by 3 matrix and build its missing cell.`),
    savingAs(meta.profile.name),
    saved && savedPanel(saved),
    h("section", {},
      h("h2", {}, "Before you start"),
      h("ul", {},
        h("li", {}, "In the original OMIB study, people took about 26 minutes on average for 28 items. There is no time limit."),
        h("li", {}, `${plural(meta.n_practice, "practice item")} with feedback come first. Scored items give no feedback.`),
        h("li", {}, "You cannot go back to an earlier item."),
        h("li", {}, "A skipped item counts as wrong."),
        h("li", {}, "A laptop or tablet works best."))),
    h("section", {},
      h("h2", {}, "What you get"),
      h("p", {}, "An estimated IQ from one kind of puzzle, with its range, the reasons behind it and how it was worked out."),
      h("p", {}, "It is experimental. It is not a Full Scale IQ, a diagnosis, or a basis for any decision about a person.")),
    !locked && h("section", {},
      saved && h("h2", {}, "Start a new session"),
      meta.completed_sessions > 0 && h("p", {},
        `${meta.profile.name} has completed this test ${plural(meta.completed_sessions, "time")}. Having seen the items can change the result, so a retake is noted on it.`),
      h("label", { class: "consent" }, consent,
        h("span", {}, "I agree to take this experimental test. My answers, response times, basic device details, and whether I leave the page are saved on the machine running it.")),
      h("div", {}, begin)),
    h("p", { class: "muted small" }, `Form ${meta.form_id}, version ${meta.form_version}`),
  ), { title: "Reasoning test" });
}

/** Opens the current item. Fetches the state first: another tab may have moved on. */
export async function testRun(current) {
  alive = current;
  const saved = await savedSession(await call("/meta"));
  if (!saved) return current() && go("test", { replace: true });
  await loadPalette();
  const state = await call(sessionPath(saved.session_id));
  if (!current()) return;
  sid = saved.session_id;
  store.set(sid);
  const fresh = state.stage === "practice" && state.position === 1 && !draft.get(state.item_token);
  if (fresh) showInstructions(state);
  else route(state);
}

// ---------- instructions

function showInstructions(state) {
  const demo = (code, label) => cell(code.padEnd(N_ELEMENTS, "0"), label, "min(88px, 20vw)");
  show(page(
    h("h1", {}, "How answering works"),
    h("p", { class: "lead" }, "You build the answer yourself. There are no options to pick from."),
    h("ol", {},
      h("li", {}, "Look at the matrix. Its bottom right cell is empty."),
      h("li", {}, `Choose from ${N_ELEMENTS} elements. Each one you choose is drawn into your answer cell. Choose it again to remove it.`),
      h("li", {}, "Submit when your cell is exactly what belongs in the empty space. Every element must be right.")),
    h("div", { class: "panel" },
      h("div", { class: "demo" },
        demo("1", "One element"), h("span", { "aria-hidden": "true" }, "+"),
        demo("01", "Another element"), h("span", { "aria-hidden": "true" }, "="),
        demo("11", "Both elements in the same cell")),
      h("p", { class: "muted small" }, "Elements stack in the same square.")),
    h("div", {}, primary(`Start ${plural(state.n_practice, "practice item")}`, () => route(state))),
  ), { title: "How answering works", status: "Instructions", focus: true, action: leaveAction() });
}

function showPracticeDone(state) {
  show(page(
    h("h1", {}, "Practice is over"),
    h("p", { class: "lead" }, `Next are the ${state.n_scored} scored items. They get harder as you go.`),
    h("ul", {},
      h("li", {}, "No feedback and no time limit."),
      h("li", {}, "You cannot go back."),
      h("li", {}, "A skipped item counts as wrong, so a considered attempt is never worse than a skip.")),
    h("div", {}, primary("Start scored items", () => showItem(state))),
  ), { title: "Practice is over", focus: true, action: leaveAction() });
}

// ---------- items

function route(state) {
  if (!alive()) return;
  if (state.stage === "complete") return go(`result/${encodeURIComponent(sid)}`, { replace: true });
  return showItem(state);
}

const leaveAction = () => link("Leave", "test", { class: "btn btn-quiet" });

function showItem(state, note = "") {
  const here = aliveCheck(); // a reply that lands after leaving must not replace another screen
  const practice = state.stage === "practice";
  const kept = draft.get(state.item_token);
  const chosen = Array.from({ length: N_ELEMENTS }, (_, i) => kept?.code[i] === "1");
  let toggles = kept?.toggles ?? 0; // elements switched on or off, across refreshes
  const earlierMs = kept?.ms ?? 0; // time already spent on this item before a refresh
  const spent = () => earlierMs + (shownAt === null ? 0 : performance.now() - shownAt);
  let shownAt = null; // performance.now() once the stem has loaded
  let busy = false;

  const save = () => draft.set(state.item_token, chosen.map(Number).join(""), spent(), toggles);

  // Stem
  const stemNote = h("div", { class: "stem-note", role: "status" });
  const stem = h("figure", { class: "stem" }, stemNote);
  function loadStem() {
    stemNote.replaceChildren("Loading the matrix");
    loadImage(stemUrl(sid, state.item_token)).then((img) => {
      img.alt = "A 3 by 3 matrix of line drawings. The bottom right cell is empty.";
      img.draggable = false;
      stem.replaceChildren(img);
      shownAt = performance.now();
      refresh();
    }, async () => {
      // The item may have been answered in another tab, which expires this image.
      if (!here()) return;
      const current = await call(sessionPath(sid)).catch(() => null);
      if (!here()) return;
      if (current && current.item_token !== state.item_token) return resync({ body: { state: current } });
      stemNote.replaceChildren("The matrix did not load.", button("Load again", loadStem));
    });
  }

  // Answer
  const layers = chosen.map((_, i) => layer(i + 1));
  const preview = h("div", { class: "cell", role: "img" }, layers);
  const count = h("p", { class: "muted", "aria-live": "polite" });
  const notice = h("p", { class: "notice", role: "alert" }, note);
  const clear = button("Clear", () => { chosen.fill(false); refresh(); save(); tiles[0].focus(); });
  const tiles = chosen.map((_, i) => h("button", {
    type: "button", class: "cell tile", "aria-label": `Element ${i + 1}`,
    onclick: () => { chosen[i] = !chosen[i]; toggles += 1; refresh(); save(); },
    // A held Enter would flicker the element on and off.
    onkeydown: (e) => { if (e.repeat && e.key === "Enter") e.preventDefault(); },
  }, layer(i + 1)));

  const submit = primary("Submit answer", () => send(chosen.map(Number).join("")));
  const skip = button("Skip", () => {
    actions.replaceChildren(
      h("span", { class: "ask" }, practice ? "Skip this practice item?" : "Skip? It counts as wrong."),
      keep, reallySkip);
    keep.focus();
  });
  const keep = button("Keep working", () => { resetActions(); skip.focus(); });
  const reallySkip = button("Skip item", () => send(null));
  const actions = h("div", { class: "actions" });
  const resetActions = () => actions.replaceChildren(skip, submit);
  resetActions();

  const end = button("End test", async () => {
    const yes = await confirmDialog("End the test now?",
      "Items you have not reached are left out of the estimate, which makes it less certain. You cannot continue this session afterwards.",
      "End test", "Keep working");
    if (!yes || busy) return;
    lock(true);
    try {
      const { state: next } = await post(`${sessionPath(sid)}/finish`, { item_token: state.item_token });
      route(next);
    } catch (err) {
      if (!here()) return;
      if (err instanceof ApiError && err.status === 409) return resync(err);
      failed(err);
    }
  }, { class: "btn btn-quiet" });

  function refresh() {
    const n = chosen.filter(Boolean).length;
    layers.forEach((img, i) => { img.hidden = !chosen[i]; });
    tiles.forEach((tile, i) => { tile.setAttribute("aria-pressed", String(chosen[i])); tile.disabled = busy; });
    preview.setAttribute("aria-label", n
      ? `Your answer cell with elements ${chosen.flatMap((on, i) => (on ? [i + 1] : [])).join(", ")}`
      : "Your answer cell, empty");
    count.textContent = n ? plural(n, "element") : "Empty";
    clear.disabled = busy || n === 0;
    submit.disabled = busy || n === 0 || shownAt === null;
    skip.disabled = busy || shownAt === null;
    for (const b of [keep, reallySkip, end]) b.disabled = busy;
  }

  function lock(on) {
    busy = on;
    if (on) notice.textContent = "";
    refresh();
  }

  function failed(err) {
    lock(false);
    notice.textContent = `${reason(err)} Your answer is still here. Try again.`;
  }

  async function send(response) {
    if (busy || shownAt === null) return;
    const rt_ms = Math.round(spent());
    const trigger = document.activeElement;
    lock(true);
    try {
      const result = await post(`${sessionPath(sid)}/responses`, { item_token: state.item_token, response, rt_ms, toggles });
      if (here()) keepDraft(() => {});
      draft.clear(state.item_token);
      if (!here()) return;
      if (practice) showFeedback(result, response);
      else route(result.state);
    } catch (err) {
      if (!here()) return;
      if (err instanceof ApiError && err.status === 409) return resync(err);
      if (err instanceof ApiError && err.status === 404) return go("test"); // replaced by a newer start
      failed(err);
      trigger?.focus();
    }
  }

  async function resync(err) {
    try {
      const current = err.body?.state ?? await call(sessionPath(sid));
      if (!here()) return;
      keepDraft(() => {});
      draft.clear(state.item_token);
      if (practice && current.stage === "scored") showPracticeDone(current);
      else if (current.stage === "complete") route(current);
      else showItem(current, "That item was already recorded. This is the current one.");
    } catch (inner) {
      failed(inner);
    }
  }

  function showFeedback({ correct, solution, state: next }, response) {
    const verdict = response === null ? "Skipped" : correct ? "Right" : "Not right";
    const heading = h("h1", { tabindex: "-1" }, verdict);
    const forward = () => (next.stage === "scored" ? showPracticeDone(next) : route(next));
    work.replaceChildren(
      heading,
      h("p", {}, correct
        ? "Your cell matches exactly."
        : "Compare the correct cell with the matrix to see which rules it follows."),
      h("div", { class: "compare" },
        h("figure", {}, cell(response ?? "", "Your answer"), h("figcaption", {}, "Your answer")),
        h("figure", {}, cell(solution, "Correct cell"), h("figcaption", {}, "Correct cell"))),
      h("div", { class: "actions" }, primary("Continue", forward)));
    heading.focus();
    heading.scrollIntoView({ block: "nearest" });
  }

  const work = h("div", { class: "work" },
    h("div", { class: "answer" }, preview,
      h("div", { class: "answer-side" }, h("h1", {}, "Your answer"), count, notice, clear)),
    h("div", { class: "palette", role: "group", "aria-label": "Elements" }, tiles),
    actions);

  const position = `${state.position} of ${state.total}`;
  show(h("div", { class: "item" }, stem, work), {
    title: practice ? `Practice ${position}` : `Item ${position}`,
    status: practice ? `Practice ${position}` : position,
    action: practice ? leaveAction() : end,
    focus: true,
    scored: !practice,
  });
  announce(practice ? `Practice item ${position}` : `Item ${position}`);
  keepDraft(save);
  refresh();
  loadStem();
}
