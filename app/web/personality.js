// The personality questionnaire (IPIP-NEO-120) and its result.
import { call, post } from "./api.js";
import { percentileBar } from "./charts.js";
import { currentProfile, getPersonality, loadMeta, personalityKey } from "./data.js";
import { button, h, primary } from "./dom.js";
import { savingAs } from "./test.js";
import { TYPE_NOTE, typeHero, typeLink, typeSections } from "./types.js";
import {
  aliveCheck, announce, confirmDialog, details, doi, duration, facts, go, guarded, keepDraft, link, onLeave, ordinal,
  page, primaryLink, reason, section, sheet, show, when,
} from "./ui.js";

/** Unfinished answers, one slot per profile. */
const draft = {
  get(id) {
    try {
      const saved = JSON.parse(localStorage.getItem(personalityKey(id)));
      return saved && typeof saved.answers === "object" && saved.answers ? saved : null;
    } catch { return null; }
  },
  set(id, value) { try { localStorage.setItem(personalityKey(id), JSON.stringify(value)); } catch { /* convenience */ } },
  clear(id) { try { localStorage.removeItem(personalityKey(id)); } catch { /* as above */ } },
};

/** How many statements are answered in the saved draft. */
export const draftCount = () => Object.keys(draft.get(currentProfile())?.answers ?? {}).length;

export async function intro(alive) {
  let bank = null;
  const { profile } = await loadMeta();
  try {
    bank = await call("/personality/items");
  } catch (err) {
    if (!alive()) return;
    if (!err.status) throw err;
    return show(page(
      h("h1", {}, "Personality"),
      h("p", { class: "lead" }, "The questionnaire is not available right now."),
      h("p", {}, reason(err)),
      h("div", { class: "row" }, button("Try again", () => guarded(intro)), link("Home", ""))), { title: "Personality" });
  }
  if (!alive()) return;
  const done = draftCount();
  const restart = button("Start over", async () => {
    if (!await confirmDialog("Start over?", `Your ${done} saved answers will be removed.`, "Start over", "Keep them")) return;
    draft.clear(profile.id);
    go("personality/take");
  });
  show(page(
    h("h1", {}, "Personality"),
    h("p", { class: "lead" }, `${bank.items.length} short statements. Say how accurately each one describes you, and get your type, your strengths and who you fit with.`),
    savingAs(profile.name),
    h("section", {},
      h("h2", {}, "Before you start"),
      h("p", {}, bank.instructions),
      h("ul", {},
        h("li", {}, "There are no right answers. Your first reaction is usually best."),
        h("li", {}, "Press 1 to 5 on a keyboard, or tap. You can go back and change an answer."),
        h("li", {}, "Your answers stay in this browser until the end, so you can stop and come back."))),
    h("div", { class: "row" },
      primaryLink(done ? `Resume, ${done} of ${bank.items.length} answered` : "Start", "personality/take"),
      done > 0 && restart),
  ), { title: "Personality" });
}

