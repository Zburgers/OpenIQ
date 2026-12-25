// The reasoning result: the number, the reasons, and the working.
import { call, sessionPath } from "./api.js";
import { BANDS, bandOf, bandSpread, bandsIn } from "./bands.js";
import { countBar, fmt, informationChart, intervalChart, iqRuler, settlingChart } from "./charts.js";
import { getReport } from "./data.js";
import { button, h } from "./dom.js";
import { cell, loadPalette } from "./test.js";
import {
  details, doi, duration, facts, guarded, link, page, plural, primaryLink, saveFile, section, sheet, show, when,
} from "./ui.js";

export const IQ_NAME = "Estimated IQ (matrix reasoning)";
export const IQ_CAVEAT = "This is an experimental estimate from one kind of puzzle. It is not a Full Scale IQ.";
const KINDS = { strength: "Strength", cost: "Cost", pace: "Pace", pattern: "Pattern", caution: "Caution" };
const RESULTS = { correct: "Right", wrong: "Wrong", skipped: "Skipped", not_reached: "Not reached" };

export const range = ([lo, hi]) => `${lo} to ${hi}`;

export function limitNote(iq) {
  if (iq.at_ceiling) return "You reached the top of what this test can measure. The true value may be higher than it can show.";
  if (iq.at_floor) return "You are at the bottom of what this test can measure. The true value may be lower than it can show.";
  return null;
}

export function iqMeaning(iq) {
  // A percentile rounded to 0 or 100 does not mean nobody or everybody.
  const share = (p) => (p <= 0 ? "fewer than 1" : p >= 100 ? "more than 99" : String(p));
  const [lo, hi] = iq.percentile_range.map(share);
  return `If the assumptions hold, about ${share(iq.percentile)} in 100 people would score lower than this. Your answers also fit anything from ${lo} to ${hi} in 100.`;
}

/** Every IQ range, with the one the estimate falls in and the ones the 95% range touches. */
export function bandTable(iq) {
  const mine = iq && bandOf(iq.estimate);
  const touched = iq ? bandsIn(iq.range95) : [];
  return table("IQ ranges and what they are called", ["IQ", "Range", "People in it", iq && "You"].filter(Boolean), BANDS.map((b) =>
    h("tr", { class: b === mine ? "mine" : undefined },
      h("th", { scope: "row" }, b.scale),
      h("td", {}, b.name),
      h("td", {}, b.share),
      iq && h("td", {}, b === mine ? "You are here" : touched.includes(b) ? "Possible" : ""))), { class: "band-table" });
}

export function iqHero(iq) {
  const band = bandOf(iq.estimate);
  return [
    h("h1", { class: "hero-title" },
      h("span", {}, IQ_NAME), h("strong", { class: "hero-number" }, String(iq.estimate))),
    h("p", { class: "verdict" }, band.verdict),
    h("p", { class: "hero-range" }, h("strong", {}, band.name), `. ${band.line}`),
    h("p", { class: "hero-range" }, "95% range ", h("strong", {}, range(iq.range95)), `. ${bandSpread(iq.range95)}`),
    iqRuler(iq),
    bandTable(iq),
    h("p", { class: "lead" }, iqMeaning(iq)),
    limitNote(iq) && h("p", { class: "remark" }, limitNote(iq)),
    h("p", {}, IQ_CAVEAT),
  ];
}

function table(caption, heads, rows, props = {}) {
  return h("table", props,
    h("caption", { class: "sr-only" }, caption),
    h("thead", {}, h("tr", {}, heads.map((t) => h("th", { scope: "col" }, t)))),
    h("tbody", {}, rows));
}

// ---------- why this number

function comparison(caption, first, rows) {
  return table(caption, [first, "Right and expected"], rows.map(({ name, plain, ...r }) => h("tr", {},
    h("th", { scope: "row" }, name, plain && h("span", { class: "sub" }, plain)),
    h("td", {}, countBar(r),
      h("span", { class: "sub" }, `${r.correct} of ${r.n} right, ${r.expected.toFixed(1)} expected`)))),
  { class: "compare-table" });
}

function nearMisses({ count, definition, iq_if_right: iq }) {
  if (!count) return `None. A near miss is an answer that was ${definition}.`;
  const worth = iq === null || iq === undefined ? ""
    : ` Had ${count === 1 ? "it" : "they"} been right, the estimate would have been ${iq}.`;
  return `${plural(count, "answer")} ${count === 1 ? "was" : "were"} ${definition}.${worth}`;
}

