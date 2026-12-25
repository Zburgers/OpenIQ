import { ApiError, call, elementUrl, post, sessionPath, stemUrl } from "./api.js";
import { fmt, informationChart, intervalChart } from "./charts.js";
import { button, h, primary } from "./dom.js";

const N_ELEMENTS = 20;
const HEADLINE = "Experimental fluid-reasoning (matrix) estimate. Not Full Scale IQ.";
const STORE = "openiq.session";
const DRAFT = "openiq.draft";

const app = document.getElementById("app");
const progress = document.getElementById("progress");
const barAction = document.getElementById("bar-action");
const live = document.getElementById("live");

let meta = null;
let sid = null;
let scoring = false; // true only while a scored item is on screen

// ---------- helpers

/** The answer being built, kept so a refresh does not lose it. Tied to one item token. */
const draft = {
  get(token) {
    try {
      const saved = JSON.parse(localStorage.getItem(DRAFT));
      return saved?.token === token && /^[01]{20}$/.test(saved.code) ? saved : null;
    } catch { return null; }
  },
  set(token, code, ms) {
    try { localStorage.setItem(DRAFT, JSON.stringify({ token, code, ms })); } catch { /* convenience */ }
  },
};
let saveDraft = () => {};
window.addEventListener("pagehide", () => saveDraft());

const store = {
  get() { try { return localStorage.getItem(STORE); } catch { return null; } },
  set(id) { try { localStorage.setItem(STORE, id); } catch { /* resume is a convenience */ } },
  clear() { try { localStorage.removeItem(STORE); } catch { /* as above */ } },
};

function show(node, { title, status = "", action = null, scored = false } = {}) {
  scoring = scored;
  saveDraft = () => {};
  app.replaceChildren(node);
  progress.textContent = status;
  barAction.replaceChildren(...(action ? [action] : []));
  document.title = title ? `${title} | OpenIQ` : "Matrix reasoning test";
  live.textContent = "";
  window.scrollTo(0, 0);
  const heading = app.querySelector("h1");
  if (heading) {
    heading.tabIndex = -1;
    heading.focus({ preventScroll: true });
  }
}

const page = (...children) => h("div", { class: "page" }, ...children);
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

function reason(err) {
  return err instanceof ApiError ? err.message : "Could not reach the server.";
}

function showError(err, retry) {
  show(page(
    h("h1", {}, "Something went wrong"),
    h("p", {}, `${reason(err)} Your recorded answers are safe.`),
    h("div", { class: "row" }, primary("Try again", retry), button("Back to start", start)),
  ), { title: "Error" });
}

/** Run a screen loader; any failure becomes the error screen with a retry. */
async function guarded(fn) {
  try {
    await fn();
  } catch (err) {
    showError(err, () => guarded(fn));
  }
}

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(`Could not load ${src}`));
    img.src = src;
  });
}

/** The palette is the same for every item, so loading it early reveals nothing. */
const loadPalette = () =>
  Promise.all(Array.from({ length: N_ELEMENTS }, (_, i) => loadImage(elementUrl(i + 1))));

const layer = (n) => h("img", { src: elementUrl(n), alt: "", draggable: "false" });

function cell(code, label, size) {
  const chosen = [...code].flatMap((c, i) => (c === "1" ? [i + 1] : []));
  return h("span", { class: "cell", role: "img", "aria-label": label, style: size && `--size:${size}` },
    chosen.map(layer));
}

