// Routes. The hash names the screen, so refresh, Back and bookmarks all work.
import { loadMeta } from "./data.js";
import { h } from "./dom.js";
import { runTask, tasks } from "./extra.js";
import { history } from "./history.js";
import { home } from "./home.js";
import { intro, personalityResult, take } from "./personality.js";
import { compare, people, personPage, rate } from "./people.js";
import { profile } from "./profile.js";
import { profiles } from "./profiles.js";
import { result, review } from "./result.js";
import { system } from "./system.js";
import { stopScoring, testRun, testStart } from "./test.js";
import { typePage, types } from "./types.js";
import { beginRoute, guarded, onRender, page, primaryLink, show } from "./ui.js";

const ROUTES = [
  [/^$/, home],
  [/^test$/, testStart],
  [/^test\/run$/, testRun],
  [/^result\/([^/]+)$/, result],
  [/^result\/([^/]+)\/review$/, review],
  [/^personality$/, intro],
  [/^personality\/take$/, take],
  [/^personality\/result\/([^/]+)$/, personalityResult],
  [/^history$/, history],
  [/^people$/, people],
  [/^people\/person\/([^/]+)$/, personPage],
  [/^people\/compare\/([^/]+)\/([^/]+)$/, compare],
  [/^people\/rate\/([^/]+)$/, rate],
  [/^types$/, types],
  [/^types\/([^/]+)$/, typePage],
  [/^profile$/, profile],
  [/^profiles$/, profiles],
  [/^system(?:\/([^/]+))?$/, system],
  [/^tasks$/, tasks],
  [/^tasks\/([^/]+)$/, runTask],
];

function decode(part) {
  try { return part && decodeURIComponent(part); } catch { return part; }
}

function render() {
  beginRoute();
  stopScoring();
  const path = location.hash.replace(/^#\/?/, "").replace(/\/$/, "");
  for (const [pattern, screen] of ROUTES) {
    const match = path.match(pattern);
    if (match) {
      return guarded(async (alive) => {
        await loadMeta();
        if (alive()) await screen(alive, ...match.slice(1).map(decode));
      });
    }
  }
  show(page(h("h1", {}, "Page not found"), h("div", {}, primaryLink("Home", ""))), { title: "Not found" });
}

onRender(render);
window.addEventListener("hashchange", render);
render();
