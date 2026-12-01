// A single-series bar chart with fence-change markers and a tooltip. One hue, thin bars, quiet grid.
import { whenAxis } from "./ui.js";
const NS = "http://www.w3.org/2000/svg";
function s(tag, attrs, text) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (text !== undefined) el.textContent = text;
  return el;
}

function niceMax(v) {
  if (v <= 0) return 1;
  const p = 10 ** Math.floor(Math.log10(v));
  return [1, 2, 4, 5, 10].map((m) => m * p).find((m) => m >= v);
}

// data: [{t, v, tip: [lines], dot?}], marks: [t]. dot: a small red count above the bar (pulses on a warnings chart).
// onpick(i): a tap on bar i (the cow page uses it to show that day's track).
export function bars(data, { marks = [], label, format = whenAxis, onpick = null, picked = -1 } = {}) {
  const W = 360, H = 150, L = 30, B = 18, T = 8;
  const wrap = document.createElement("div");
  wrap.className = "chart";
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": label });
  const max = niceMax(Math.max(0, ...data.map((d) => d.v)));
  const step = (W - L) / Math.max(data.length, 1);
  const y = (v) => T + (H - B - T) * (1 - v / max);
  for (const v of [0, max / 2, max]) {
    svg.append(s("line", { x1: L, x2: W, y1: y(v), y2: y(v), stroke: "var(--grid)", "stroke-width": 1 }),
      s("text", { x: L - 5, y: y(v) + 4, "text-anchor": "end" }, String(+v.toFixed(2))));
  }
  const width = Math.max(step - Math.min(2, step * 0.25), 0.6);
  data.forEach((d, i) => {
    if (d.v <= 0) return;
    const x = L + i * step, top = y(d.v), base = y(0), r = Math.min(3, width / 2, base - top);
    svg.append(s("path", { fill: i === picked ? "var(--ink)" : "var(--series)", d: `M${x},${base}V${top + r}q0,${-r} ${r},${-r}`
      + `h${width - 2 * r}q${r},0 ${r},${r}V${base}z` }));
  });
  data.forEach((d, i) => {
    if (!d.dot) return;
    const cx = L + i * step + width / 2, cy = Math.max(y(d.v) - 7, T + 5);
    svg.append(s("circle", { cx, cy, r: 6, fill: "var(--bad, #c0392b)" }),
      s("text", { x: cx, y: cy + 3, "text-anchor": "middle", style: "fill:#fff;font-size:9px;font-weight:700" },
        String(d.dot)));
  });
  const t0 = data[0]?.t ?? 0, span = data.length > 1 ? data[1].t - data[0].t : 3600;
  for (const t of marks) {
    const x = L + (t - t0) / span * step;
    if (x < L || x > W) continue;
    svg.append(s("line", { x1: x, x2: x, y1: T, y2: H - B, stroke: "var(--ink)", "stroke-width": 1,
      "stroke-dasharray": "3 3" }));
  }
  for (const i of [0, Math.floor(data.length / 2), data.length - 1]) {
    if (!data[i]) continue;
    const anchor = i === 0 ? "start" : i === data.length - 1 ? "end" : "middle";
    svg.append(s("text", { x: L + (i + 0.5) * step, y: H - 4, "text-anchor": anchor }, format(data[i].t)));
  }
  const cursor = s("rect", { y: T, height: H - B - T, fill: "var(--ink)", opacity: 0.12, width: 0, x: 0 });
  svg.append(cursor);
  const tip = document.createElement("div");
  tip.className = "tip";
  tip.hidden = true;
  const show = (e) => {
    const box = svg.getBoundingClientRect();
    const i = Math.floor(((e.clientX - box.left) / box.width * W - L) / step);
    if (!data[i]) return hide();
    cursor.setAttribute("x", L + i * step);
    cursor.setAttribute("width", step);
    tip.replaceChildren(...[format(data[i].t), ...data[i].tip].map((line) => {
      const p = document.createElement("div");
      p.textContent = line;
      return p;
    }));
    tip.hidden = false;
    const left = (L + (i + 0.5) * step) / W * box.width;
    tip.style.left = `${Math.min(Math.max(left - tip.offsetWidth / 2, 0), box.width - tip.offsetWidth)}px`;
    tip.style.top = "0px";
  };
  const hide = () => { tip.hidden = true; cursor.setAttribute("width", 0); };
  svg.addEventListener("pointermove", show);
  svg.addEventListener("pointerdown", show);
  if (onpick) {
    svg.style.cursor = "pointer";
    svg.addEventListener("click", (e) => {
      const box = svg.getBoundingClientRect();
      const i = Math.floor(((e.clientX - box.left) / box.width * W - L) / step);
      if (data[i]) onpick(i);
    });
  }
  svg.addEventListener("pointerleave", hide);
  wrap.append(svg, tip);
  return wrap;
}
