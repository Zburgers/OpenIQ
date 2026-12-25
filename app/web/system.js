// System checks, versions, and the timeline of one session.
import { optional, sessionPath } from "./api.js";
import { overview } from "./data.js";
import { h } from "./dom.js";
import { facts, link, section, sheet, show, when } from "./ui.js";

const words = (key) => key.replaceAll("_", " ");
const text = (v) => (v !== null && typeof v === "object" ? JSON.stringify(v) : v);

export async function system(alive, chosen) {
  const [info, seen] = await Promise.all([optional("/system"), overview()]);
  const sid = chosen ?? seen.latestSid;
  const timeline = sid ? await optional(`${sessionPath(sid)}/timeline`) : null;
  if (!alive()) return;

  const { checks = [], ...rest } = info ?? {};
  // Versions may arrive nested or flat; show either as one list.
  const rows = Object.entries(rest).flatMap(([k, v]) =>
    (v !== null && typeof v === "object" && !Array.isArray(v) ? Object.entries(v) : [[k, v]]));
  const failed = checks.filter((c) => !c.ok).length;

  show(sheet(
    h("div", { class: "hero" },
      h("h1", {}, "System"),
      h("p", { class: "lead" }, !info ? "The system check is not available on this server."
        : failed ? `${failed} of ${checks.length} checks failed.` : `All ${checks.length} checks pass.`)),
    checks.length > 0 && section("Checks", h("ul", { class: "checks" }, checks.map((c) => h("li", {},
      h("strong", {}, c.ok ? "Pass" : "Fail"),
      h("div", { class: "cap" }, words(c.name), c.detail && h("span", { class: "sub" }, c.detail)))))),
    rows.length > 0 && section("Versions and files",
      h("div", { class: "small" }, facts(rows.map(([k, v]) => [words(k), text(v)])))),
    section("Session timeline",
      !sid ? h("p", {}, "A timeline appears here after you finish a reasoning session.")
        : !timeline ? h("p", {}, "No timeline is available for this session.")
          : h("ol", { class: "timeline" }, timeline.map((e) => h("li", {},
            h("span", { class: "muted" }, when(e.at_ist, { seconds: true })),
            h("div", { class: "cap" }, words(e.event), e.detail && h("span", { class: "sub" }, text(e.detail)))))),
      seen.matrix.length > 1 && [
        h("h3", {}, "Other sessions"),
        h("div", { class: "row" }, seen.matrix.filter((m) => m.session_id !== sid).slice(0, 8).map((m) =>
          link(when(m.completed_at_ist), `system/${encodeURIComponent(m.session_id)}`))),
      ]),
  ), { title: "System" });
}