function confirmDialog(title, text, yes, no) {
  return new Promise((resolve) => {
    const dialog = h("dialog", { "aria-label": title });
    dialog.append(h("div", {},
      h("h2", {}, title),
      h("p", {}, text),
      h("div", { class: "row" },
        button(no, () => dialog.close("no"), { autofocus: true }),
        button(yes, () => dialog.close("yes")))));
    dialog.addEventListener("close", () => {
      dialog.remove();
      resolve(dialog.returnValue === "yes");
    });
    document.body.append(dialog);
    dialog.showModal();
  });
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

const start = () => guarded(async () => {
  meta = await call("/meta");
  let saved = meta.open_session;
  const savedId = store.get();
  if (!saved && savedId) {
    try {
      saved = await call(sessionPath(savedId));
    } catch (err) {
      if (!(err instanceof ApiError && err.status === 404)) throw err;
      store.clear();
    }
  }
  showStart(saved);
});

function savedPanel(saved) {
  // Fetch the state again: another tab may have moved on since this page loaded.
  const open = () => guarded(async () => {
    await loadPalette();
    const current = await call(sessionPath(saved.session_id));
    sid = saved.session_id;
    store.set(sid);
    route(current);
  });
  if (saved.stage === "complete") {
    return h("div", { class: "panel" },
      h("h2", {}, "Your last session is complete"),
      h("div", {}, primary("View result", open)));
  }
  const where = saved.stage === "practice" ? "practice item" : "item";
  return h("div", { class: "panel" },
    h("h2", {}, "You have an unfinished session"),
    h("p", {}, `It stopped at ${where} ${saved.position} of ${saved.total}. Earlier answers are saved.`),
    saved.stage === "scored" && h("p", {}, "To start over, resume it and choose End test first."),
    h("div", {}, primary("Resume", open)));
}

function showStart(saved) {
  const locked = saved?.stage === "scored";
  const go = (saved ? button : primary)("Start the test", () => guarded(begin), { disabled: true });
  const consent = h("input", { type: "checkbox", onchange: () => { go.disabled = !consent.checked; } });

  async function begin() {
    go.disabled = true;
    await loadPalette();
    let created;
    try {
      created = await post("/sessions", { consent: true, device: deviceInfo() });
    } catch (err) {
      if (err.body?.error === "session_open") return start();
      throw err;
    }
    sid = created.session_id;
    store.set(sid);
    showInstructions(created.state);
  }

  show(page(
    h("h1", {}, "Matrix reasoning test"),
    h("p", { class: "lead" },
      `${meta.n_scored} items. In each one, work out the rules of a 3 by 3 matrix and build its missing cell.`),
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
      h("h2", {}, "What the result is"),
      h("p", {}, "An experimental estimate of fluid reasoning from one kind of puzzle, with its uncertainty. It is relative to the sample in the original study."),
      h("p", {}, "It is not an IQ score, a diagnosis, or a basis for any decision about a person.")),
    !locked && h("section", {},
      saved && h("h2", {}, "Start a new session"),
      meta.completed_sessions > 0 && h("p", {},
        `This form has been completed ${plural(meta.completed_sessions, "time")} on this machine. Having seen the items can change the result, so a retake is noted on it.`),
      h("label", { class: "consent" }, consent,
        h("span", {}, "I agree to take this experimental test. My answers, response times, basic device details, and whether I leave the page are saved on the machine running it.")),
      h("div", {}, go)),
    h("p", { class: "muted small" }, `Form ${meta.form_id}, version ${meta.form_version}`),
  ));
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
  ), { title: "How answering works", status: "Instructions" });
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
  ), { title: "Practice is over" });
}

// ---------- items

function route(state) {
  if (state.stage === "complete") return guarded(() => showResult());
  return showItem(state);
}

