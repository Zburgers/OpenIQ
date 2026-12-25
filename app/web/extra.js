// The optional extra tasks. Raw results only, saved with the latest reasoning session.
import { post, sessionPath } from "./api.js";
import { getReport, overview } from "./data.js";
import { h, primary } from "./dom.js";
import { facts, go, link, onLeave, page, primaryLink, reason, show } from "./ui.js";
import { TASKS } from "./tasks/index.js";

export { TASKS };

export async function tasks(alive) {
  const { latestSid } = await overview();
  const done = latestSid ? (await getReport(latestSid)).experimental_tasks ?? {} : {};
  if (!alive()) return;
  show(page(
    h("h1", {}, "Extra tasks"),
    h("p", { class: "lead" }, "Three short tasks, for interest. They show raw results only and do not change your estimated IQ."),
    !latestSid && h("div", { class: "panel" },
      h("p", {}, "These open after the reasoning test, because their results are saved with it."),
      h("div", {}, primaryLink("Go to the reasoning test", "test"))),
    TASKS.map((task) => h("section", {},
      h("h2", {}, task.title),
      h("p", {}, `${task.blurb} About ${task.minutes} minutes.`),
      done[task.id]?.summary && facts(Object.entries(done[task.id].summary)),
      latestSid && h("div", {}, link(done[task.id] ? "Run again" : "Start", `tasks/${task.id}`)))),
  ), { title: "Extra tasks" });
}

export async function runTask(alive, id) {
  const task = TASKS.find((t) => t.id === id);
  const { latestSid } = await overview();
  if (!alive()) return;
  if (!task || !latestSid) return go("tasks", { replace: true });
  if (!document.querySelector("link[data-tasks]")) {
    document.head.append(h("link", { rel: "stylesheet", href: "tasks/tasks.css", "data-tasks": true }));
  }
  const controller = new AbortController();
  const stage = h("div", { id: "task-stage" }, h("p", { class: "muted" }, "Loading"));
  show(page(h("h1", { class: "sr-only" }, task.title), stage),
    { title: task.title, status: task.title, focus: true, action: link("Stop task", "tasks", { class: "btn btn-quiet" }) });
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
    stage.replaceChildren(h("p", {}, "This task stopped because of an error. Nothing was saved."),
      primaryLink("Back to extra tasks", "tasks"));
    return;
  }
  if (controller.signal.aborted || !outcome) return;
  showOutcome(task, latestSid, outcome);
}

function showOutcome(task, sid, outcome) {
  const status = h("p", { role: "status" });
  const retry = primary("Try saving again", save, { hidden: true });
  async function save() {
    retry.hidden = true;
    status.textContent = "Saving";
    try {
      await post(`${sessionPath(sid)}/tasks/${encodeURIComponent(task.id)}`, outcome);
      status.textContent = "Saved with your reasoning session.";
    } catch (err) {
      status.textContent = `${reason(err)} This result is not saved yet.`;
      retry.hidden = false;
    }
  }
  show(page(
    h("h1", {}, `${task.title}: raw result`),
    h("p", {}, "This task is uncalibrated. It does not affect your estimated IQ."),
    h("div", { class: "panel" }, facts(Object.entries(outcome.summary))),
    status,
    h("div", { class: "row" }, retry, link("Back to extra tasks", "tasks")),
  ), { title: task.title });
  save();
}
