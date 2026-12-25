// Home: the three steps, where each one stands, and past results.
import { bandOf } from "./bands.js";
import { getReport, overview } from "./data.js";
import { h } from "./dom.js";
import { TASKS } from "./extra.js";
import { pastList, pastRows } from "./history.js";
import { draftCount, standout } from "./personality.js";
import { bandTable } from "./result.js";
import { details, link, plural, primaryLink, section, sheet, show } from "./ui.js";

const PERSONALITY_ITEMS = 120;
const PAST_SHOWN = 5;

function step(n, { title, blurb, state, headline, action }) {
  return h("li", { class: "step" },
    h("span", { class: "step-n", "aria-hidden": "true" }, String(n)),
    h("div", { class: "step-main" }, h("h2", {}, title), h("p", {}, blurb), h("p", { class: "step-state" }, state)),
    headline && h("p", { class: "step-headline" }, h("strong", { class: headline.words ? "words" : undefined }, headline.value), h("span", {}, headline.text)),
    h("div", { class: "step-action" }, action));
}

export async function home(alive) {
  const { meta, matrix, personality, saved, latestSid } = await overview();
  const report = latestSid ? await getReport(latestSid) : null;
  if (!alive()) return;

  const iq = report?.iq;
  const running = saved && saved.stage !== "complete" ? saved : null;
  const answered = draftCount();
  const about = personality[0];
  const top = about && standout(about.domains);
  const tasksDone = Object.keys(report?.experimental_tasks ?? {}).length;
  const allDone = latestSid && about && !running && !answered;
  const first = !running && !latestSid && !about && !answered;
  // One primary action: whatever comes next.
  const missing = !meta.n_scored; // the puzzle files are not installed
  const next = !missing && (running || !latestSid) ? 1 : !about ? 2 : !missing && tasksDone < TASKS.length ? 3 : 0;
  const act = (n, label, path) => (n === next ? primaryLink : link)(label, path);

  const steps = [
    step(1, {
      title: "Reasoning test",
      blurb: missing ? "Matrix puzzles that give an estimated IQ. The puzzle files are not installed."
        : `${meta.n_scored} matrix puzzles, no time limit. Gives an estimated IQ with its range.`,
      state: missing ? "Needs the puzzle files" : running ? `In progress, at ${running.stage === "practice" ? "practice item" : "item"} ${running.position} of ${running.total}`
        : latestSid ? "Done" : "Not started",
      headline: latestSid && !running && iq && { value: String(iq.estimate), text: `${bandOf(iq.estimate).name}. Estimated IQ, range ${iq.range95[0]} to ${iq.range95[1]}` },
      action: missing ? link("How to add them", "test") : running ? act(1, "Resume", "test/run")
        : latestSid ? [link("See result", `result/${encodeURIComponent(latestSid)}`), link("Take again", "test", { class: "btn btn-quiet" })]
          : act(1, "Start the reasoning test", "test"),
    }),
    step(2, {
      title: "Personality",
      blurb: `${PERSONALITY_ITEMS} short statements about you. Gives five broad traits and what is under them.`,
      state: answered ? `In progress, ${answered} of ${PERSONALITY_ITEMS} answered` : about ? "Done" : "Not started",
      headline: top && !answered && { words: true, value: top.name, text: `stands out most, ${top.text}` },
      action: answered ? act(2, "Resume", "personality/take")
        : about ? [link("See result", `personality/result/${encodeURIComponent(about.id)}`), link("Take again", "personality", { class: "btn btn-quiet" })]
          : act(2, "Start", "personality"),
    }),
    step(3, {
      title: "Extra tasks",
      blurb: `${TASKS.map((t) => t.title).join(", ")}. Raw results only, for interest.`,
      state: !latestSid ? "Opens after the reasoning test" : tasksDone >= TASKS.length ? "Done"
        : tasksDone ? `In progress, ${tasksDone} of ${TASKS.length} done` : "Not started",
      action: latestSid && act(3, tasksDone ? "Open" : "Start", "tasks"),
    }),
  ];

  const past = pastRows({ matrix, personality });

  show(sheet(
    h("div", { class: "hero" },
      h("h1", {}, first ? "See how you reason, and what you are like" : "Your steps"),
      h("p", { class: "lead" }, first
        ? `Three steps, on this computer only. ${missing ? "Start with the personality questions." : "Start with the puzzles."} You can stop at any point and come back.`
        : allDone ? "Both main steps are done. Your summary puts them on one page."
          : "Pick up where you left off. Everything stays on this computer."),
      allDone && h("div", {}, link("Open your summary", "profile"))),
    h("ol", { class: "steps" }, steps),
    details("What the IQ numbers mean", bandTable(), h("p", { class: "small muted" }, "100 is the middle. This test tops out around 133.")),
    past.length > 0 && section("Past results", pastList(past.slice(0, PAST_SHOWN)),
      past.length > PAST_SHOWN && h("div", {}, link(`See all ${past.length}`, "history"))),
    meta.form_id === "dev" && h("p", { class: "muted small" }, `Development form, ${plural(meta.n_scored, "item")}. Results are only for checking the app.`),
  ), { title: null });
}
