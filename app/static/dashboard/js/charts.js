import { svg } from "./dom.js";

// A tiny bar chart: one <rect> per day, height proportional to that day's count.
export function barChart(points, { height = 160 } = {}) {
  const width = Math.max(points.length * 12, 120);
  const max = Math.max(1, ...points.map((p) => p.value));
  const barWidth = width / points.length;
  return svg("svg", { class: "chart", viewBox: `0 0 ${width} ${height}`, preserveAspectRatio: "none",
                      role: "img", "aria-label": "Leads per day" },
    points.map((p, i) => {
      const h = (p.value / max) * (height - 4);
      return svg("rect", { x: i * barWidth + 1, y: height - h, width: Math.max(barWidth - 2, 1), height: h },
        [svg("title", { text: `${p.label}: ${p.value}` })]);
    }));
}
