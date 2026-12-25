// The group: leaderboards, match rates, ratings of each other, and codes for people on other computers.
import { call, post } from "./api.js";
import { currentProfile } from "./data.js";
import { button, h, primary } from "./dom.js";
import { TASKS } from "./extra.js";
import { MATCH_NOTE, traitLine, typeLink } from "./types.js";
import {
  announce, confirmDialog, go, link, page, plural, primaryLink, reason, section, sheet, show,
} from "./ui.js";

const TRAITS = [
  { key: "E", name: "Energy", board: "Most outgoing", ends: ["Reserved", "Outgoing"] },
  { key: "O", name: "Curiosity", board: "Most curious", ends: ["Practical", "Curious"] },
  { key: "A", name: "Warmth", board: "Warmest", ends: ["Direct", "Warm"] },
  { key: "C", name: "Order", board: "Most organised", ends: ["Flexible", "Organised"] },
  { key: "N", name: "Stress", board: "Calmest", ends: ["Steady", "Sensitive"], low: true },
];
export const MODES = [["love", "Love"], ["friends", "Friendship"], ["work", "Work"]];
const rateWord = (n) => (n >= 80 ? "Strong fit" : n >= 60 ? "Good fit" : n >= 40 ? "Average fit" : n >= 20 ? "Takes effort" : "A stretch");
const person = (p) => `people/person/${encodeURIComponent(p.id)}`;
const personLink = (p) => h("a", { href: `#/${person(p)}` }, p.name);

/** Rows with places. Equal scores share a place. */
export function ranked(rows, better = "high") {
  const sorted = [...rows].sort((a, b) => (better === "high" ? b.value - a.value : a.value - b.value));
  return sorted.map((row) => ({ ...row, place: 1 + sorted.findIndex((other) => other.value === row.value) }));
}

function board(title, rows, { better, format = String, me }) {
  if (!rows.length) return null;
  return h("section", { class: "board" },
    h("h3", {}, title),
    h("ol", {}, ranked(rows, better).slice(0, 10).map((r) => h("li", { class: r.person.id === me ? "mine" : undefined },
      h("span", { class: "place" }, String(r.place)), personLink(r.person), h("span", { class: "value" }, format(r.value))))));
}

const values = (people, get) => people.map((p) => ({ person: p, value: get(p) })).filter((r) => Number.isFinite(r.value));

function traitBoards(people, me) {
  const box = h("div", { class: "boards" });
  const views = [["traits", "How they see themselves"], ["seen_as", "How others rate them"]];
  const tabs = views.map(([key, label]) => button(label, () => draw(key)));
  function draw(key) {
    tabs.forEach((t, i) => t.setAttribute("aria-pressed", String(views[i][0] === key)));
    const boards = TRAITS.map((t) => board(t.board, values(people, (p) => (t.low && p[key] ? 100 - p[key][t.key] : p[key]?.[t.key])), { me })).filter(Boolean);
    box.replaceChildren(...(boards.length ? boards : [h("p", {}, "Nobody has been rated yet. Open a person and choose Rate them.")]));
  }
  draw("traits");
  return [h("div", { class: "row tabs", role: "group", "aria-label": "Whose view" }, tabs), box,
    h("p", { class: "small muted" }, "Numbers are percentiles, where 50 is the middle of the comparison group. Ranking first on a trait is not better or worse.")];
}

function pairBoards(people, pairs) {
  const byId = Object.fromEntries(people.map((p) => [p.id, p]));
  return h("div", { class: "boards" }, MODES.map(([mode, label]) => h("section", { class: "board" },
    h("h3", {}, label),
    h("ol", {}, ranked(pairs.map((p) => ({ ...p, value: p.rates[mode] }))).slice(0, 10).map((p) => h("li", {},
      h("span", { class: "place" }, String(p.place)),
      h("a", { href: `#/people/compare/${p.ids.map(encodeURIComponent).join("/")}` }, p.ids.map((id) => byId[id].name).join(" and ")),
      h("span", { class: "value" }, `${p.value}%`)))))));
}

/** Runs an action, shows a failure in place, and reloads the page on success. */
function actor(alive, notice) {
  return async (work, path = "people") => {
    notice.textContent = "";
    try {
      await work();
      if (alive()) go(path);
    } catch (err) {
      if (alive()) notice.textContent = reason(err);
    }
  };
}

