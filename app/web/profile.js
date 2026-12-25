// One page with everything done so far. Prints on paper and downloads as JSON or Markdown.
import { bandOf, bandSpread } from "./bands.js";
import { getPersonality, getReport, overview } from "./data.js";
import { button, h } from "./dom.js";
import { domainRow } from "./personality.js";
import { IQ_CAVEAT, IQ_NAME, iqHero, limitNote, noEstimate, range } from "./result.js";
import { facts, page, primaryLink, saveFile, section, sheet, show, when } from "./ui.js";
import { TASKS, taskRecord } from "./extra.js";
import { typeLink } from "./types.js";

export async function profile(alive) {
  const seen = await overview();
  const { name } = seen.meta.profile;
  const [reasoning, personality] = await Promise.all([
    seen.latestSid ? getReport(seen.latestSid) : null,
    seen.personality[0] ? getPersonality(seen.personality[0].id) : null,
  ]);
  if (!alive()) return;
  if (!reasoning && !personality && !seen.tasks.length) {
    return show(page(
      h("h1", {}, "Your summary"),
      h("p", { class: "lead" }, "Nothing here yet. It fills in as you finish each step."),
      h("div", {}, primaryLink("Go to the steps", ""))), { title: "Summary" });
  }
  const all = { reasoning, personality, cognitive_tests: seen.tasks };
  const done = TASKS.map((t) => [t, taskRecord(seen.tasks, t)]).filter(([, r]) => r);
  const drivers = reasoning?.insights?.drivers ?? [];
  show(sheet(
    h("div", { class: "hero" },
      h("p", { class: "doc-title" }, `OpenIQ summary for ${name}`),
      reasoning?.iq ? iqHero(reasoning.iq) : h("h1", {}, "Your summary")),
    reasoning && section("Reasoning",
      !reasoning.iq && h("p", {}, noEstimate(reasoning)),
      reasoning.insights && h("p", {}, reasoning.insights.headline),
      drivers.length > 0 && h("ul", {}, drivers.map((d) => h("li", {}, h("strong", {}, `${d.title}. `), d.detail))),
      h("p", { class: "small muted" }, `${reasoning.descriptive.n_correct} of ${reasoning.descriptive.n_observed} right. Completed ${when(reasoning.completed_at_ist)}. Form ${reasoning.versions.form_id}.`)),
    personality && section("Personality",
      personality.type && [h("p", { class: "lead" }, typeLink(personality.type), `. ${personality.type.tagline}`), h("p", {}, personality.type.overview)],
      personality.highlights?.length > 0 && h("ul", {}, personality.highlights.map((t) => h("li", {}, t))),
      h("div", {}, personality.domains.map((d) => domainRow(d, { facets: false }))),
      h("p", { class: "small muted" }, `Percentiles, where 50 is the middle of the comparison group. ${personality.reference?.text ?? ""} Completed ${when(personality.completed_at_ist)}.`)),
    done.length > 0 && section("Cognitive tests",
      h("p", { class: "small muted" }, "Your best of each. Raw results, with no comparison group. They do not affect the estimated IQ."),
      facts(done.map(([t, r]) => [t.title, t.score(r.best)]))),
    h("div", { class: "row no-print" },
      button("Print", () => window.print()),
      button("Download Markdown", () => saveFile("openiq-summary.md", "text/markdown", markdown(all, name))),
      button("Download JSON", () => saveFile("openiq-summary.json", "application/json", JSON.stringify(all, null, 2)))),
  ), { title: "Summary" });
}

function markdown({ reasoning, personality, cognitive_tests: tests }, name) {
  const out = [`# OpenIQ summary for ${name}`, ""];
  if (reasoning) {
    const { iq, insights, descriptive: d } = reasoning;
    out.push("## Reasoning", "");
    if (iq) {
      out.push(`**${IQ_NAME}: ${iq.estimate}** (95% range ${range(iq.range95)})`, "", `${bandOf(iq.estimate).verdict} ${bandOf(iq.estimate).name}. ${bandSpread(iq.range95)}`, "", IQ_CAVEAT, "");
      if (limitNote(iq)) out.push(limitNote(iq), "");
    } else out.push(noEstimate(reasoning), "");
    if (insights) {
      out.push(insights.headline, "", ...insights.drivers.map((x) => `- **${x.title}.** ${x.detail}${x.evidence ? ` (${x.evidence})` : ""}`), "");
    }
    out.push(`${d.n_correct} of ${d.n_observed} right. Completed ${when(reasoning.completed_at_ist)}. Form ${reasoning.versions.form_id}.`, "");
  }
  if (personality) {
    const t = personality.type;
    out.push("## Personality", "");
    if (t) out.push(`**${t.name}** (${t.traits.join(", ").toLowerCase()}). ${t.overview}`, "");
    out.push(...(personality.highlights ?? []).map((t) => `- ${t}`), "",
      "| Domain or facet | Percentile |", "|---|---|");
    for (const p of personality.domains) {
      out.push(`| **${p.name}** | ${Math.round(p.percentile)} |`);
      for (const f of p.facets ?? []) out.push(`| ${f.name} | ${Math.round(f.percentile)} |`);
    }
    out.push("", personality.reference?.text ?? "", "", `Completed ${when(personality.completed_at_ist)}.`, "");
  }
  const done = TASKS.map((t) => [t, taskRecord(tests, t)]).filter(([, r]) => r);
  if (done.length) {
    out.push("## Cognitive tests", "", "Best of each. Raw results, with no comparison group.", "", ...done.map(([t, r]) => `- ${t.title}: ${t.score(r.best)}`), "");
  }
  const limits = [...(reasoning?.limitations ?? []), ...(personality?.limitations ?? [])];
  if (limits.length) out.push("## Limitations", "", ...limits.map((t) => `- ${t}`), "");
  return out.join("\n");
}
