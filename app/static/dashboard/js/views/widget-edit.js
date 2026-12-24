import { api } from "../api.js";
import { el } from "../dom.js";
import { copyButton, statusBadge } from "./widgets.js";

const NAME_PATTERN = /^[a-z][a-z0-9_]{0,39}$/;
const EMPTY = {
  type: "signup", title: "", description: "", button_text: "Submit", allowed_origins: [],
  display_options: { theme: "light", success_message: "Thanks! We'll be in touch." },
  fields: [{ name: "email", label: "Email", type: "email", required: true }],
};

function select(value, options) {
  return el("select", {}, options.map((o) => el("option", { value: o, text: o, selected: o === value })));
}

// Mirrors the server's rules for quick feedback. The server is still the authority.
function clientErrors(state) {
  const errors = {};
  if (!state.title.trim()) errors.title = "A title is required.";
  if (state.fields.length < 1 || state.fields.length > 20) errors.fields = "Use between 1 and 20 fields.";
  const seen = new Set();
  state.fields.forEach((f, i) => {
    if (!NAME_PATTERN.test(f.name)) errors[`fields.${i}.name`] = "Lowercase letters, digits and _, starting with a letter.";
    else if (seen.has(f.name)) errors[`fields.${i}.name`] = "Names must be unique.";
    seen.add(f.name);
    if (!f.label.trim()) errors[`fields.${i}.label`] = "A label is required.";
  });
  return errors;
}