function joinPanel(me, act) {
  if (!me.has_personality) {
    return h("div", { class: "panel" },
      h("h2", {}, "Join as ", me.name),
      h("p", {}, "The group compares personalities, so finish the questionnaire first. It takes about 15 minutes."),
      h("div", {}, primaryLink("Go to the questionnaire", "personality")));
  }
  const iq = h("input", { type: "checkbox", checked: me.sharing ? me.sharing.iq : true });
  const tests = h("input", { type: "checkbox", checked: me.sharing ? me.sharing.tasks : true });
  const save = () => act(() => post("/people/join", { iq: iq.checked, tasks: tests.checked, profile_id: currentProfile() }));
  return h("div", { class: "panel" },
    h("h2", {}, me.sharing ? `What ${me.name} shows the group` : `Join as ${me.name}`),
    h("p", {}, "Your name, type and five trait scores are always shown. The rest is up to you."),
    h("label", { class: "consent" }, iq, h("span", {}, "Estimated IQ from my first reasoning test")),
    h("label", { class: "consent" }, tests, h("span", {}, "My best cognitive test scores")),
    h("div", { class: "row" },
      primary(me.sharing ? "Save" : "Join the group", save),
      me.sharing && button("Leave the group", () => act(() => call("/people/join", { method: "DELETE" })), { class: "btn btn-quiet" })));
}

function copyBox(label, code) {
  const field = h("textarea", { readonly: true, rows: 3, "aria-label": label, onfocus: (e) => e.target.select() });
  field.value = code;
  const status = h("span", { class: "small muted", role: "status" });
  return h("div", { class: "code-box" }, field, h("div", { class: "row" },
    button("Copy code", async () => {
      try {
        await navigator.clipboard.writeText(code);
        status.textContent = "Copied";
      } catch {
        field.focus();
        status.textContent = "Press Ctrl+C to copy";
      }
    }), status));
}

function exchange(me, alive, notice, act) {
  const mine = h("div", {});
  const input = h("textarea", { rows: 3, id: "code-in", placeholder: "OIQ1-..." });
  return section("People on other computers",
    h("p", {}, "Send somebody your code by any messenger. They paste it on their People page and you appear in their group. Ask for theirs and paste it here."),
    h("h3", {}, "Your code"),
    me.listed
      ? h("div", {}, button("Show my code", async (e) => {
        try {
          const { code } = await call("/people/code");
          if (alive()) mine.replaceChildren(copyBox("Your code", code));
          e.target?.remove();
        } catch (err) { notice.textContent = reason(err); }
      }), mine)
      : h("p", { class: "muted" }, "Join the group to get a code."),
    me.listed && h("p", { class: "small muted" }, "The code holds what you chose to show, and anyone who has it can read it. It is a snapshot, so send a new one after new results."),
    h("h3", {}, "Add a code"),
    h("label", { for: "code-in" }, "A person's code, or a rating somebody sent you"),
    input,
    h("div", {}, button("Add", () => act(async () => {
      const added = await post("/people/import", { code: input.value });
      announce(added.kind === "card" ? `${added.name} added` : `Rating from ${added.rater_name} added`);
    }))));
}

export async function people(alive) {
  const { me, people: group, pairs } = await call("/people");
  if (!alive()) return;
  const notice = h("p", { class: "notice", role: "alert" });
  const act = actor(alive, notice);
  const shared = TASKS.map((t) => board(t.title, values(group, (p) => p.tasks[t.id]), { better: t.better, format: t.score, me: me.id })).filter(Boolean);
  const iq = board("Estimated IQ", values(group, (p) => p.iq?.[0]), { me: me.id });

  show(sheet(
    h("div", { class: "hero" },
      h("h1", {}, "People"),
      h("p", { class: "lead" }, group.length > 1
        ? `${plural(group.length, "person", "people")} in the group. Compare, rank and rate each other.`
        : "Compare personalities, see how well you fit, rate each other and climb the leaderboards."),
      group.length < 2 && h("p", {}, "You need at least two people. Add a ", h("a", { href: "#/profiles" }, "profile"), " for somebody on this computer, or swap codes with a friend."),
      notice),
    !me.listed && joinPanel(me, act),
    group.length > 0 && section("Group", h("ul", { class: "people" }, group.map((p) => h("li", {},
      h("div", {}, h("h3", {}, personLink(p), p.id === me.id && " (you)"),
        h("p", { class: "small muted" }, typeLink(p.type), `, ${traitLine(p.type)}`)),
      h("div", { class: "row" },
        p.id !== me.id && link(p.rated_by_me ? "Rate again" : "Rate", `people/rate/${encodeURIComponent(p.id)}`, { "aria-label": `Rate ${p.name}` }),
        p.id !== me.id && me.listed && link("Compare", `people/compare/${encodeURIComponent(me.id)}/${encodeURIComponent(p.id)}`, { "aria-label": `Compare yourself with ${p.name}` })))))),
    pairs.length > 0 && section("Best matches", pairBoards(group, pairs), h("p", { class: "small muted" }, MATCH_NOTE)),
    group.length > 1 && section("Personality leaderboards", traitBoards(group, me.id)),
    (iq || shared.length > 0) && section("Test leaderboards", h("div", { class: "boards" }, iq, shared),
      h("p", { class: "small muted" }, "IQ is from each person's first test, because later ones can be higher. Its range is wide, so a few points between two people mean nothing. Other tests show each person's best.")),
    exchange(me, alive, notice, act),
    me.listed && joinPanel(me, act),
  ), { title: "People" });
}

