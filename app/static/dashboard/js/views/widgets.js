import { api } from "../api.js";
import { el, emptyState, formatDate } from "../dom.js";

export function statusBadge(widget) {
  const n = widget.allowed_origins.length;
  return n
    ? el("span", { class: "badge ok", text: `Live on ${n} domain${n === 1 ? "" : "s"}` })
    : el("span", { class: "badge warn", text: "Not live: add a domain" });
}

export function copyButton(text) {
  const button = el("button", { type: "button", text: "Copy snippet" });
  button.addEventListener("click", async () => {
    await navigator.clipboard.writeText(text);
    button.textContent = "Copied!";
    setTimeout(() => { button.textContent = "Copy snippet"; }, 1500);
  });
  return button;
}

export async function widgetsView(root) {
  const widgets = await api("/widgets");

  const rows = widgets.map((w) => el("tr", {}, [
    el("td", {}, [el("a", { href: `#/widgets/${w.id}`, text: w.title })]),
    el("td", { text: w.type }),
    el("td", {}, [statusBadge(w)]),
    el("td", { text: String(w.leads) }),
    el("td", { text: formatDate(w.created_at) }),
    el("td", {}, [el("div", { class: "actions" }, [
      copyButton(w.snippet),
      el("a", { class: "button", href: `#/widgets/${w.id}`, text: "Edit" }),
      el("button", { type: "button", class: "danger", text: "Delete", on: { click: async () => {
        const ok = window.confirm(`Delete "${w.title}"?\n\nIt stops working on every website ` +
                                  "immediately. Its leads are kept and stay in Submissions.");
        if (!ok) return;
        await api(`/widgets/${w.id}`, { method: "DELETE" });
        widgetsView(root);
      } } }),
    ])]),
  ]));

  root.replaceChildren(
    el("div", { class: "actions" }, [
      el("h1", { text: "Widgets" }),
      el("a", { class: "button primary", href: "#/widgets/new", text: "New widget" }),
    ]),
    widgets.length
      ? el("div", { class: "table-wrap" }, [el("table", {}, [
          el("thead", {}, [el("tr", {}, ["Title", "Type", "Status", "Leads", "Created", ""]
            .map((h) => el("th", { text: h })))]),
          el("tbody", {}, rows),
        ])])
      : emptyState("No widgets yet. Create one to get your embed snippet."),
  );
}
