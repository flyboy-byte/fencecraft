import { api, h, toast } from "./ui.js";

const CATEGORIES = {
  run: "Simulation", pasture: "Pasture", herd: "Herd setup", cows: "Cattle behavior", weather: "Weather",
  gps: "GPS", firmware: "Radio, power & board", collar: "Collar settings", fence: "Fences", faults: "Faults",
};

const label = (name) => name.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
const text = (value) => value == null ? "" : typeof value === "object" ? JSON.stringify(value) : String(value);
const own = (object, key) => Object.hasOwn(object ?? {}, key);
const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function makeInput(spec, value, help) {
  const attributes = {disabled: Boolean(spec.fixed), "aria-describedby": help};
  if (spec.choices.length) {
    return h("select", attributes, spec.choices.map((choice) =>
      h("option", {value: choice, selected: choice === value}, choice)));
  }
  const numeric = spec.type === "number" || spec.type === "integer";
  return h("input", {...attributes, type: spec.type === "boolean" ? "checkbox" : numeric ? "number" : "text",
    value: text(value), checked: spec.type === "boolean" && value === true,
    step: numeric ? spec.type === "integer" ? 1 : "any" : undefined, min: spec.range?.[0], max: spec.range?.[1]});
}

function readInput(input, spec) {
  if (spec.type === "boolean") return input.checked;
  if (!input.value.trim()) return undefined;
  if (spec.type === "array") {
    const value = JSON.parse(input.value);
    if (!Array.isArray(value)) throw new Error("Enter a JSON array.");
    return value;
  }
  if (spec.type === "number" || spec.type === "integer") return Number(input.value);
  return input.value;
}

export async function openSandboxSettings(presetLabel) {
  const dialog = document.getElementById("sandbox-settings");
  if (dialog.open) return;
  const header = h("div", {class: "settings-header"},
    h("div", {}, h("h2", {id: "sandbox-settings-title"}, "Advanced settings"),
      h("p", {class: "muted"}, `${presetLabel} · Sandbox`)),
    h("button", {type: "button", onclick: () => dialog.close()}, "Close"));
  const content = h("div", {class: "settings-loading", role: "status"}, "Loading settings…");
  dialog.replaceChildren(header, content);
  dialog.showModal();
  try {
    const model = await api("sandbox/settings");
    if (dialog.open && dialog.contains(content)) content.replaceWith(editor(dialog, model));
  } catch (error) {
    content.textContent = error.message;
  }
}

// Fault level (F1, PLAN §7): one tap sets the simulated faults. Realistic = the preset's own values (estimates, not
// measured on real collars yet); Off = clean GPS and no resets or outages; Harsh = a poor antenna, collar resets and a
// base outage each day. The radio's own losses are physics and stay as they are.
const FAULTS = {
  off: {"gps.bad_every_h": 1000000, "gps.drop_every_h": 1000000, "gps.bad_factor": 1, "faults.reboots_per_day": 0,
    "faults.outage": [], "faults.base_reboot": []},
  harsh: {"gps.sigma_m": 3, "gps.white_m": 1, "gps.bad_every_h": 3, "gps.drop_every_h": 6, "gps.bad_factor": 3,
    "faults.reboots_per_day": 0.5, "faults.outage": [[20, 2]], "faults.base_reboot": [12]},
};
const FAULT_KEYS = [...new Set([...Object.keys(FAULTS.off), ...Object.keys(FAULTS.harsh)])];

