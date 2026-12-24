// Safe element builders. Text always goes through textContent, never innerHTML:
// lead data is typed by anonymous visitors and must never be parsed as HTML.
const SVG_NS = "http://www.w3.org/2000/svg";

function build(node, attrs, children) {
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === false || value == null) continue;
    if (key === "text") node.textContent = value;
    else if (key === "on") for (const [event, fn] of Object.entries(value)) node.addEventListener(event, fn);
    else if (key === "checked" || key === "value") node[key] = value; // live state, not the attribute
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  for (const child of children || []) {
    if (child == null || child === false) continue;
    node.append(child instanceof Node ? child : String(child));
  }
  return node;
}

export function el(tag, attrs, children) {
  return build(document.createElement(tag), attrs, children);
}

export function svg(tag, attrs, children) {
  // SVG elements need the SVG namespace; createElement() makes ones that don't render.
  return build(document.createElementNS(SVG_NS, tag), attrs, children);
}

export function formatDate(iso) {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function errorState(message, retry) {
  return el("div", { class: "notice" }, [
    el("p", { text: message }),
    retry && el("button", { type: "button", text: "Try again", on: { click: retry } }),
  ]);
}

export function emptyState(message) {
  return el("p", { class: "notice muted", text: message });
}
