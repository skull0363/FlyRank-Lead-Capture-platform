import { api } from "../api.js";
import { barChart } from "../charts.js";
import { el, emptyState } from "../dom.js";

function card(label, value, note) {
  return el("div", { class: "card" }, [
    el("div", { class: "muted", text: label }),
    el("div", { class: "value", text: String(value) }),
    note && el("div", { class: "muted", text: note }),
  ]);
}

function table(headers, rows) {
  return el("div", { class: "table-wrap" }, [el("table", {}, [
    el("thead", {}, [el("tr", {}, headers.map((h) => el("th", { text: h })))]),
    el("tbody", {}, rows),
  ])]);
}

export async function overviewView(root) {
  const stats = await api("/dashboard/stats?days=30");

  const byWidget = stats.by_widget.map((w) => el("tr", {}, [
    el("td", {}, [el("a", { href: `#/widgets/${w.widget_id}`, text: w.title })]),
    el("td", { text: String(w.leads) }),
  ]));
  const byCountry = stats.by_country.map((c) => el("tr", {}, [
    el("td", { text: c.country }), el("td", { text: String(c.leads) }),
  ]));

  root.replaceChildren(
    el("h1", { text: "Overview" }),
    el("div", { class: "cards" }, [
      card("Leads (30 days)", stats.leads),
      card("Spam blocked", stats.spam_blocked),
      card("Failed notifications", stats.failed_notifications,
           "Emails the worker retried with backoff and then gave up on."),
    ]),
    el("h2", { text: "Leads per day (UTC)" }),
    el("div", { class: "panel" }, [
      barChart(stats.daily.map((d) => ({ label: d.date, value: d.leads }))),
    ]),
    stats.leads === 0
      ? emptyState("No leads yet. Paste your snippet on a site to start collecting.")
      : el("div", { class: "cards" }, [
          el("div", {}, [el("h2", { text: "By widget" }), table(["Widget", "Leads"], byWidget)]),
          el("div", {}, [el("h2", { text: "By country" }), table(["Country", "Leads"], byCountry)]),
        ]),
  );
}