function why(insights) {
  if (!insights) return section("Why this number", h("p", {}, "The breakdown is not available for this session."));
  const { drivers = [], by_rule: rules = [], by_complexity: complexity = [], near_misses: near, pace } = insights;
  return section("Why this number",
    h("p", { class: "lead" }, insights.headline),
    drivers.length > 0 && h("ul", { class: "drivers" }, drivers.map((d) => h("li", {},
      h("span", { class: "kind" }, KINDS[d.kind] ?? "Note"),
      h("div", {}, h("h3", {}, d.title), h("p", {}, d.detail),
        d.evidence && h("p", { class: "muted small" }, d.evidence))))),
    rules.length > 0 && [
      h("h3", {}, "By kind of rule"),
      h("p", { class: "small muted" }, "The bar is what you got right. The upright mark is what the model expects at your level. One puzzle can use several rules, so it can count in several rows."),
      comparison("Right and expected answers by kind of rule", "Rule", rules.map((r) => ({ ...r, name: r.rule }))),
    ],
    complexity.length > 0 && [
      h("h3", {}, "By number of rules in the puzzle"),
      comparison("Right and expected answers by number of rules", "Rules", complexity.map((r) => ({ ...r, name: plural(r.rules, "rule") }))),
    ],
    near && [h("h3", {}, "Near misses"), h("p", {}, nearMisses(near))],
    pace && [h("h3", {}, "Pace"), facts([
      ["Median time when right", pace.median_ms_correct ? duration(pace.median_ms_correct) : "none right"],
      ["Median time when wrong", pace.median_ms_wrong ? duration(pace.median_ms_wrong) : "none wrong"],
      ["Median time, first half", duration(pace.first_half_ms)],
      ["Median time, second half", pace.second_half_ms ? duration(pace.second_half_ms) : "not recorded"],
    ])],
    insights.reliability_note && h("p", { class: "remark" }, insights.reliability_note));
}

// ---------- how it was worked out

/** Width of the band around each step, in IQ points per unit of theta, taken from the report's own two ranges. */
function iqPerTheta({ iq, score }) {
  const width = score.ci95[1] - score.ci95[0];
  return width > 0 ? (iq.measurement_only_range95[1] - iq.measurement_only_range95[0]) / width : null;
}

function settling(report) {
  const steps = (report.trace ?? []).filter((t) => t.result !== "not_reached" && Number.isFinite(t.iq_after));
  if (!report.iq || !steps.length) return null;
  const slope = iqPerTheta(report);
  const rows = steps.map((t) => {
    const half = 1.96 * t.se_after * slope;
    return { n: t.n, iq: t.iq_after, right: t.result === "correct", ...(slope && { lo: t.iq_after - half, hi: t.iq_after + half }) };
  });
  return [
    h("h3", {}, "The estimate after each answer"),
    settlingChart(rows),
    h("p", { class: "small muted" }, "Filled points are right answers, open points are wrong or skipped. The shaded band is the uncertainty from the puzzles alone. It usually narrows as answers come in."),
  ];
}

function itemTable(trace) {
  return [
    h("h3", {}, "Item by item"),
    h("p", { class: "small muted" }, "Difficulty is on the same scale as theta: higher is harder. Chance is how likely the model thinks a right answer was at your final level."),
    table("Each item and its result", ["Item", "Rules", "Difficulty", "Result", "Time", "Chance"],
      trace.map((t) => h("tr", { class: t.surprise === "unexpected" ? "unexpected" : undefined },
        h("th", { scope: "row" }, String(t.n)),
        h("td", {}, String(t.rules ?? "")),
        h("td", {}, Number.isFinite(t.difficulty) ? fmt(t.difficulty) : ""),
        h("td", {}, RESULTS[t.result] ?? t.result,
          t.surprise === "unexpected" && h("span", { class: "sub" }, "unexpected")),
        h("td", {}, t.result !== "not_reached" && Number.isFinite(t.rt_ms) ? duration(t.rt_ms) : ""),
        h("td", {}, Number.isFinite(t.chance) ? `${Math.round(t.chance * 100)}%` : ""))),
      { class: "items-table" }),
  ];
}

function working(report) {
  const { iq, trace } = report;
  return section("How it was worked out",
    iq && h("p", {}, `Your answers place you on the scale of the original study. That is then converted to the usual IQ scale, where the average is 100. The puzzles alone would allow ${range(iq.measurement_only_range95)}. The full range is ${range(iq.range95)}, because nobody has measured how the study's sample compares with everyone else.`),
    settling(report),
    iq?.assumptions?.length > 0 && [
      h("h3", {}, "What the number assumes"),
      h("p", { class: "small muted" }, "Normal(110, 5) means a best guess of 110 with a standard deviation of 5."),
      table("Assumptions and their sources", ["Assumption", "Value", "Basis"], iq.assumptions.map((a) => h("tr", {},
        h("th", { scope: "row" }, a.name), h("td", {}, a.value),
        h("td", {}, a.basis, a.doi && h("span", { class: "sub" }, doi(a.doi))))), { class: "stack-table" }),
    ],
    iq?.sensitivity?.length > 0 && [
      h("h3", {}, "If an assumption is off"),
      facts(iq.sensitivity.map((s) => [s.label, String(s.estimate)])),
    ],
    trace?.length > 0 && itemTable(trace));
}

// ---------- technical detail