// ---------- one person

/** One trait as a line from 0 to 100 with one mark for each score. */
function traitTrack(trait, marks) {
  return h("div", { class: "trait" },
    h("div", { class: "trait-head" }, h("strong", {}, trait.name),
      h("span", { class: "small" }, marks.map((m) => `${m.label} ${m.value}`).join(", "))),
    h("div", { class: "trait-line", "aria-hidden": "true" },
      marks.map((m, i) => h("span", { class: `mark mark-${i + 1}`, style: `left:${m.value}%` }))),
    h("div", { class: "trait-ends small muted", "aria-hidden": "true" }, h("span", {}, trait.ends[0]), h("span", {}, trait.ends[1])));
}

export async function personPage(alive, id) {
  const { me, people: group } = await call("/people");
  if (!alive()) return;
  const p = group.find((one) => one.id === id);
  if (!p) return go("people", { replace: true });
  const own = p.id === me.id;
  const scores = TASKS.filter((t) => Number.isFinite(p.tasks[t.id]));
  const notice = h("p", { class: "notice", role: "alert" });
  const act = actor(alive, notice);
  async function remove() {
    if (!await confirmDialog(`Remove ${p.name}?`, "Their card and the ratings that involve them are deleted from this computer. You can add their code again.", "Remove", "Keep")) return;
    await act(() => call(`/people/friends/${encodeURIComponent(p.id)}`, { method: "DELETE" }));
  }
  const gaps = p.seen_as && [...TRAITS].map((t) => ({ t, gap: p.seen_as[t.key] - p.traits[t.key] })).sort((a, b) => Math.abs(b.gap) - Math.abs(a.gap))[0];
  show(sheet(
    h("div", { class: "hero" },
      h("h1", {}, p.name),
      h("p", { class: "lead" }, typeLink(p.type), `. ${p.type.tagline}`),
      h("div", { class: "row" },
        !own && primaryLink(p.rated_by_me ? "Rate again" : "Rate them", `people/rate/${encodeURIComponent(p.id)}`),
        !own && me.listed && link("Compare with me", `people/compare/${encodeURIComponent(me.id)}/${encodeURIComponent(p.id)}`),
        p.source === "friend" && button("Remove", remove, { class: "btn btn-quiet" })),
      notice),
    section(p.seen_as ? "Self and others" : "Traits",
      p.seen_as && h("p", { class: "legend small" },
        h("span", { class: "key mark-1", "aria-hidden": "true" }), "Own view ",
        h("span", { class: "key mark-2", "aria-hidden": "true" }), `Rated by ${p.raters.join(", ")}`),
      gaps && Math.abs(gaps.gap) >= 20 && h("p", {}, `The biggest difference is ${gaps.t.name.toLowerCase()}: others see ${p.name} as more ${gaps.t.ends[gaps.gap > 0 ? 1 : 0].toLowerCase()} than ${p.name} does.`),
      TRAITS.map((t) => traitTrack(t, [{ label: p.seen_as ? "own view" : "percentile", value: p.traits[t.key] },
        ...(p.seen_as ? [{ label: "others", value: p.seen_as[t.key] }] : [])])),
      h("p", { class: "small muted" }, p.seen_as
        ? "Ratings by others use 20 statements and the same comparison group, which rated itself. That makes the two views roughly comparable, not exactly."
        : `Nobody has rated ${p.name} yet.`)),
    (p.iq || scores.length > 0) && section("Tests", h("dl", { class: "facts" },
      p.iq && [h("dt", {}, "Estimated IQ"), h("dd", {}, `${p.iq[0]}, range ${p.iq[1]} to ${p.iq[2]}`)],
      scores.map((t) => [h("dt", {}, t.title), h("dd", {}, t.score(p.tasks[t.id]))]))),
    section("Next", h("div", { class: "row" }, link("Back to the group", "people"))),
  ), { title: p.name });
}

// ---------- two people

