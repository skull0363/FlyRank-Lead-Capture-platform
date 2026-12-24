import { api } from "./api.js";
import { el, errorState } from "./dom.js";
import { loginView, registerView } from "./views/login.js";
import { overviewView } from "./views/overview.js";
import { submissionsView } from "./views/submissions.js";
import { widgetEditView } from "./views/widget-edit.js";
import { widgetsView } from "./views/widgets.js";

// Order matters: "#/widgets/new" must come before "#/widgets/:id".
const routes = [
  [/^#\/login$/, loginView, { public: true }],
  [/^#\/register$/, registerView, { public: true }],
  [/^#\/?$/, overviewView],
  [/^#\/widgets$/, widgetsView],
  [/^#\/widgets\/new$/, (root) => widgetEditView(root, null)],
  [/^#\/widgets\/([A-Za-z0-9-]+)$/, (root, id) => widgetEditView(root, id)],
  [/^#\/submissions$/, submissionsView],
];

const root = document.getElementById("app");
const nav = document.getElementById("nav");

async function render() {
  const hash = location.hash || "#/";
  const route = routes.find(([pattern]) => pattern.test(hash));
  if (!route) {
    location.hash = "#/";
    return;
  }
  const [pattern, view, options = {}] = route;
  nav.hidden = !!options.public;
  root.replaceChildren(el("p", { class: "muted", text: "Loading…" }));
  try {
    await view(root, ...hash.match(pattern).slice(1));
  } catch (err) {
    if (err.status === 401) return; // api() already sent us to the login page
    root.replaceChildren(errorState(err.message || "Something went wrong.", render));
  }
}

document.getElementById("logout").addEventListener("click", async () => {
  await api("/auth/logout", { method: "POST" }).catch(() => {});
  location.hash = "#/login";
});

window.addEventListener("hashchange", render);
render();