export async function widgetEditView(root, id) {
  const existing = id ? await api(`/widgets/${id}`) : null;
  // One source of truth: the form re-renders from this object after every change.
  const state = structuredClone(existing ?? EMPTY);
  state.description ??= "";
  let errors = {};

  const preview = existing &&
    el("iframe", { class: "preview", title: "Live preview", src: `preview.html?key=${existing.public_key}` });

  function errorFor(key) {
    return errors[key] ? el("span", { class: "error", text: errors[key] }) : null;
  }

  function input(key, attrs = {}) {
    return el("input", { value: state[key] ?? "", ...attrs,
                         on: { input: (e) => { state[key] = e.target.value; } } });
  }

  function fieldRow(field, i) {
    const name = el("input", { value: field.name, "aria-label": "Field name",
                               on: { input: (e) => { field.name = e.target.value; } } });
    const label = el("input", { value: field.label, "aria-label": "Field label",
                                on: { input: (e) => { field.label = e.target.value; } } });
    const type = select(field.type, ["text", "email", "textarea"]);
    type.addEventListener("change", (e) => { field.type = e.target.value; });
    const required = el("input", { type: "checkbox", checked: field.required,
                                   on: { change: (e) => { field.required = e.target.checked; } } });
    const move = (delta) => {
      const j = i + delta;
      if (j < 0 || j >= state.fields.length) return;
      [state.fields[i], state.fields[j]] = [state.fields[j], state.fields[i]];
      draw();
    };
    return el("div", { class: "field-row" }, [
      el("label", {}, ["Name", name, errorFor(`fields.${i}.name`)]),
      el("label", {}, ["Label", label, errorFor(`fields.${i}.label`)]),
      el("label", {}, ["Type", type]),
      el("label", { class: "check" }, [required, "Required"]),
      el("div", { class: "actions" }, [
        el("button", { type: "button", text: "↑", "aria-label": "Move up", on: { click: () => move(-1) } }),
        el("button", { type: "button", text: "↓", "aria-label": "Move down", on: { click: () => move(1) } }),
        el("button", { type: "button", class: "danger", text: "Remove",
                       on: { click: () => { state.fields.splice(i, 1); draw(); } } }),
      ]),
    ]);
  }

  function domainRow(origin, i) {
    return el("div", { class: "actions" }, [
      el("input", { value: origin, "aria-label": "Allowed domain", placeholder: "https://example.com",
                    on: { input: (e) => { state.allowed_origins[i] = e.target.value; } } }),
      el("button", { type: "button", class: "danger", text: "Remove",
                     on: { click: () => { state.allowed_origins.splice(i, 1); draw(); } } }),
      errorFor(`allowed_origins.${i}`),
    ]);
  }

  async function save(event) {
    event.preventDefault();
    errors = clientErrors(state);
    if (Object.keys(errors).length) return draw();
    const body = { ...state, description: state.description || null,
                   allowed_origins: state.allowed_origins.filter((o) => o.trim()) };
    for (const key of ["id", "public_key", "version", "snippet", "leads", "created_at", "updated_at"]) delete body[key];
    try {
      const saved = await api(existing ? `/widgets/${existing.id}` : "/widgets",
                              { method: existing ? "PUT" : "POST", body });
      if (!existing) { location.hash = `#/widgets/${saved.id}`; return; }
      Object.assign(state, saved);
      errors = {};
      draw("Saved.");
      preview.contentWindow.location.reload(); // config is fetched with no-cache in preview mode
    } catch (err) {
      errors = { ...(err.details?.fields ?? {}), _form: err.message };
      draw();
    }
  }

  async function rotate() {
    const ok = window.confirm("Rotate the public key?\n\nThe current snippet stops working everywhere " +
                              "immediately. You'll need to paste the new snippet on your sites.");
    if (!ok) return;
    Object.assign(state, await api(`/widgets/${existing.id}/rotate-key`, { method: "POST" }));
    preview.src = `preview.html?key=${state.public_key}`;
    draw("Key rotated. Update the snippet on your sites.");
  }

  function draw(message) {
    const display = state.display_options;
    const theme = select(display.theme, ["light", "dark"]);
    theme.addEventListener("change", (e) => { display.theme = e.target.value; });
    const type = select(state.type, ["signup", "cta", "popover"]);
    type.addEventListener("change", (e) => { state.type = e.target.value; });

    const form = el("form", { class: "stack", novalidate: true, on: { submit: save } }, [
      el("label", {}, ["Title", input("title", { maxlength: 120 }), errorFor("title")]),
      el("label", {}, ["Description", input("description", { maxlength: 500 })]),
      el("label", {}, ["Type", type]),
      el("label", {}, ["Button text", input("button_text", { maxlength: 60 })]),
      el("label", {}, ["Success message", el("input", {
        value: display.success_message, maxlength: 200,
        on: { input: (e) => { display.success_message = e.target.value; } } })]),
      el("label", {}, ["Theme", theme]),
      el("h2", { text: "Fields" }),
      errorFor("fields"),
      ...state.fields.map(fieldRow),
      el("button", { type: "button", text: "Add field", on: { click: () => {
        state.fields.push({ name: "", label: "", type: "text", required: false });
        draw();
      } } }),
      el("h2", { text: "Allowed domains" }),
      el("p", { class: "muted", text: "Where this widget may run, e.g. https://example.com, " +
        "https://*.example.com (any subdomain) or http://localhost:5500 for testing. " +
        "A widget with no domains is live nowhere: that's the safe default." }),
      ...state.allowed_origins.map(domainRow),
      el("button", { type: "button", text: "Add domain",
                     on: { click: () => { state.allowed_origins.push(""); draw(); } } }),
      errors._form && el("p", { class: "error", role: "alert", text: errors._form }),
      message && el("p", { class: "notice", role: "status", text: message }),
      el("div", { class: "actions" }, [
        el("button", { type: "submit", class: "primary", text: existing ? "Save" : "Create widget" }),
        el("a", { class: "button", href: "#/widgets", text: "Back" }),
      ]),
    ]);

    const side = existing && el("div", { class: "stack" }, [
      el("div", { class: "actions" }, [statusBadge(state)]),
      preview,
      el("h2", { text: "Embed snippet" }),
      el("pre", { class: "snippet", text: state.snippet }),
      el("div", { class: "actions" }, [
        copyButton(state.snippet),
        el("button", { type: "button", class: "danger", text: "Rotate key", on: { click: rotate } }),
      ]),
    ]);

    root.replaceChildren(
      el("h1", { text: existing ? `Edit: ${state.title || "widget"}` : "New widget" }),
      el("div", { class: "editor" }, [form, side]),
    );
  }

  draw();
}