function editor(dialog, model) {
  const drafts = new Map();
  const rows = [];
  let category = Object.keys(model.sections)[0];
  let submitting = false;

  const search = h("input", {type: "search", placeholder: "Search all settings", "aria-label": "Search all settings"});
  const changed = h("input", {type: "checkbox"});
  const heading = h("h3");
  const result = h("p", {class: "muted settings-results", role: "status"});
  const error = h("p", {class: "bad settings-error", role: "alert", hidden: true});
  const apply = h("button", {class: "primary", disabled: true}, "Apply & reset");
  const cancel = h("button", {type: "button", onclick: () => dialog.close()}, "Cancel");
  const draftStatus = h("span", {class: "muted", role: "status"}, "No changes");
  const scroll = h("div", {class: "settings-scroll"});
  const buttons = Object.keys(model.sections).map((key) => [key, h("button", {
    type: "button", onclick: () => {
      category = key;
      search.value = "";
      changed.checked = false;
      render();
      scroll.scrollTop = 0;
    },
  }, CATEGORIES[key] ?? label(key))]);

  function isChanged(row) {
    if (drafts.has(row.id)) return drafts.get(row.id) !== undefined;
    return own(model.overrides[row.group], row.name);
  }

  function render() {
    const term = search.value.trim().toLowerCase();
    const browse = !term && !changed.checked;
    let shown = 0;
    for (const row of rows) {
      const visible = (!browse || row.group === category) && (!term || row.match.includes(term))
        && (!changed.checked || isChanged(row));
      row.element.hidden = !visible;
      if (visible) shown++;
    }
    for (const [key, button] of buttons) button.setAttribute("aria-pressed", String(browse && key === category));
    heading.textContent = browse ? CATEGORIES[category] ?? label(category) : term ? "Search results" : "Custom settings";
    result.textContent = shown ? `${shown} ${shown === 1 ? "setting" : "settings"}` : "No matching settings";
    draftStatus.textContent = drafts.size ? `${drafts.size} unsaved ${drafts.size === 1 ? "change" : "changes"}` : "No changes";
    apply.disabled = submitting || drafts.size === 0;
  }

  for (const [group, settings] of Object.entries(model.sections)) {
    for (const [name, spec] of Object.entries(settings)) {
      const id = `${group}.${name}`;
      const preset = model.preset_values[group]?.[name] ?? spec.default;
      const value = model.values[group]?.[name] ?? spec.default;
      const current = model.overrides[group]?.[name];
      const input = makeInput(spec, value, `setting-help-${id}`);
      const reset = h("button", {type: "button", class: "settings-use-preset", hidden: true}, "Use preset");
      const row = {id, name, group, input, match: `${group} ${CATEGORIES[group]} ${label(name)} ${name} ${spec.help}`.toLowerCase()};
      const sync = (edited) => {
        if (equal(edited, current)) drafts.delete(id);
        else drafts.set(id, edited);
        reset.hidden = spec.fixed || (!own(model.overrides[group], name) && !drafts.has(id))
          || (drafts.has(id) && drafts.get(id) === undefined);
        render();
      };
      input.addEventListener("input", () => {
        input.setCustomValidity("");
        try {
          const next = readInput(input, spec);
          sync(equal(next, preset) ? undefined : next);
        } catch {
          drafts.set(id, input.value);
          input.setCustomValidity("Enter a JSON array.");
          render();
        }
      });
      reset.hidden = Boolean(spec.fixed) || !own(model.overrides[group], name);
      reset.addEventListener("click", () => {
        if (spec.type === "boolean") input.checked = Boolean(preset);
        else input.value = text(preset);
        input.setCustomValidity("");
        sync(undefined);
      });
      row.element = h("div", {class: "sandbox-setting"},
        h("label", {}, h("span", {}, label(name)), input),
        h("small", {id: `setting-help-${id}`, class: "muted"}, spec.fixed ?? spec.help),
        reset);
      rows.push(row);
      scroll.append(row.element);
    }
  }

  const setFaults = (level) => {
    for (const id of FAULT_KEYS) {
      const row = rows.find((r) => r.id === id);
      if (!row) continue;
      const spec = model.sections[row.group][row.name];
      const value = level === "realistic" ? model.preset_values[row.group]?.[row.name] ?? spec.default : FAULTS[level][id]
        ?? model.preset_values[row.group]?.[row.name] ?? spec.default;
      row.input.value = text(value);
      row.input.dispatchEvent(new Event("input"));
    }
    toast(`Faults: ${level}. Apply & reset to use it.`);
  };
  const faultRow = h("div", {class: "fault-row", role: "group", "aria-label": "Fault level"},
    h("span", {class: "eyebrow"}, "Faults"),
    h("div", {class: "seg"}, ...[["off", "Off"], ["realistic", "Realistic"], ["harsh", "Harsh"]].map(([level, name]) =>
      h("button", {type: "button", onclick: () => setFaults(level)}, name))),
    h("small", {class: "muted"}, "GPS dropouts, collar resets, base outages. Rates are estimates until real collars are measured."));

  search.addEventListener("input", () => { render(); scroll.scrollTop = 0; });
  changed.addEventListener("change", () => { render(); scroll.scrollTop = 0; });
  render();

  return h("form", {class: "settings-editor", noValidate: true, onsubmit: async (event) => {
    event.preventDefault();
    if (submitting || !drafts.size) return;
    const invalid = rows.find((row) => drafts.has(row.id) && !row.input.validity.valid);
    if (invalid) {
      category = invalid.group;
      search.value = "";
      changed.checked = false;
      render();
      invalid.input.focus();
      invalid.input.reportValidity();
      return;
    }
    if (!confirm("Apply these settings and restart this sandbox? Its current history and fences will be cleared.")) return;
    submitting = true;
    error.hidden = true;
    render();
    const overrides = structuredClone(model.overrides);
    for (const row of rows) {
      if (!drafts.has(row.id)) continue;
      const group = overrides[row.group] ??= {};
      const value = drafts.get(row.id);
      if (value === undefined) delete group[row.name];
      else group[row.name] = value;
    }
    try {
      await api("sandbox/reset", {preset: model.preset, overrides});
      location.reload();
    } catch (e) {
      error.textContent = e.message;
      error.hidden = false;
    } finally {
      submitting = false;
      render();
    }
  }},
  faultRow,
  h("div", {class: "settings-tools"}, search, h("label", {}, changed, " Custom only")),
  h("div", {class: "settings-categories", role: "group", "aria-label": "Settings categories"}, buttons.map(([, button]) => button)),
  h("div", {class: "settings-heading"}, heading, result),
  scroll,
  h("div", {class: "settings-footer"}, error, h("div", {class: "settings-footer-row"}, draftStatus, cancel, apply)));
}
