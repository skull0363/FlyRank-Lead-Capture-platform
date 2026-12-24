import { api } from "../api.js";
import { el } from "../dom.js";

function authForm(root, { title, fields, submitText, path, switchText, switchHref }) {
  const error = el("p", { class: "error", role: "alert" });
  const inputs = Object.fromEntries(fields.map((f) => [f.name, el("input", {
    name: f.name, type: f.type, required: true, autocomplete: f.autocomplete })]));
  const button = el("button", { type: "submit", class: "primary", text: submitText });

  const form = el("form", { class: "stack", on: { submit: async (event) => {
    event.preventDefault();
    error.textContent = "";
    button.disabled = true;
    try {
      const body = Object.fromEntries(Object.entries(inputs).map(([k, input]) => [k, input.value]));
      // A wrong password is a 401 too, so don't treat it as "session expired".
      await api(path, { method: "POST", body, redirectOn401: false });
      location.hash = "#/";
    } catch (err) {
      const fieldErrors = err.details?.fields ? Object.values(err.details.fields).join(" ") : "";
      error.textContent = fieldErrors || err.message;
    } finally {
      button.disabled = false;
    }
  } } }, [
    ...fields.map((f) => el("label", {}, [f.label, inputs[f.name]])),
    error,
    button,
    el("p", { class: "muted" }, [el("a", { href: switchHref, text: switchText })]),
  ]);

  root.replaceChildren(el("h1", { text: title }), form);
}

export async function loginView(root) {
  authForm(root, {
    title: "Log in", submitText: "Log in", path: "/auth/login",
    switchText: "No account yet? Register", switchHref: "#/register",
    fields: [
      { name: "email", label: "Email", type: "email", autocomplete: "email" },
      { name: "password", label: "Password", type: "password", autocomplete: "current-password" },
    ],
  });
}

export async function registerView(root) {
  authForm(root, {
    title: "Create an account", submitText: "Register", path: "/auth/register",
    switchText: "Already registered? Log in", switchHref: "#/login",
    fields: [
      { name: "name", label: "Name", type: "text", autocomplete: "organization" },
      { name: "email", label: "Email", type: "email", autocomplete: "email" },
      { name: "password", label: "Password (8+ characters)", type: "password", autocomplete: "new-password" },
    ],
  });
}