function showItem(state, note = "") {
  const practice = state.stage === "practice";
  const kept = draft.get(state.item_token);
  const chosen = Array.from({ length: N_ELEMENTS }, (_, i) => kept?.code[i] === "1");
  const earlierMs = kept?.ms ?? 0; // time already spent on this item before a refresh
  const spent = () => earlierMs + (shownAt === null ? 0 : performance.now() - shownAt);
  let shownAt = null; // performance.now() once the stem has loaded
  let busy = false;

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
      const current = await call(sessionPath(sid)).catch(() => null);
      if (current && current.item_token !== state.item_token) return resync({ body: { state: current } });
      stemNote.replaceChildren("The matrix did not load.", button("Load again", loadStem));
    });
  }

  // Answer
  const layers = chosen.map((_, i) => layer(i + 1));
  const preview = h("div", { class: "cell", role: "img" }, layers);
  const count = h("p", { class: "muted", "aria-live": "polite" });
  const notice = h("p", { class: "notice", role: "alert" }, note);
  const clear = button("Clear", () => { chosen.fill(false); refresh(); saveDraft(); tiles[0].focus(); });
  const tiles = chosen.map((_, i) => h("button", {
    type: "button", class: "cell tile", "aria-label": `Element ${i + 1}`,
    onclick: () => { chosen[i] = !chosen[i]; refresh(); saveDraft(); },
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
      const result = await post(`${sessionPath(sid)}/responses`, { item_token: state.item_token, response, rt_ms });
      if (practice) showFeedback(result, response);
      else route(result.state);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) return resync(err);
      failed(err);
      trigger?.focus();
    }
  }

  async function resync(err) {
    try {
      const current = err.body?.state ?? await call(sessionPath(sid));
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
    action: practice ? null : end,
    scored: !practice,
  });
  live.textContent = practice ? `Practice item ${position}` : `Item ${position}`;
  saveDraft = () => draft.set(state.item_token, chosen.map(Number).join(""), spent());
  refresh();
  loadStem();
}

// ---------- result

function duration(ms) {
  if (ms === null || ms === undefined) return "not recorded";
  const s = Math.round(ms / 1000);
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`;
}

const facts = (rows) => h("dl", { class: "facts" },
  rows.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, String(v ?? "not recorded"))]));

async function showResult() {
  const report = await call(`${sessionPath(sid)}/report`);
  const { score, descriptive: d, reference, quality: q } = report;

  const estimate = score
    ? [
      h("p", { class: "theta" },
        h("strong", {}, `θ = ${fmt(score.theta_eap)}`),
        h("span", {}, `standard error ${fmt(score.se_eap)}`),
        h("span", {}, `95% interval ${fmt(score.ci95[0])} to ${fmt(score.ci95[1])}`)),
      intervalChart(score),
      h("p", {}, "Theta places your answers on the published scale of the original study. Higher means harder items solved. The line shows the range of values that fit your answers. 0 is a reference point on that scale. The study does not say which group it is centred on, so do not read it as an average."),
    ]
    : [
      h("h2", {}, "No estimate"),
      h("p", {}, report.no_estimate_reason || "There were not enough answers to compute one."),
    ];

  const counts = [["Correct", `${d.n_correct} of ${d.n_observed} (descriptive, not a score)`]];
  if (d.n_skipped) counts.push(["Skipped", `${d.n_skipped}, counted as wrong`]);
  if (d.n_not_reached) counts.push(["Not reached", `${d.n_not_reached} of ${d.n_total}, left out`]);

  show(page(
    h("h1", { class: "headline" }, report.headline || HEADLINE),
    h("div", { class: "panel" }, estimate),
    h("section", {},
      h("h2", {}, "The reference sample"),
      h("p", {}, reference.text),
      h("p", { class: "small muted" }, `${reference.citation}. `,
        h("a", { href: `https://doi.org/${reference.doi}`, rel: "noreferrer", target: "_blank" }, `doi:${reference.doi}`))),
    h("section", {}, h("h2", {}, "Answers"), facts(counts)),
    report.information?.length > 1 && h("section", {},
      h("h2", {}, "Where the test measures best"),
      h("p", {}, "Higher means more precise. This describes all the items in the form, answered or not. It is not a distribution of people, and it is not about you."),
      informationChart(report.information)),
    h("section", {},
      h("h2", {}, "Quality notes"),
      facts([
        ["Window lost focus", plural(q.focus_loss_count, "time")],
        ["Page hidden", plural(q.visibility_hidden_count, "time")],
        ["Earlier completed sessions", q.prior_completed_sessions
          ? `${q.prior_completed_sessions}. This is a retake, so familiarity may have changed the result.` : "none"],
        ["Median time per item", duration(q.median_rt_ms)],
        ["Total time", duration(q.total_time_ms)],
      ])),
    h("section", {}, h("h2", {}, "Limitations"), h("ul", {}, report.limitations.map((t) => h("li", {}, t)))),
    h("section", {},
      h("h2", {}, "Versions"),
      h("div", { class: "small" }, facts([
        ...Object.entries(report.versions).map(([k, v]) => [k.replaceAll("_", " "), v]),
        ["completed", report.completed_at_ist],
      ]))),
    h("section", {},
      h("h2", {}, "Download the report"),
      h("div", { class: "row" },
        h("a", { class: "btn", href: `/api${sessionPath(sid)}/report.md`, download: "openiq-report.md" }, "Markdown"),
        button("JSON", downloadJson))),
    tasksSection(report.experimental_tasks ?? {}),
  ), { title: "Result", status: "Result", action: button("Start page", start, { class: "btn btn-quiet" }) });
}

