import { api, distance, h, toast } from "./ui.js";

import { canMark } from "./marks.js";
import { importPaddocks } from "./paddock.js";

export function staySummary(days, rest) {
  if (![days, rest].every(n => Number.isInteger(n) && n >= 1 && n <= 365)) return "";
  const count = Math.ceil(rest / days) + 1;
  return count > 24 ? count + " paddocks needed. Limit 24. Increase the stay or reduce rest."
    : count + " paddocks · " + count * days + " days per loop · " + (count - 1) * days + " days off if repeated";
}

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

function edgeComparison(drafts) {
  const section = h("section", {"aria-label": "Compare GPS demand"},
    h("h3", {}, "GPS and battery use"),
    h("p", {}, "More ground near a fence can keep GPS on longer. Bars show the share of paddock area within "
      + distance(2 * drafts[0].zone) + " of a fence or keep-out, averaged across stays. Actual use depends on where cattle spend time."));
  for (const draft of drafts) {
    const label = draft.label + (draft.dry.length ? " · missing water" : "");
    section.append(h("div", {style: "margin-bottom:12px"},
      h("div", {style: "display:flex;gap:8px;justify-content:space-between"},
        h("span", {}, label), h("strong", {}, draft.edge_pct + "%")),
      h("div", {"aria-hidden": "true", style: "background:#e0e8e4;border-radius:4px;margin-top:4px"},
        h("div", {style: "height:7px;border-radius:4px;background:"
          + (draft.dry.length ? "#a25918" : "#39674e") + ";width:" + draft.edge_pct + "%"}))));
  }
  return section;
}

