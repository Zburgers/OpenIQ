const SVG_NS = "http://www.w3.org/2000/svg";
const SVG_TAGS = new Set(["svg", "g", "line", "path", "circle", "rect", "text", "title"]);

/** Build an element. Strings become text nodes, so server text is never parsed as HTML. */
export function h(tag, props = {}, ...children) {
  const svg = SVG_TAGS.has(tag);
  const el = svg ? document.createElementNS(SVG_NS, tag) : document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (!svg && ["disabled", "checked", "hidden"].includes(key)) el[key] = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  el.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

export const button = (label, onclick, props = {}) =>
  h("button", { type: "button", class: "btn", onclick, ...props }, label);

export const primary = (label, onclick, props = {}) =>
  button(label, onclick, { class: "btn btn-primary", ...props });
