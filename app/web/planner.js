import { api, h, toast } from "./ui.js";

function diagram(draft) {
  const canvas = h("canvas", {width: 680, height: 390, style: "width:100%;height:auto",
    role: "img", "aria-label": draft.label + " grazing paddocks and marked water"});
  const g = canvas.getContext("2d");
  const pts = draft.cells.flatMap(c => c.rings[0]);
  const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
  const midX = (Math.min(...xs) + Math.max(...xs)) / 2, midY = (Math.min(...ys) + Math.max(...ys)) / 2;
  const k = Math.cos(midY * Math.PI / 180);
  const scale = Math.min(634 / ((Math.max(...xs) - Math.min(...xs)) * k), 350 / (Math.max(...ys) - Math.min(...ys)));
  const xy = ([x, y]) => [340 + (x - midX) * k * scale, 195 - (y - midY) * scale];
  draft.cells.forEach((cell, i) => {
    g.beginPath();
    for (const ring of cell.rings) {
      g.moveTo(...xy(ring[0]));
      ring.slice(1).forEach(p => g.lineTo(...xy(p)));
      g.closePath();
    }
    g.fillStyle = draft.dry.includes(i + 1) ? "#f5c694" : i % 2 ? "#b9d7b1" : "#dcebd1";
    g.strokeStyle = "#356145";
    g.lineWidth = 2;
    g.fill("evenodd");
    g.stroke();
    g.fillStyle = "#14321f";
    g.font = "bold 23px sans-serif";
    g.textAlign = "center";
    g.fillText(String(i + 1), ...xy(cell.label_at));
  });
  if (draft.shared) {
    g.beginPath();
    g.moveTo(...xy(draft.shared[0]));
    draft.shared.slice(1).forEach(p => g.lineTo(...xy(p)));
    g.closePath();
    g.fillStyle = "#a7d7ef";
    g.fill();
    g.strokeStyle = "#145ea8";
    g.stroke();
  }
  for (const p of draft.water) {
    g.beginPath();
    g.arc(...xy(p), 7, 0, 2 * Math.PI);
    g.fillStyle = "#145ea8";
    g.fill();
    g.strokeStyle = "white";
    g.stroke();
  }
  return canvas;
}

export function planPasture(tab, saved) {
  const dialog = h("dialog", {class: "choose", "aria-label": "Plan grazing"});
  const pasture = h("select", {style: "max-width:100%"}, saved.map(p => h("option", {value: p.id}, p.name)));
  const input = value => h("input", {type: "number", value, min: 1, max: 365, required: true, style: "width:5em"});
  const days = input(4), rest = input(28);
  const lanes = h("input", {type: "checkbox", checked: true});
  const head = h("input", {type: "number", min: 1, max: 100000, placeholder: "Optional", style: "width:7em"});
  const results = h("div", {"aria-live": "polite"});
  const error = h("p", {class: "warn", role: "alert"});
  const close = h("button", {type: "button", onclick: () => dialog.close()}, "Close");
  const form = h("form", {}, h("h2", {}, "Plan grazing"),
    h("p", {}, "Choose one saved pasture. Split along real fences first. Check gates and water access yourself."),
    h("label", {}, "Pasture ", pasture), h("label", {class: "row"}, "Days per stay ", days),
    h("label", {class: "row"}, "Minimum rest days ", rest),
    h("label", {class: "row"}, "Head grazing together ", head),
    h("label", {class: "row"}, lanes, " Try a shared lane to water"),
    h("div", {class: "row"}, h("button", {class: "primary", type: "submit"}, "Preview layouts"), close));
  let busy = false;
  function lock(value) {
    busy = value;
    for (const el of dialog.querySelectorAll("button, input, select")) el.disabled = value;
  }
  dialog.oncancel = e => { if (busy) e.preventDefault(); };
  form.oninput = () => { results.replaceChildren(); error.textContent = ""; };
  form.onsubmit = async e => {
    e.preventDefault();
    if (busy) return;
    results.replaceChildren();
    error.textContent = "";
    const url = "paddocks/" + pasture.value + "/plan", args = {days: +days.value, rest: +rest.value, lanes: lanes.checked};
    const save = async draft => {
      if (busy) return;
      lock(true);
      try {
        tab.rotationDraft = await api(url, {...args, approve: draft.key});
        dialog.close();
        await tab.app.refresh(true);
        tab.render();
        toast("Paddocks saved. Review the rotation before starting.");
      } catch (err) { error.textContent = err.message; }
      finally { lock(false); }
    };
    lock(true);
    try {
      const response = await api(url, args);
      results.append(h("p", {class: "muted"}, "North is up. Blue dots show water. Saving adds paddocks and keeps the original. No fence is sent."));
      if (response.drafts.some(d => !d.dry.length)) {
        results.append(h("details", {}, h("summary", {}, "Offline simulator"),
          h("p", {}, "Includes private pasture coordinates, water and paddock names. Keep this file private. The trial currently requires a rectangular pasture aligned north and east."),
          h("button", {type: "button", onclick: () => {
            const blob = new Blob([JSON.stringify(response)], {type: "application/json"});
            const href = URL.createObjectURL(blob);
            h("a", {href, download: "grazing-preview.json"}).click();
            setTimeout(() => URL.revokeObjectURL(href), 60000);
          }}, "Download preview for simulation")));
      }
      for (const b of response.barriers ?? []) {
        results.append(h("button", {onclick: () => {
          const source = saved.find(p => p.id === Number(pasture.value));
          if (!source || !confirm("Split " + source.name + " along " + b.name
            + "? The cut extends through the entire pasture. This changes the saved paddock after you name both pieces.")) return;
          dialog.close();
          tab.app.splitting = {id: source.id, name: source.name, pts: [b.line[0]]};
          tab.app.splitTap(b.line[1]);
        }}, "Split along " + b.name));
      }
      for (const draft of response.drafts) {
        results.append(h("h3", {}, draft.label), diagram(draft),
          h("p", {}, draft.cells.length + " stays × " + draft.days + " days · " + draft.rest + " days off if repeated"),
          h("p", {}, grazingArea(draft, +head.value)));
        if (draft.shared) {
          const shape = draft.hub ? draft.hub.radius_m + " m radius hub" : draft.lane_width_m + " m wide lane";
          results.append(h("p", {class: "muted"}, "Blue area · " + shape + " · " + draft.shared_acres
            + " shared acres stay open every day. Check fences and gates before saving."));
        }
        for (const note of draft.warnings) results.append(h("p", {class: "warn"}, note));
        results.append(draft.dry.length
          ? h("p", {class: "warn"}, "No water clear of the warning zone plus 2.5 m in paddocks " + draft.dry.join(", ") + ". Check water marks, or try the layout around the water.")
          : h("button", {class: "primary", onclick: () => save(draft)}, "Save paddocks and review rotation"));
      }
      for (const problem of response.problems) results.append(h("p", {class: "warn"}, problem));
    } catch (err) { error.textContent = err.message; }
    finally { lock(false); }
  };
  dialog.append(form, error, results);
  dialog.onclose = () => dialog.remove();
  document.body.append(dialog);
  dialog.showModal();
}