export function planPasture(tab, saved) {
  const dialog = h("dialog", {class: "choose", "aria-label": "Plan grazing"});
  const leave = fn => () => { dialog.close(); fn(); };
  if (!saved.length) {
    dialog.append(h("h2", {}, "1 · Save the pasture boundary"),
      h("p", {}, "Draw one outline or import a KML, KMZ or GeoJSON file. Save it, then reopen Plan grazing to mark water and split at physical fences."),
      h("div", {class: "row"},
        h("button", {class: "primary", onclick: leave(() => tab.start([[]], null, {mode: "paddock"}))}, "Draw pasture"),
        h("button", {onclick: leave(() => importPaddocks(tab.app))}, "Import outline"),
        h("button", {onclick: () => dialog.close()}, "Close")));
    dialog.onclose = () => dialog.remove();
    document.body.append(dialog);
    dialog.showModal();
    return;
  }
  const pasture = h("select", {style: "max-width:100%"}, saved.map(p => h("option", {value: p.id}, p.name)));
  const input = value => h("input", {type: "number", value, min: 1, max: 365, required: true, style: "width:5em"});
  const days = input(4), rest = input(28);
  const lanes = h("input", {type: "checkbox"});
  const head = h("input", {type: "number", min: 1, max: 100000, placeholder: "Optional", style: "width:7em"});
  const prefix = h("input", {type: "text", maxLength: 50, placeholder: "Pasture name", style: "width:10em"});
  const setup = tab.grazingSetup;
  if (setup && saved.some(p => String(p.id) === setup.id)) {
    pasture.value = setup.id;
    days.value = setup.days;
    rest.value = setup.rest;
    head.value = setup.head;
    prefix.value = setup.prefix;
    lanes.checked = setup.lanes;
  }
  const mark = kind => leave(() => {
    tab.grazingSetup = {id: pasture.value, days: days.value, rest: rest.value, head: head.value, prefix: prefix.value, lanes: lanes.checked};
    tab.marks.start(kind);
  });
  const state = tab.app.state ?? {};
  const water = (state.marks ?? []).filter(m => m.kind === "water").length;
  const summary = h("p", {"aria-live": "polite"});
  const update = () => {
    summary.textContent = staySummary(+days.value, +rest.value);
    summary.className = +rest.value > 23 * +days.value ? "warn" : "muted";
  };
  update();
  const results = h("div", {"aria-live": "polite"});
  const error = h("p", {class: "warn", role: "alert"});
  const close = h("button", {type: "button", onclick: () => dialog.close()}, "Close");
  const form = h("form", {}, h("h2", {}, "Plan grazing"),
    h("h3", {}, "1 · Check the map"),
    h("label", {}, "Pasture ", pasture),
    h("p", {}, "Across this ranch · " + water + (water === 1 ? " water mark · " : " water marks · ") + (state.barriers ?? []).length + " physical fence lines"),
    h("p", {class: water ? "muted" : "warn"}, water
      ? "Preview checks water inside this pasture. Check gates and the route to each trough yourself."
      : "Mark a trough before saving a layout. You can still preview dry areas."),
    canMark() && h("details", {}, h("summary", {}, "Add to the map"),
      h("p", {}, "Save the mark, then reopen Plan grazing to continue."),
      h("div", {class: "row"},
        h("button", {type: "button", onclick: mark("water")}, "Mark water"),
        h("button", {type: "button", onclick: mark("barrier")}, "Mark physical fence"),
        h("button", {type: "button", onclick: mark("gate")}, "Mark gate"))),
    h("h3", {}, "2 · Plan the stays"),
    h("label", {class: "row"}, "Days per stay ", days),
    h("label", {class: "row"}, "Minimum rest days ", rest),
    h("label", {class: "row"}, "Head grazing together ", head),
    h("label", {class: "row"}, "Paddock name prefix ", prefix),
    h("label", {class: "row"}, lanes, " Try a shared lane to water"),
    summary, h("div", {class: "row"}, h("button", {class: "primary", type: "submit"}, "Preview layouts"), close));
  let busy = false;
  function lock(value) {
    busy = value;
    for (const el of dialog.querySelectorAll("button, input, select")) el.disabled = value;
  }
  dialog.oncancel = e => { if (busy) e.preventDefault(); };
  form.oninput = () => { update(); results.replaceChildren(); error.textContent = ""; };
  // Fewer, bigger paddocks until a layout has water in every one: the default asks a small pasture for eight.
  async function findFit(from) {
    const wanted = +rest.value;
    lock(true);
    try {
      for (let n = from; n > 1; n--) {
        const r = await api("paddocks/" + pasture.value + "/plan", {days: +days.value, rest: (n - 1) * +days.value, lanes: lanes.checked});
        if (!r.drafts.some(d => !d.dry.length)) continue;
        rest.value = (n - 1) * +days.value;
        lock(false);
        update();
        return preview(wanted);
      }
      error.textContent = "Even two paddocks don't fit with water in each. Mark another trough, or use the pasture whole.";
    } catch (err) { error.textContent = err.message; }
    finally { lock(false); }
  }
  form.onsubmit = e => { e.preventDefault(); return preview(0); };
  async function preview(found) {
    if (busy) return;
    results.replaceChildren();
    error.textContent = "";
    if (+rest.value > 23 * +days.value) return;
    const url = "paddocks/" + pasture.value + "/plan", args = {days: +days.value, rest: +rest.value, lanes: lanes.checked};
    if (prefix.value.trim()) args.prefix = prefix.value.trim();
    const save = async draft => {
      if (busy) return;
      lock(true);
      try {
        tab.rotationDraft = await api(url, {...args, approve: draft.key});
        delete tab.grazingSetup;
        dialog.close();
        await tab.app.refresh(true);
        tab.render();
        toast("Paddocks saved. Review the rotation before starting.");
      } catch (err) { error.textContent = err.message; error.scrollIntoView(); }
      finally { lock(false); }
    };
    lock(true);
    try {
      const response = await api(url, args);
      const ready = response.drafts.filter(d => !d.dry.length).length;
      const review = h("h3", {tabIndex: -1}, "3 · Review layouts"), stays = Math.ceil(args.rest / args.days) + 1;
      results.append(review, h("p", {}, found
        ? `${stays} paddocks is the most that fits here with water in each: ${args.rest} days of rest instead of ${found}. For more rest, mark another trough or plan longer stays.`
        : ready ? ready + " of " + response.drafts.length + " layouts have water in every stay. Check warnings, gates and shared ground before saving."
        : `${stays} paddocks don't fit this pasture with water in each one.`));
      if (!ready && !found && stays > 2) {
        results.append(h("button", {type: "button", class: "primary", onclick: () => findFit(stays - 1)}, "Find the most that fits"));
      }
      if (response.save_problem) results.append(h("p", {class: "warn", role: "alert"}, response.save_problem));
      if (response.drafts.length) {
        const cells = response.drafts[0].cells;
        results.append(h("p", {}, "New paddocks · " + cells[0].name + " through " + cells.at(-1).name));
      }
      if (response.drafts.length) results.append(h("p", {class: "muted"}, "North is up. Blue dots show water. Saving adds paddocks and keeps the original. No fence is sent."));
      if (response.drafts.length && response.drafts.every(d => Number.isFinite(d.edge_pct))) {
        if (ready) results.append(edgeComparison(response.drafts));
      }
      if (ready) {
        results.append(h("details", {}, h("summary", {}, "Offline simulator"),
          h("p", {}, "Includes private pasture coordinates, water and paddock names. Keep this file private. The trial treats the pasture boundary and keep-outs as physical fences."),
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
        if (Number.isFinite(draft.edge_pct)) {
          results.append(h("details", {},
            h("summary", {}, draft.edge_pct + "% near a fence · View by paddock"),
            draft.cells.map((cell, i) => h("div", {class: "row"},
              h("span", {class: "grow", style: "overflow-wrap:anywhere"}, cell.name),
              h("span", {}, cell.edge_pct + "%" + (draft.dry.includes(i + 1) ? " · missing water" : ""))))));
        }
        if (draft.lane_width_m) {
          results.append(h("p", {class: "warn"}, "Cows can stay on the shared lane: in our simulator herds spent most of a four-day stay there and hardly "
            + "grazed the new paddock. A trough in each paddock works better."));
        }
        if (draft.shared) {
          const shape = draft.hub ? distance(draft.hub.radius_m) + " radius hub" : distance(draft.lane_width_m) + " wide lane";
          results.append(h("p", {class: "muted"}, "Blue area · " + shape + " · " + draft.shared_acres
            + " shared acres stay open every day. Check fences and gates before saving."));
        }
        for (const note of draft.warnings) results.append(h("p", {class: "warn"}, note));
        if (response.save_problem && !draft.dry.length) continue;
        results.append(draft.dry.length
          ? h("p", {class: "warn"}, "No water clear of the warning zone in paddocks " + draft.dry.join(", ") + ". Check water marks, or try the layout around the water.")
          : h("button", {class: "primary", onclick: () => save(draft)}, "Save paddocks and review rotation"));
      }
      for (const problem of response.problems) results.append(h("p", {class: "warn"}, problem));
      review.focus();
      review.scrollIntoView({block: "start"});
    } catch (err) { error.textContent = err.message; }
    finally { lock(false); }
  }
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
