// Every finished test in the profile in use, newest first.
import { bandOf } from "./bands.js";
import { overview } from "./data.js";
import { h } from "./dom.js";
import { taskById } from "./extra.js";
import { page, plural, primaryLink, show, when } from "./ui.js";

/** Every kind of result as one list. */
export function pastRows({ matrix, personality, tasks }) {
  return [
    ...matrix.map((m) => ({
      at: m.completed_at_ist, name: "Reasoning", path: `result/${encodeURIComponent(m.session_id)}`,
      text: [
        Number.isFinite(m.iq) ? `IQ ${m.iq}, ${bandOf(m.iq).name.toLowerCase()}, range ${m.range95[0]} to ${m.range95[1]}` : "No estimate",
        `${m.n_correct} of ${m.n_total} right`,
      ].join(". "),
    })),
    ...personality.map((p) => ({
      at: p.completed_at_ist, name: "Personality", path: `personality/result/${encodeURIComponent(p.id)}`,
      text: p.domains.map((d) => `${d.name} ${Math.round(d.percentile)}`).join(", "),
    })),
    ...tasks.map((t) => ({
      at: t.completed_at_ist, name: taskById(t.task)?.title ?? t.task, path: "tasks",
      text: Object.entries(t.summary).map(([k, v]) => `${k}: ${v}`).join(". "),
    })),
  ].sort((a, b) => (a.at < b.at ? 1 : -1)); // same format and zone, so text order is time order
}

export const pastList = (rows) => h("ul", { class: "past" }, rows.map((p) => h("li", {},
  h("a", { href: `#/${p.path}` }, p.name),
  h("span", {}, p.text),
  h("span", { class: "muted small" }, when(p.at)))));

export async function history(alive) {
  const seen = await overview();
  if (!alive()) return;
  const rows = pastRows(seen);
  const { name } = seen.meta.profile;
  const open = seen.meta.open_session;
  show(page(
    h("h1", {}, "History"),
    h("p", { class: "lead" }, rows.length ? `${plural(rows.length, "finished test")} for ${name}, newest first.` : `${name} has not finished a test yet.`),
    open && h("div", { class: "panel" },
      h("p", {}, `A reasoning test is unfinished, at ${open.stage === "practice" ? "practice item" : "item"} ${open.position} of ${open.total}.`),
      h("div", {}, primaryLink("Resume", "test/run"))),
    rows.length > 0 && pastList(rows),
    !rows.length && !open && h("div", {}, primaryLink("Go to the steps", "")),
    seen.matrix.length > 1 && h("p", { class: "small muted" }, "Your first reasoning test is the fairest one. Later ones can come out higher because the puzzles are familiar."),
  ), { title: "History" });
}