async function downloadJson(event) {
  const trigger = event.currentTarget;
  try {
    const report = await call(`${sessionPath(sid)}/report`);
    const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
    h("a", { href: url, download: "openiq-report.json" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    trigger.textContent = "JSON";
  } catch {
    trigger.textContent = "JSON failed, try again";
  }
}

// ---------- extra tasks

const TASK_NOTE = "These are uncalibrated. They show raw results only and do not affect the estimate above.";

function tasksSection(done) {
  const list = h("div", { class: "task-list" });
  const section = h("section", { hidden: true }, h("h2", {}, "Extra tasks (optional)"), h("p", {}, TASK_NOTE), list);
  import("./tasks/index.js").then(({ TASKS }) => {
    if (!TASKS?.length) return;
    if (!document.querySelector("link[data-tasks]")) {
      document.head.append(h("link", { rel: "stylesheet", href: "tasks/tasks.css", "data-tasks": true }));
    }
    list.replaceChildren(...TASKS.map((task) => h("div", { class: "panel task-card" },
      h("h3", {}, task.title),
      h("p", {}, task.blurb),
      h("p", { class: "muted small" }, `About ${task.minutes} min`),
      done[task.id]?.summary && facts(Object.entries(done[task.id].summary)),
      h("div", {}, button(done[task.id] ? "Run again" : "Start", () => runTask(task))))));
    section.hidden = false;
  }, () => { /* the tasks are optional */ });
  return section;
}

async function runTask(task) {
  const controller = new AbortController();
  const back = () => { controller.abort(); guarded(showResult); };
  const stage = h("div", { id: "task-stage" }, h("p", { class: "muted" }, "Loading"));
  show(page(h("h1", { class: "sr-only" }, task.title), stage),
    { title: task.title, status: "Extra task", action: button("Stop task", back, { class: "btn btn-quiet" }) });

  let result;
  try {
    const { run } = await task.load();
    if (controller.signal.aborted) return;
    stage.replaceChildren();
    const seed = crypto.getRandomValues(new Uint32Array(1))[0];
    result = await run(stage, { signal: controller.signal, seed });
  } catch (err) {
    if (controller.signal.aborted) return;
    console.error(err);
    stage.replaceChildren(h("p", {}, "This task stopped because of an error. Nothing was saved."),
      primary("Back to result", back));
    return;
  }
  if (controller.signal.aborted || !result) return;
  showTaskResult(task, result);
}

function showTaskResult(task, result) {
  const status = h("p", { role: "status" });
  const retry = button("Try saving again", save, { hidden: true });
  async function save() {
    retry.hidden = true;
    status.textContent = "Saving";
    try {
      await post(`${sessionPath(sid)}/tasks/${encodeURIComponent(task.id)}`, result);
      status.textContent = "Saved with your report.";
    } catch (err) {
      status.textContent = `${reason(err)} This result is not saved yet.`;
      retry.hidden = false;
    }
  }
  show(page(
    h("h1", {}, `${task.title}: raw result`),
    h("p", {}, "This task is uncalibrated. It does not affect the matrix estimate."),
    h("div", { class: "panel" }, facts(Object.entries(result.summary))),
    status,
    h("div", { class: "row" }, primary("Back to result", () => guarded(showResult)), retry),
  ), { title: task.title, status: "Extra task" });
  save();
}

start();
