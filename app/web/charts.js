import { h } from "./dom.js";

export const fmt = (x) => (Object.is(Number(x.toFixed(2)), -0) ? 0 : x).toFixed(2).replace("-", "\u2212");
const tick = (x) => String(x).replace("-", "\u2212");

const W = 640;
const PAD = 36;

function thetaScale(lo, hi) {
  const x = (t) => PAD + ((t - lo) / (hi - lo)) * (W - 2 * PAD);
  const ticks = Array.from({ length: hi - lo + 1 }, (_, i) => lo + i);
  return { x, ticks };
}

function thetaAxis({ x, ticks }, y) {
  return h("g", { class: "axis" },
    h("line", { x1: x(ticks[0]), x2: x(ticks.at(-1)), y1: y, y2: y }),
    ticks.map((t) => h("line", { x1: x(t), x2: x(t), y1: y, y2: y + 6 })),
    ticks.map((t) => h("text", { x: x(t), y: y + 24, "text-anchor": "middle" }, tick(t))),
    h("text", { x: W / 2, y: y + 48, "text-anchor": "middle", class: "axis-title" },
      "theta (published OMIB scale)"));
}

export function intervalChart({ theta_eap: theta, ci95: [lo, hi] }) {
  const scale = thetaScale(Math.min(-4, Math.floor(lo)), Math.max(4, Math.ceil(hi)));
  const { x } = scale;
  const y = 52;
  return h("svg", {
    viewBox: `0 0 ${W} 144`, class: "chart", role: "img",
    "aria-label": `Theta ${fmt(theta)}, 95% interval from ${fmt(lo)} to ${fmt(hi)}.`,
  },
    h("line", { class: "zero", x1: x(0), x2: x(0), y1: 14, y2: 90 }),
    h("line", { class: "ci", x1: x(lo), x2: x(hi), y1: y, y2: y }),
    [lo, hi].map((v) => h("line", { class: "ci", x1: x(v), x2: x(v), y1: y - 9, y2: y + 9 })),
    h("circle", { class: "point", cx: x(theta), cy: y, r: 7 }),
    h("text", { class: "value", x: x(theta), y: y - 20, "text-anchor": "middle" }, fmt(theta)),
    h("text", { x: x(lo), y: y + 28, "text-anchor": "middle" }, fmt(lo)),
    h("text", { x: x(hi), y: y + 28, "text-anchor": "middle" }, fmt(hi)),
    thetaAxis(scale, 90));
}

export function informationChart(rows) {
  const thetas = rows.map((r) => r.theta);
  const scale = thetaScale(Math.floor(Math.min(...thetas)), Math.ceil(Math.max(...thetas)));
  const peak = Math.max(...rows.map((r) => r.info));
  const top = Math.max(1, Math.ceil(peak));
  const base = 150;
  const y = (v) => base - (v / top) * 124;
  const best = rows.find((r) => r.info === peak);
  const d = rows.map((r, i) => `${i ? "L" : "M"}${scale.x(r.theta).toFixed(1)} ${y(r.info).toFixed(1)}`).join("");
  return h("svg", {
    viewBox: `0 0 ${W} 204`, class: "chart", role: "img",
    "aria-label": `Test information by theta. It peaks at ${fmt(peak)} near theta ${fmt(best.theta)}.`,
  },
    h("g", { class: "axis" },
      h("line", { x1: PAD, x2: W - PAD, y1: y(top), y2: y(top), class: "grid" }),
      h("text", { x: PAD - 8, y: y(top) + 5, "text-anchor": "end" }, String(top)),
      h("text", { x: PAD - 8, y: base + 5, "text-anchor": "end" }, "0"),
      h("text", { x: PAD, y: 14 }, "information")),
    h("path", { class: "curve", d }),
    thetaAxis(scale, base));
}

// ---------- IQ

const IQ_LO = 55;
const IQ_HI = 145;
const clampIq = (v) => Math.min(IQ_HI, Math.max(IQ_LO, v));

