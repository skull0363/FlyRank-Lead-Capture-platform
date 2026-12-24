import { api } from "../api.js";
import { el, emptyState, formatDate } from "../dom.js";

const LABEL_FIELDS = ["email", "name"];

function mainValue(data) {
  const key = LABEL_FIELDS.find((k) => data[k]) ?? Object.keys(data)[0];
  return key ? data[key] : "";
}

export async function submissionsView(root) {
  const widgets = await api("/widgets");
  const filters = { widget_id: "", include_spam: false };
  let cursor = null;

  const tbody = el("tbody");
  const more = el("button", { type: "button", text: "Load more", hidden: true });
  const status = el("div");
  const exportLink = el("a", { class: "button", text: "Export CSV" });

  function query(extra = {}) {
    const params = new URLSearchParams({ include_spam: String(filters.include_spam), ...extra });
    if (filters.widget_id) params.set("widget_id", filters.widget_id);
    return params;
  }

  function row(item) {
    const detail = el("tr", { class: "detail", hidden: true }, [
      el("td", { colspan: 6 }, [el("dl", {}, Object.entries(item.data).flatMap(([k, v]) => [
        el("dt", { text: k }), el("dd", { text: v }),
      ]))]),
    ]);
    const summary = el("tr", { class: "clickable", tabindex: 0, on: {
      click: () => { detail.hidden = !detail.hidden; },
      keydown: (e) => { if (e.key === "Enter") detail.hidden = !detail.hidden; },
    } }, [
      el("td", { text: formatDate(item.created_at) }),
      el("td", { text: item.widget_title + (item.widget_deleted ? " (deleted)" : "") }),
      el("td", { text: mainValue(item.data) }),
      el("td", { text: item.country ?? "Unknown" }),
      el("td", { text: item.origin ?? "" }),
      el("td", {}, [item.is_spam && el("span", { class: "badge spam", text: `spam: ${item.spam_reason}` })]),
    ]);
    return [summary, detail];
  }

  async function load(reset) {
    if (reset) { cursor = null; tbody.replaceChildren(); }
    const params = query({ limit: "50", ...(cursor && { cursor }) });
    const page = await api(`/dashboard/submissions?${params}`);
    page.items.forEach((item) => tbody.append(...row(item)));
    cursor = page.next_cursor;
    more.hidden = !cursor;
    exportLink.href = `/dashboard/submissions.csv?${query()}`;
    status.replaceChildren(tbody.children.length ? "" :
      emptyState("No leads yet. Paste your snippet on a site to start collecting."));
  }

  const widgetSelect = el("select", { on: { change: (e) => { filters.widget_id = e.target.value; load(true); } } }, [
    el("option", { value: "", text: "All widgets" }),
    ...widgets.map((w) => el("option", { value: w.id, text: w.title })),
  ]);
  const spamToggle = el("input", { type: "checkbox", on: { change: (e) => {
    filters.include_spam = e.target.checked;
    load(true);
  } } });
  more.addEventListener("click", () => load(false));

  root.replaceChildren(
    el("h1", { text: "Submissions" }),
    el("div", { class: "actions" }, [
      widgetSelect,
      el("label", { class: "check" }, [spamToggle, "Include spam"]),
      exportLink,
    ]),
    el("div", { class: "table-wrap" }, [el("table", {}, [
      el("thead", {}, [el("tr", {}, ["Date", "Widget", "Lead", "Country", "Origin", ""]
        .map((h) => el("th", { text: h })))]),
      tbody,
    ])]),
    status,
    more,
  );
  await load(true);
}