export async function compare(alive, first, second) {
  const { people: [a, b], rates, notes } = await call(`/people/compare/${encodeURIComponent(first)}/${encodeURIComponent(second)}`);
  if (!alive()) return;
  const byKey = Object.fromEntries(TRAITS.map((t) => [t.key, t]));
  show(sheet(
    h("div", { class: "hero" },
      h("h1", {}, `${a.name} and ${b.name}`),
      h("p", { class: "lead" }, typeLink(a.type), " and ", typeLink(b.type)),
      h("div", { class: "rates" }, MODES.map(([mode, label]) => h("div", {},
        h("span", {}, label), h("strong", {}, `${rates[mode]}%`), h("span", { class: "small muted" }, rateWord(rates[mode]))))),
      h("p", { class: "small muted" }, MATCH_NOTE)),
    section("Trait by trait",
      h("p", { class: "legend small" },
        h("span", { class: "key mark-1", "aria-hidden": "true" }), `${a.name} `,
        h("span", { class: "key mark-2", "aria-hidden": "true" }), b.name),
      notes.map((n) => h("div", { class: "pair-note" },
        traitTrack(byKey[n.key], [{ label: a.name, value: n.percentiles[0] }, { label: b.name, value: n.percentiles[1] }]),
        h("p", {}, n.text)))),
    section("How this is worked out",
      h("ul", {},
        h("li", {}, "Love: mostly how calm, warm and organised both people are, weighted by a review of 19 studies (Malouff et al., 2010). Being alike adds very little."),
        h("li", {}, "Friendship: mostly how alike you are in curiosity, energy and warmth, which is how people tend to pick friends (Selfhout et al., 2010)."),
        h("li", {}, "Work: the less agreeable person, and how organised and curious you both are (Bell, 2007). The exact weights for friendship and work are our own choice.")),
      h("p", {}, "It knows nothing about values, humour, attraction, history or effort, which often matter more.")),
    section("Next", h("div", { class: "row" }, link("Back to the group", "people"))),
  ), { title: `${a.name} and ${b.name}` });
}

// ---------- rating somebody

export async function rate(alive, id) {
  const [{ me, people: group }, { items, scale }] = await Promise.all([call("/people"), call("/people/statements")]);
  if (!alive()) return;
  const p = group.find((one) => one.id === id);
  if (!p || p.id === me.id) return go("people", { replace: true });
  const owner = currentProfile();
  const answers = Array(items.length).fill(null);
  const notice = h("p", { class: "notice", role: "alert" });
  const count = h("span", { class: "muted" }, `0 of ${items.length}`);
  const send = primary("Save rating", async () => {
    const missing = answers.findIndex((a) => a === null);
    if (missing !== -1) {
      notice.textContent = `Answer statement ${missing + 1} too.`;
      return document.getElementById(`rate-${missing}-1`).focus();
    }
    send.disabled = true;
    notice.textContent = "";
    try {
      const { code } = await post(`/people/${encodeURIComponent(p.id)}/rating`, { answers, profile_id: owner });
      if (!alive()) return;
      if (code) showRatingCode(p, code);
      else go(person(p));
    } catch (err) {
      if (!alive()) return;
      send.disabled = false;
      notice.textContent = `${reason(err)} Your answers are still here.`;
    }
  });
  show(page(
    h("h1", {}, `Rate ${p.name}`),
    h("p", { class: "lead" }, `How well does each statement describe ${p.name}, as you know them?`),
    h("p", {}, `This is saved as ${me.name}'s view. Everyone who uses this computer can see your name on it and the average, and ${p.name} can too.`),
    h("p", { class: "small muted" }, `1 means "${scale[0].label.toLowerCase()}" and 5 means "${scale.at(-1).label.toLowerCase()}".`),
    h("ol", { class: "rate-list" }, items.map((text, i) => h("li", {}, h("fieldset", {},
      h("legend", {}, text),
      h("div", { class: "rate-row" }, scale.map(({ value, label }) => h("label", {},
        h("input", {
          type: "radio", name: `rate-${i}`, id: `rate-${i}-${value}`, value: String(value), "aria-label": `${value}, ${label}`,
          onchange: () => { answers[i] = value; notice.textContent = ""; count.textContent = `${answers.filter(Boolean).length} of ${items.length}`; },
        }), h("span", { "aria-hidden": "true" }, String(value))))))))),
    notice,
    h("div", { class: "row" }, send, link("Cancel", "people"), count),
  ), { title: `Rate ${p.name}` });
}

function showRatingCode(p, code) {
  show(page(
    h("h1", {}, "Rating saved"),
    h("p", { class: "lead" }, `${p.name} uses another computer. Send them this code and your rating shows up there too.`),
    copyBox(`Rating for ${p.name}`, code),
    h("div", { class: "row" }, link(`Open ${p.name}`, person(p)), link("Back to the group", "people")),
  ), { title: "Rating saved" });
}