/** The estimate and its 95% range on a ruler from 55 to 145. An arrow means the test cannot see further that way. */
export function iqRuler({ estimate, range95: [lo, hi], at_ceiling, at_floor }) {
  const x = (v) => 20 + ((clampIq(v) - IQ_LO) / (IQ_HI - IQ_LO)) * (W - 40);
  const y = 46;
  const ticks = Array.from({ length: (IQ_HI - IQ_LO) / 5 + 1 }, (_, i) => IQ_LO + i * 5);
  const end = (v, dir, open) => (open
    ? h("path", { class: "ci open", d: `M${x(v) - dir * 9} ${y - 8}L${x(v)} ${y}L${x(v) - dir * 9} ${y + 8}` })
    : h("line", { class: "ci", x1: x(v), x2: x(v), y1: y - 9, y2: y + 9 }));
  return h("svg", {
    viewBox: `0 0 ${W} 118`, class: "chart ruler", role: "img",
    "aria-label": `IQ scale from ${IQ_LO} to ${IQ_HI}. Estimate ${estimate}, 95% range ${lo} to ${hi}.`,
  },
    h("line", { class: "band", x1: x(lo), x2: x(hi), y1: y, y2: y }),
    end(lo, -1, at_floor || lo < IQ_LO),
    end(hi, 1, at_ceiling || hi > IQ_HI),
    h("circle", { class: "point", cx: x(estimate), cy: y, r: 9 }),
    h("text", { class: "value", x: x(lo), y: 20, "text-anchor": "middle" }, String(lo)),
    h("text", { class: "value", x: x(hi), y: 20, "text-anchor": "middle" }, String(hi)),
    h("g", { class: "axis" },
      h("line", { x1: x(IQ_LO), x2: x(IQ_HI), y1: 74, y2: 74 }),
      ticks.map((t) => h("line", { x1: x(t), x2: x(t), y1: 74, y2: (t - IQ_LO) % 15 ? 80 : 87 })),
      ticks.filter((t) => (t - IQ_LO) % 15 === 0).map((t) =>
        h("text", { x: x(t), y: 108, "text-anchor": "middle" }, String(t)))));
}

/** The estimate after each answer. rows: [{n, iq, lo, hi, right}]; lo and hi may be missing. */
export function settlingChart(rows) {
  const left = 52;
  const right = W - 14;
  const top = 14;
  const base = 232;
  const values = rows.flatMap((r) => [r.iq, r.lo ?? r.iq, r.hi ?? r.iq]);
  const min = Math.floor((Math.min(...values) - 2) / 10) * 10;
  const max = Math.ceil((Math.max(...values) + 2) / 10) * 10;
  const step = max - min > 60 ? 20 : 10;
  const x = (i) => (rows.length === 1 ? (left + right) / 2 : left + 14 + (i / (rows.length - 1)) * (right - left - 28));
  const y = (v) => base - ((v - min) / (max - min)) * (base - top);
  const path = (pts) => pts.map(([a, b], i) => `${i ? "L" : "M"}${a.toFixed(1)} ${b.toFixed(1)}`).join("");
  const marks = Array.from({ length: Math.floor((max - min) / step) + 1 }, (_, i) => min + i * step);
  const every = rows.length > 12 ? 4 : 1;
  const banded = rows.every((r) => r.lo !== undefined);
  const last = rows.at(-1);
  return h("svg", {
    viewBox: `0 0 ${W} 286`, class: "chart", role: "img",
    "aria-label": `Estimated IQ after each answer. It starts at ${rows[0].iq} after item ${rows[0].n} and ends at ${last.iq} after item ${last.n}. Every value is in the item table.`,
  },
    h("g", { class: "axis" },
      marks.map((v) => h("line", { class: "grid", x1: left, x2: right, y1: y(v), y2: y(v) })),
      marks.map((v) => h("text", { x: left - 10, y: y(v) + 5, "text-anchor": "end" }, String(v))),
      rows.map((r, i) => (i === 0 || r.n % every === 0) && h("text", { x: x(i), y: base + 24, "text-anchor": "middle" }, String(r.n))),
      h("text", { x: (left + right) / 2, y: base + 48, "text-anchor": "middle" }, "item")),
    banded && h("path", {
      class: "area",
      d: `${path(rows.map((r, i) => [x(i), y(r.hi)]))}${path(rows.map((r, i) => [x(i), y(r.lo)]).reverse()).replace("M", "L")}Z`,
    }),
    h("path", { class: "curve", d: path(rows.map((r, i) => [x(i), y(r.iq)])) }),
    rows.map((r, i) => h("circle", { class: r.right ? "dot" : "dot hollow", cx: x(i), cy: y(r.iq), r: 5 })));
}

/** Correct answers as a bar on a track of n, with a tick where the model expected them. */
export function countBar({ n, correct, expected }) {
  return h("span", { class: "count-bar", "aria-hidden": "true" },
    h("span", { class: "fill", style: `width:${(correct / n) * 100}%` }),
    h("span", { class: "tick", style: `left:${(expected / n) * 100}%` }));
}

/** A percentile on a 0 to 100 track with a mark at 50. The number is always printed beside it. */
export const percentileBar = (value) => h("span", { class: "pct-bar", "aria-hidden": "true" },
  h("span", { class: "fill", style: `width:${value}%` }));
