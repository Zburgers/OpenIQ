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
