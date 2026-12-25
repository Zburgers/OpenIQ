// The short cognitive tests. Raw results only: there is no comparison group for them.
import { call, post } from "./api.js";
import { currentProfile } from "./data.js";
import { h, primary } from "./dom.js";
import { facts, go, link, onLeave, page, primaryLink, reason, section, sheet, show, when } from "./ui.js";
import { TASKS } from "./tasks/index.js";

export { TASKS };
export const taskById = (id) => TASKS.find((t) => t.id === id);

/** Best and latest result for each test, from newest-first rows. */
export function taskRecord(rows, task) {
  const mine = rows.filter((r) => r.task === task.id);
  if (!mine.length) return null;
  const scores = mine.map((r) => r.score);
  return { best: (task.better === "high" ? Math.max : Math.min)(...scores), latest: mine[0], times: mine.length };
}

export async function tasks(alive) {
  const rows = await call("/tasks");
  if (!alive()) return;
  const areas = [...new Set(TASKS.map((t) => t.area))];
  show(sheet(
    h("div", { class: "hero" },
      h("h1", {}, "Cognitive tests"),
      h("p", { class: "lead" }, "Nine short tests of memory, speed, focus and reasoning. Take them in any order, as often as you like."),
      h("p", {}, "They show raw results. Nobody has measured what is average for these versions, so compare with yourself and your group. They never change your estimated IQ.")),
    areas.map((area) => section(area, h("ul", { class: "tests" }, TASKS.filter((t) => t.area === area).map((task) => {
      const record = taskRecord(rows, task);
      return h("li", {},
        h("div", {},
          h("h3", {}, task.title),
          h("p", {}, `${task.blurb} About ${task.minutes} minutes.`),
          record && h("p", { class: "small muted" }, `Best: ${task.score(record.best)}. Last: ${task.score(record.latest.score)}, ${when(record.latest.completed_at_ist)}.`)),
        link(record ? "Run again" : "Start", `tasks/${task.id}`, { "aria-label": `${record ? "Run again" : "Start"}: ${task.title}` }));
    })))),
  ), { title: "Cognitive tests" });
}

export async function runTask(alive, id) {
  const task = taskById(id);
  if (!task) return go("tasks", { replace: true });
  const owner = currentProfile();
  if (!document.querySelector("link[data-tasks]")) {
    document.head.append(h("link", { rel: "stylesheet", href: "tasks/tasks.css", "data-tasks": true }));
  }
  const controller = new AbortController();
  const stage = h("div", { id: "task-stage" }, h("p", { class: "muted" }, "Loading"));
  show(page(h("h1", { class: "sr-only" }, task.title), stage),
    { title: task.title, status: task.title, focus: true, action: link("Stop test", "tasks", { class: "btn btn-quiet" }) });
  onLeave(() => controller.abort());

  let outcome;
  try {
    const { run } = await task.load();
    if (controller.signal.aborted) return;
    stage.replaceChildren();
    const seed = crypto.getRandomValues(new Uint32Array(1))[0];
    outcome = await run(stage, { signal: controller.signal, seed });
  } catch (err) {
    if (controller.signal.aborted) return;
    console.error(err);
    stage.replaceChildren(h("p", {}, "This test stopped because of an error. Nothing was saved."),
      primaryLink("Back to the tests", "tasks"));
    return;
  }
  if (controller.signal.aborted || !outcome || !alive()) return;
  showOutcome(task, owner, outcome);
}

function showOutcome(task, owner, outcome) {
  const status = h("p", { role: "status" });
  const retry = primary("Try saving again", save, { hidden: true });
  async function save() {
    retry.hidden = true;
    status.textContent = "Saving";
    try {
      await post(`/tasks/${task.id}`, { ...outcome, profile_id: owner });
      status.textContent = "Saved to your history.";
    } catch (err) {
      status.textContent = `${reason(err)} This result is not saved yet.`;
      retry.hidden = false;
    }
  }
  show(page(
    h("p", { class: "muted" }, task.title),
    h("h1", { class: "score" }, task.score(outcome.score)),
    h("div", { class: "panel" }, facts(Object.entries(outcome.summary))),
    status,
    h("div", { class: "row" }, retry, link("Run again", `tasks/${task.id}`, { onclick: (e) => { e.preventDefault(); go(`tasks/${task.id}`); } }),
      link("All tests", "tasks"), link("Group leaderboards", "people")),
  ), { title: task.title });
  save();
}