export async function take(alive) {
  const bank = await call("/personality/items");
  if (!alive()) return;
  const { items, scale } = bank;
  const owner = currentProfile(); // the answers stay with this profile, whatever other tabs do
  const kept = draft.get(owner);
  const saved = kept?.version === bank.version ? kept : null;
  const answers = { ...saved?.answers };
  const firstOpen = items.findIndex((it) => !answers[it.id]);
  let index = firstOpen === -1 ? items.length : firstOpen;
  const earlierMs = saved?.ms ?? 0;
  const openedAt = performance.now();
  const spent = () => Math.round(earlierMs + performance.now() - openedAt);
  const save = () => {
    if (Object.keys(answers).length) draft.set(owner, { version: bank.version, answers, ms: spent() });
  };
  let timer = null; // set for the short moment a choice stays visible before the next statement
  let sending = false;

  const statement = h("h1", { class: "statement", "aria-live": "polite" });
  const options = scale.map(({ value, label }) => h("button", {
    type: "button", class: "option", onclick: () => choose(value),
  }, h("span", { class: "option-key", "aria-hidden": "true" }, String(value)), h("span", {}, label)));
  const back = button("Back", () => move(index - 1));
  const next = button("Next", () => move(index + 1));
  const track = h("div", { class: "track", "aria-hidden": "true" }, h("span", {}));
  const status = h("p", { role: "alert", class: "notice" });
  const send = primary("See my result", submit);
  const scaleRow = h("div", { class: "options", role: "group", "aria-label": "How accurate is this statement?" }, options);
  const finish = h("div", { class: "finish", hidden: true }, send, status);
  const count = document.getElementById("progress");

  function draw() {
    const over = index >= items.length;
    const answered = Object.keys(answers).length;
    statement.textContent = over ? `All ${items.length} answered` : items[index].text;
    scaleRow.hidden = over;
    finish.hidden = !over;
    options.forEach((b, i) => b.setAttribute("aria-pressed", String(!over && answers[items[index].id] === scale[i].value)));
    back.disabled = sending || index === 0;
    next.disabled = over || !answers[items[index].id];
    count.textContent = over ? "Done" : `${index + 1} of ${items.length}`;
    track.firstChild.style.width = `${(answered / items.length) * 100}%`;
  }

  function move(to) {
    if (sending) return;
    clearTimeout(timer);
    timer = null;
    index = Math.min(items.length, Math.max(0, to));
    draw();
    if (index >= items.length) send.focus();
  }

  function choose(value) {
    if (timer || sending || index >= items.length) return;
    answers[items[index].id] = value;
    save();
    draw();
    timer = setTimeout(() => move(index + 1), 140);
  }

  function onKey(e) {
    if (e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
    if (/^[1-5]$/.test(e.key)) choose(Number(e.key));
    else if (e.key === "ArrowLeft" || e.key === "Backspace") { e.preventDefault(); move(index - 1); }
    else if (e.key === "ArrowRight" && !next.disabled) move(index + 1);
  }

  async function submit() {
    if (sending) return;
    const here = aliveCheck();
    sending = true;
    send.disabled = true;
    back.disabled = true;
    status.textContent = "";
    try {
      const { id } = await post("/personality/results", { answers, duration_ms: spent(), profile_id: owner });
      keepDraft(() => {});
      draft.clear(owner);
      if (here()) go(`personality/result/${encodeURIComponent(id)}`, { replace: true });
    } catch (err) {
      if (!here()) return;
      sending = false;
      send.disabled = false;
      draw();
      status.textContent = `${reason(err)} Your answers are still here. Try again.`;
    }
  }

  show(h("div", { class: "quiz" }, track,
    h("div", { class: "prompt" }, h("p", { class: "muted" }, "How accurately does this describe you?"), statement), scaleRow, finish,
    h("div", { class: "quiz-nav" }, back, h("span", { class: "muted small keys" }, "Keys 1 to 5, arrow left to go back"), next)),
  { title: "Personality", focus: true, action: link("Save and leave", "personality", { class: "btn btn-quiet" }) });
  document.addEventListener("keydown", onKey);
  onLeave(() => { clearTimeout(timer); document.removeEventListener("keydown", onKey); });
  keepDraft(save);
  draw();
  announce("");
}

// ---------- result

const percentile = (d) => [
  percentileBar(d.percentile),
  h("span", { class: "pct" }, String(Math.round(d.percentile)), h("span", { class: "sr-only" }, " percentile")),
];

export function domainRow(domain, { open = false, facets = true } = {}) {
  const head = [h("span", { class: "domain-name" }, domain.name), ...percentile(domain)];
  if (!facets || !domain.facets?.length) return h("div", { class: "domain" }, h("div", { class: "domain-head" }, head));
  return h("div", { class: "domain" },
    h("div", { class: "domain-head" }, head),
    domain.summary && h("p", {}, domain.summary),
    h("details", { open }, h("summary", {}, `Show ${domain.facets.length} facets`, h("span", { class: "sr-only" }, ` of ${domain.name}`)),
      h("ul", { class: "facets" }, domain.facets.map((f) => h("li", {},
        h("div", { class: "domain-head" }, h("span", {}, f.name), ...percentile(f)),
        f.summary && h("p", { class: "small muted" }, f.summary))))));
}

export async function personalityResult(alive, id) {
  const r = await getPersonality(id);
  if (!alive()) return;
  show(sheet(
    h("div", { class: "hero" },
      r.type ? [h("p", { class: "muted" }, "Your personality type"), typeHero(r.type)] : h("h1", {}, "Your personality profile"),
      r.type?.near.length > 0 && h("p", { class: "remark" }, "You are close to the middle on ",
        r.type.near.map((n, i) => [i > 0 && (i === r.type.near.length - 1 ? " and " : ", "), `${n.sides[0].toLowerCase()} or ${n.sides[1].toLowerCase()}`]),
        ". These may fit you just as well: ", r.type.near.map((n, i) => [i > 0 && ", ", typeLink(n.type)]), "."),
      r.type && h("div", { class: "row" }, primaryLink("Compare with other people", "people"), link("See all sixteen types", "types"))),
    r.type && typeSections(r.type, { stress: r.type.stress, mine: true }),
    section("What stands out",
      r.highlights?.length > 0 && h("ul", { class: "highlights" }, r.highlights.map((t) => h("li", {}, t)))),
    section("Five domains",
      r.type && h("p", { class: "small muted" }, TYPE_NOTE),
      h("p", { class: "small muted" }, "Each number is a percentile. 70 means higher than about 70 in 100 people in the comparison group. The mark on each bar is 50, the middle. Higher is not better."),
      r.domains.map((d) => domainRow(d))),
    r.reference && section("Who you are compared with",
      h("p", {}, r.reference.text),
      facts([["People in the group", r.reference.n ? r.reference.n.toLocaleString("en") : null]]),
      h("p", { class: "small muted" }, `${r.reference.citation} `, r.reference.doi && doi(r.reference.doi))),
    section("Read this with care",
      h("ul", {}, [...(r.quality?.notes ?? []), ...(r.limitations ?? [])].map((t) => h("li", {}, t))),
      facts([
        ["Time taken", duration(r.quality?.duration_ms)],
        ["Longest run of the same answer", r.quality?.longest_same_answer_run],
        ["Completed", when(r.completed_at_ist)],
      ])),
    section("Next", h("div", { class: "row" }, primaryLink("Back to your steps", ""), link("Full summary", "profile"))),
  ), { title: "Personality profile" });
}

/** The domain furthest from the middle, for one-line summaries. */
export function standout(domains) {
  const d = [...domains].sort((a, b) => Math.abs(b.percentile - 50) - Math.abs(a.percentile - 50))[0];
  return d && { name: d.name, text: `${ordinal(Math.round(d.percentile))} percentile` };
}