// Minimum rest within a repeating plan. A repeated paddock can have several different gaps.
export function rotationReview(draft, paddocks) {
  const byId = new Map(paddocks.map(p => [p.id, p]));
  const { steps, loop } = draft;
  if (!steps.length || steps.length > 50) return {error: "Choose 1 to 50 stays."};
  const first = new Map(), last = new Map(), gaps = new Map();
  let total = 0;
  function gap(id, days) {
    gaps.set(id, Math.min(gaps.get(id) ?? Infinity, days));
  }
  for (const {paddock_id: id, days} of steps) {
    if (!byId.has(id)) return {error: "A paddock is unavailable. Replace or remove it."};
    if (!Number.isFinite(days) || days < 0.25 || days > 365) return {error: "Enter 0.25 to 365 days for each stay."};
    if (last.has(id)) gap(id, total - last.get(id));
    else first.set(id, total);
    total += days;
    last.set(id, total);
  }
  if (loop) for (const [id, start] of first) gap(id, total - last.get(id) + start);
  const short = [];
  for (const [id, days] of gaps) {
    const p = byId.get(id);
    if (days + 1e-9 < p.rest_ready_d) short.push({name: p.name, days, target: p.rest_ready_d});
  }
  return {total, count: first.size, minimum: gaps.size ? Math.min(...gaps.values()) : null, short};
}

export function reviewPanel(draft, saved) {
  const result = rotationReview(draft, saved);
  if (result.error) return h("p", {class: "warn"}, result.error);
  const days = n => Number(n.toFixed(2)) + (n === 1 ? " day" : " days");
  return h("div", {class: "rotation-review"},
    h("b", {}, days(result.total) + (draft.loop ? " per loop" : " · one pass") + " · " + result.count
      + (result.count === 1 ? " paddock" : " paddocks")),
    h("div", {}, result.minimum === null ? "No return visits planned." : "Shortest planned rest · " + days(result.minimum)),
    result.short.map(x => h("div", {class: "warn"}, x.name + " · " + days(x.days) + " off, target " + days(x.target))),
    h("div", {class: "muted small"}, "Excludes travel and earlier grazing. Rest targets are a guide."));
}

// Exclude the common lane or hub from each stay's acreage. No forage or carrying-capacity model.
export function grazingArea(draft, head) {
  const values = draft.cells.map(c => c.exclusive_acres ?? c.acres);
  const lo = Math.min(...values), hi = Math.max(...values);
  const range = (a, b) => a === b ? a : a + "–" + b;
  const load = head > 0 && lo > 0
    ? " · " + range((head * draft.days / hi).toFixed(1), (head * draft.days / lo).toFixed(1)) + " head-days/acre"
    : "";
  return range(lo, hi) + " exclusive acres per stay" + load + ". Check forage separately.";
}
