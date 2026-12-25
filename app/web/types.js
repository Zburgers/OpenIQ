// The sixteen types: a list, a page for each, and the parts the personality result shares.
import { call } from "./api.js";
import { h } from "./dom.js";
import { link, page, section, sheet, show } from "./ui.js";

const list = (items) => h("ul", {}, items.map((t) => h("li", {}, t)));
export const typeLink = (t) => h("a", { href: `#/types/${t.key}` }, t.name);
export const traitLine = (t) => t.traits.join(", ").toLowerCase();

export const TYPE_NOTE = "A type is a nickname for which side of the middle you fall on for four traits. The traits are what was measured. If you are near the middle, a neighbouring type may fit just as well.";
export const MATCH_NOTE = "Match rates compare a pair with random pairs from the 339,977 people behind the percentiles. 70 means a closer fit than 70 of 100 random pairs. Personality explains only a small part of how relationships go, so treat this as a conversation starter.";

export const typeHero = (t) => [
  h("h1", { class: "type-name" }, t.name),
  h("p", { class: "type-tag" }, t.tagline),
  h("p", { class: "muted" }, `${t.traits.join(" · ")}. About ${Math.round(t.share)} in 100 people in the comparison group.`),
  h("p", {}, t.overview),
];

const typeCards = (types) => h("ul", { class: "type-cards" }, types.map((t) => h("li", {},
  h("a", { href: `#/types/${t.key}` }, t.name), h("span", { class: "small muted" }, traitLine(t)))));

/** Everything written about a type. stress is only known for a person. */
export function typeSections(t, { stress, mine } = {}) {
  return [
    section("Good at", list(t.strengths)),
    section("Watch out for", list(t.watch)),
    section("With other people",
      h("h3", {}, "Friends"), h("p", {}, t.friends),
      h("h3", {}, "Love"), h("p", {}, t.love),
      h("h3", {}, "Work"), h("p", {}, t.work)),
    stress && section("Under stress", h("p", {}, stress.text)),
    section("One thing to try", h("p", {}, t.grow)),
    section("Who fits",
      h("h3", {}, "Easy to click with as friends"),
      h("p", { class: "small muted" }, "People tend to choose friends with similar curiosity, energy and warmth."),
      typeCards(t.matches.friends),
      h("h3", {}, "Steady in love"),
      h("p", { class: "small muted" }, "Couples report being happier when a partner is calm, warm and organised. That holds for nearly everyone, so these three look alike for most types."),
      typeCards(t.matches.love),
      h("h3", {}, "Least alike"),
      h("p", { class: "small muted" }, "You may have to explain yourselves more. A type can be on this list and still be steady in love, because likeness matters little there."),
      typeCards(t.matches.effort),
      h("p", { class: "small muted" }, mine ? "Worked out from your own scores against the average member of each type. " : "Worked out for the average member of this type. ",
        h("a", { href: "#/people" }, "Compare real people"), " for something more personal.")),
  ];
}

export async function types(alive) {
  const all = await call("/types");
  if (!alive()) return;
  show(sheet(
    h("div", { class: "hero" },
      h("h1", {}, "Sixteen types"),
      h("p", { class: "lead" }, TYPE_NOTE),
      h("p", { class: "small muted" }, "These types are OpenIQ's own. They are not the MBTI or 16Personalities types.")),
    h("ul", { class: "type-grid" }, all.map((t) => h("li", {},
      h("a", { href: `#/types/${t.key}` }, t.name),
      h("p", {}, t.tagline),
      h("p", { class: "small muted" }, `${t.traits.join(" · ")}. ${Math.round(t.share)} in 100`)))),
  ), { title: "Sixteen types" });
}

export async function typePage(alive, key) {
  const t = await call(`/types/${encodeURIComponent(key)}`);
  if (!alive()) return;
  show(sheet(h("div", { class: "hero" }, typeHero(t)), typeSections(t),
    section("Next", h("div", { class: "row" }, link("All sixteen types", "types"), link("Your personality", "personality")))),
  { title: t.name });
}