function technical(report) {
  const { score, reference, quality: q, descriptive: d } = report;
  const counts = [["Correct", `${d.n_correct} of ${d.n_observed}`]];
  if (d.n_skipped) counts.push(["Skipped", `${d.n_skipped}, counted as wrong`]);
  if (d.n_not_reached) counts.push(["Not reached", `${d.n_not_reached} of ${d.n_total}, left out`]);
  return section("Details",
    details("Quality of this sitting", facts([
      ...counts,
      ["Window lost focus", plural(q.focus_loss_count, "time")],
      ["Page hidden", plural(q.visibility_hidden_count, "time")],
      ["Earlier completed sessions", q.prior_completed_sessions
        ? `${q.prior_completed_sessions}. This is a retake, so familiarity may have changed the result.` : "none"],
      ["Median time per item", duration(q.median_rt_ms)],
      ["Total time", duration(q.total_time_ms)],
    ]), reviewedBefore(q) && h("p", {}, "The items were reviewed before this retake, so the result may be too high.")),
    details("Theta and the reference sample",
      score && [
        h("p", {}, `Theta is ${fmt(score.theta_eap)}, with a standard error of ${fmt(score.se_eap)} and a 95% interval from ${fmt(score.ci95[0])} to ${fmt(score.ci95[1])}. It is the position on the published scale of the original study.`),
        intervalChart(score),
      ],
      h("p", {}, reference.text),
      h("p", { class: "small muted" }, `${reference.citation}. `, doi(reference.doi))),
    report.information?.length > 1 && details("Where the test measures best",
      h("p", {}, "Higher means more precise. This describes the items in the form. It is not a distribution of people."),
      informationChart(report.information)),
    details("Limitations", h("ul", {}, report.limitations.map((t) => h("li", {}, t)))),
    details("Versions", facts([
      ...Object.entries(report.versions).map(([k, v]) => [k.replaceAll("_", " "), v]),
      report.iq && ["iq method version", report.iq.method_version],
      ["completed", when(report.completed_at_ist)],
    ].filter(Boolean))));
}

/** The quality block says when the items had been reviewed before a retake. */
const reviewedBefore = (q) => Object.entries(q).some(([k, v]) => k.includes("review") && Boolean(v));

export const noEstimate = (report) => (!report.descriptive.n_observed
  ? "The test ended before the first scored item, so there is nothing to estimate."
  : report.score ? "The IQ estimate is not available for this session."
    : "There were not enough answers to work one out.");

export async function result(alive, sid) {
  const report = await getReport(sid);
  if (!alive()) return;
  const answered = report.descriptive.n_observed > 0;
  const id = encodeURIComponent(sid);
  const json = () => saveFile("openiq-report.json", "application/json", JSON.stringify(report, null, 2));
  show(sheet(
    h("div", { class: "hero" }, report.iq ? iqHero(report.iq) : [
      h("h1", {}, "No IQ estimate"),
      h("p", { class: "lead" }, noEstimate(report)),
    ]),
    report.iq && report.versions.form_id === "dev" && h("p", { class: "remark" }, "This sitting used the short development form. Its number is only for checking that the app works."),
    answered && why(report.insights),
    answered && (report.iq || report.trace?.length > 0) && working(report),
    technical(report),
    section("Next",
      h("div", { class: "row" },
        primaryLink("Back to your steps", ""),
        link("Cognitive tests", "tasks"),
        h("a", { class: "btn", href: `/api${sessionPath(sid)}/report.md`, download: "openiq-report.md" }, "Download Markdown"),
        button("Download JSON", json)),
      h("div", { class: "row" },
        link("Session timeline", `system/${id}`),
        link("Review the items", `result/${id}/review`)),
      h("p", { class: "small muted" }, "Reviewing shows every puzzle with its answer, which spoils a retake.")),
  ), { title: "Reasoning result" });
}

// ---------- item review

export async function review(alive, sid) {
  const back = link("Back to result", `result/${encodeURIComponent(sid)}`);
  show(page(
    h("h1", {}, "Review the items?"),
    h("p", { class: "lead" }, "This shows every puzzle with its answer. If you take the test again, the result will no longer mean much."),
    h("p", {}, "Opening it is recorded, and a later retake says so."),
    h("div", { class: "row" }, back, button("Show the answers", () => guarded((current) => reviewItems(current, sid)))),
  ), { title: "Review the items" });
}

async function reviewItems(alive, sid) {
  await loadPalette();
  const items = await call(`${sessionPath(sid)}/review`);
  if (!alive()) return;
  show(page(
    h("h1", {}, "Item review"),
    items.map((item) => h("section", { class: "review-item" },
      h("h2", {}, `Item ${item.n}`, h("span", { class: "sub" }, RESULTS[item.result] ?? item.result)),
      h("figure", { class: "stem" }, h("img", {
        src: item.stem_url, loading: "lazy", alt: `Matrix for item ${item.n}. The bottom right cell is empty.`,
      })),
      h("div", { class: "compare" },
        h("figure", {}, cell(item.response ?? "", "Your answer"),
          h("figcaption", {}, item.response ? "Your answer" : "No answer")),
        h("figure", {}, cell(item.solution, "Correct cell"), h("figcaption", {}, "Correct cell"))))),
    h("div", {}, link("Back to result", `result/${encodeURIComponent(sid)}`)),
  ), { title: "Item review" });
}
