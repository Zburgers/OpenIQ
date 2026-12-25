// Page shell: rendering, navigation hooks, and small shared pieces.
import { ApiError } from "./api.js";
import { button, h, primary } from "./dom.js";

const byId = (id) => document.getElementById(id);
const app = byId("app");
const progress = byId("progress");
const barAction = byId("bar-action");
const brand = byId("brand");
const nav = byId("nav");
const live = byId("live");

// ---------- navigation

/** Whose results are on screen, and a clear mark when this is the copy used for testing the app. */
export function showOwner(name, dev) {
  byId("who").textContent = name;
  byId("who").setAttribute("aria-label", `Profile in use: ${name}. Switch profile`);
  brand.textContent = dev ? "OpenIQ test copy" : "OpenIQ";
}

let epoch = 0;
let leaveHooks = [];
let saveDraft = () => {};
let rerender = () => {};

window.addEventListener("pagehide", () => saveDraft());

/** Returns a check that turns false once the person has moved to another route. */
export function aliveCheck() {
  const mine = epoch;
  return () => mine === epoch;
}
export const onRender = (fn) => { rerender = fn; };
/** Runs once, when the current screen is replaced. Register it after show(). */
export const onLeave = (fn) => { leaveHooks.push(fn); };
/** Keeps unfinished work on refresh, tab close and navigation. Set it after show(). */
export const keepDraft = (fn) => { saveDraft = fn; };

function runLeaveHooks() {
  const hooks = leaveHooks;
  leaveHooks = [];
  hooks.forEach((fn) => fn());
}

export function beginRoute() {
  saveDraft();
  saveDraft = () => {};
  epoch += 1;
  runLeaveHooks();
  document.querySelectorAll("dialog").forEach((d) => d.close("no"));
}

export function go(path, { replace = false } = {}) {
  const hash = `#/${path}`;
  if (location.hash === hash || (!path && !location.hash)) return rerender();
  if (replace) location.replace(hash);
  else location.hash = hash;
}

// ---------- rendering

/** focus: hide the navigation, for screens where someone is answering. */
export function show(node, { title, status = "", action = null, focus = false } = {}) {
  runLeaveHooks();
  saveDraft = () => {};
  app.replaceChildren(node);
  progress.textContent = status;
  barAction.replaceChildren(...(action ? [action] : []));
  nav.hidden = focus;
  byId("foot").hidden = focus;
  if (focus) brand.removeAttribute("href");
  else brand.setAttribute("href", "#/");
  const here = location.hash || "#/";
  for (const link of nav.children) {
    if (link.getAttribute("href") === here) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  document.title = title ? `${title} | OpenIQ` : "OpenIQ";
  live.textContent = "";
  window.scrollTo(0, 0);
  const heading = app.querySelector("h1");
  if (heading) {
    heading.tabIndex = -1;
    heading.focus({ preventScroll: true });
  }
}

export const announce = (text) => { live.textContent = text; };

export function reason(err) {
  if (!(err instanceof ApiError)) return "Could not reach the server.";
  return /[.!?]$/.test(err.message) ? err.message : `${err.message}.`;
}

/** Run a screen loader. A failure becomes an error screen with a retry, unless the person has moved on. */
export async function guarded(fn) {
  const alive = aliveCheck();
  try {
    await fn(alive);
  } catch (err) {
    if (!alive()) return;
    if (!(err instanceof ApiError)) console.error(err);
    show(page(
      h("h1", {}, "Something went wrong"),
      h("p", {}, `${reason(err)} Your recorded answers are safe.`),
      h("div", { class: "row" }, primary("Try again", () => guarded(fn)), link("Home", "")),
    ), { title: "Error" });
  }
}

// ---------- pieces

export const page = (...children) => h("div", { class: "page" }, ...children);
/** Wide page: section headings sit in a left column. */
export const sheet = (...children) => h("div", { class: "page sheet" }, ...children);
export const section = (title, ...children) =>
  h("section", {}, h("h2", {}, title), h("div", { class: "body" }, ...children));

export const link = (label, path, props = {}) => h("a", { class: "btn", href: `#/${path}`, ...props }, label);
export const primaryLink = (label, path) => link(label, path, { class: "btn btn-primary" });
export const doi = (id) => h("a", { href: `https://doi.org/${id}`, rel: "noreferrer", target: "_blank" }, `doi:${id}`);

export const plural = (n, word, many = `${word}s`) => `${n} ${n === 1 ? word : many}`;
export const facts = (rows) => h("dl", { class: "facts" },
  rows.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v instanceof Node ? v : String(v ?? "not recorded"))]));
export const details = (summary, ...children) =>
  h("details", {}, h("summary", {}, summary), h("div", { class: "body" }, ...children));

export function duration(ms) {
  if (ms === null || ms === undefined) return "not recorded";
  const s = Math.round(ms / 1000);
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** The server's times are already in IST, so this only rewrites them: 25 Dec 2026, 12:42 IST. */
export function when(at, { seconds = false } = {}) {
  const m = /^(\d{4})-(\d\d)-(\d\d)T(\d\d:\d\d)(:\d\d)?/.exec(at ?? "");
  return m ? `${Number(m[3])} ${MONTHS[m[2] - 1]} ${m[1]}, ${m[4]}${seconds ? m[5] ?? "" : ""} IST` : at ?? "";
}

export function ordinal(n) {
  const tens = n % 100;
  const end = tens > 10 && tens < 14 ? "th" : ["th", "st", "nd", "rd"][n % 10] ?? "th";
  return `${n}${end}`;
}

export function confirmDialog(title, text, yes, no) {
  return new Promise((resolve) => {
    const dialog = h("dialog", { "aria-label": title });
    dialog.append(h("div", {},
      h("h2", {}, title),
      h("p", {}, text),
      h("div", { class: "row" },
        button(no, () => dialog.close("no"), { autofocus: true }),
        button(yes, () => dialog.close("yes")))));
    dialog.addEventListener("close", () => {
      dialog.remove();
      resolve(dialog.returnValue === "yes");
    });
    document.body.append(dialog);
    dialog.showModal();
  });
}

export function saveFile(name, type, text) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  h("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
