// Water, gates and other marks: their icons, and the list on the Fence tab where they are added and removed.
// Marks are notes for people and for fence warnings. No collar sees them.
import { api, h, sandboxPage, session, toast } from "./ui.js";

export const MARK_KINDS = {
  water: { label: "Water", color: "#1565c0" },
  gate: { label: "Gate", color: "#8a5200" },
  other: { label: "Other", color: "#47555c" },
};
export const markTitle = (m) => m.name || MARK_KINDS[m.kind].label;
// On the live ranch only the owner changes marks; a sandbox belongs to its browser.
export const canMark = () => sandboxPage || session.owner || (!session.public && !session.role);

// A square badge with a white drawing, 24 px on screen (drawn at twice that).
export function markIcon(kind) {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 48;
  const g = canvas.getContext("2d");
  g.fillStyle = MARK_KINDS[kind].color;
  g.strokeStyle = "#fff";
  g.lineWidth = 3;
  g.beginPath();
  g.roundRect(3, 3, 42, 42, 12);
  g.fill();
  g.stroke();
  g.fillStyle = "#fff";
  g.beginPath();
  if (kind === "water") { // a drop
    g.moveTo(24, 10);
    g.bezierCurveTo(30, 19, 35, 24, 35, 29);
    g.arc(24, 29, 11, 0, Math.PI);
    g.bezierCurveTo(13, 24, 18, 19, 24, 10);
    g.fill();
  } else if (kind === "gate") { // two posts, two rails and a brace
    for (const [x, y, w, hh] of [[11, 13, 4, 24], [33, 13, 4, 24], [15, 18, 18, 4], [15, 29, 18, 4]]) g.rect(x, y, w, hh);
    g.fill();
    g.beginPath();
    g.moveTo(15, 32);
    g.lineTo(33, 20);
    g.stroke();
  } else {
    g.arc(24, 24, 7, 0, 2 * Math.PI);
    g.fill();
  }
  return g.getImageData(0, 0, 48, 48);
}

export class Marks {
  constructor(app) {
    this.app = app;
    this.adding = null; // {kind, name, point} while one is being placed
  }

  list() { return this.app.state?.marks ?? []; }

  // A tap on the map places the mark being added.
  tap(point) {
    if (!this.adding) return false;
    document.activeElement?.blur(); // or the panel would not redraw with the name field focused
    if (this.adding.kind === "barrier" && !this.adding.start) this.adding.start = point;
    else this.adding.point = point;
    this.changed();
    return true;
  }

  start(kind) {
    this.adding = { kind, name: "", point: null };
    this.changed();
  }

  cancel() {
    if (!this.adding) return;
    this.adding = null;
    this.changed();
  }

  changed() {
    this.app.drawMarks();
    this.app.fence.render();
  }

  async save() {
    const { kind, name, point } = this.adding;
    if (this.saving) return;
    this.saving = true;
    try {
      if (kind === "barrier") {
        const rows = await api("barriers", {name: name.trim(), line: [this.adding.start, point]});
        this.app.state.barriers = rows;
        this.adding = null;
        toast("Physical fence saved for planning");
        return;
      }
      const mark = await api("marks", { kind, name, lon: point[0], lat: point[1] });
      this.app.state.marks = [...this.list(), mark];
      this.adding = null;
      toast(`${markTitle(mark)} marked`);
    } catch (error) { toast(error.message); }
    finally {
      this.saving = false;
      this.changed();
    }
  }

  async remove(mark) {
    if (!confirm(`Delete the mark "${markTitle(mark)}"?`)) return;
    try {
      await api(`marks/${mark.id}`, undefined, "DELETE");
      this.app.state.marks = this.list().filter((m) => m.id !== mark.id);
    } catch (error) { toast(error.message); }
    this.changed();
  }

  show(mark) {
    this.app.map.reveal([mark.lon, mark.lat], 0, 15);
    this.app.map.note([mark.lon, mark.lat], markTitle(mark));
  }

  async removeBarrier(b) {
    if (!confirm("Remove " + b.name + " from planning? This will not change any saved paddock.")) return;
    try {
      const rows = await api("barriers/" + b.id, undefined, "DELETE");
      this.app.state.barriers = rows;
      this.changed();
    } catch (error) { toast(error.message); }
  }

  card() {
    const list = this.list(), adding = this.adding, may = canMark();
    const barriers = this.app.state?.barriers ?? [];
    const physical = adding?.kind === "barrier";
    if (!may && !list.length && !barriers.length) return null;
    return h("section", { class: "marks" },
      h("h2", {}, "Water, gates and marks"),
      list.length ? h("div", { class: "list" }, list.map((m) => h("div", { class: "item" },
        h("span", { class: "lead status", style: `--c:${MARK_KINDS[m.kind].color}` }),
        h("span", { class: "title" }, markTitle(m)),
        h("span", { class: "sub" }, MARK_KINDS[m.kind].label),
        h("span", { class: "end" },
          h("button", { class: "ghost small", onclick: () => this.show(m), "aria-label": `Show ${markTitle(m)} on map` }, "Map"),
          may && h("button", { class: "ghost small bad", onclick: () => this.remove(m), "aria-label": `Delete ${markTitle(m)}` }, "Delete")))))
        : h("p", { class: "muted" }, "Nothing marked yet. With water marked, a fence that leaves it out says so."),
      barriers.map(b => h("div", {class: "row"}, h("span", {class: "grow"}, "Fence · " + b.name),
        h("button", {class: "small", onclick: () => this.app.map.reveal(b.line[0], 0, 15)}, "Map"),
        may && h("button", {class: "small bad", onclick: () => this.removeBarrier(b)}, "Remove"))),
      may && !adding && h("button", {onclick: () => this.start("barrier")}, "+ Physical fence"),
      may && (adding ? h("div", { class: "card" },
        h("b", {}, physical ? (adding.start ? "Tap the other end. Tap again to adjust it." : "Tap the first fence post on the map.")
          : adding.point ? "Tap again to move it" : `Tap the map where the ${adding.kind === "other" ? "mark goes"
          : `${adding.kind} is`}`),
        h("label", { class: "field" }, "Name", h("input", { maxlength: 40, value: adding.name, placeholder: physical ? "Required" : "optional",
          oninput: (e) => { adding.name = e.target.value; } })),
        h("div", { class: "row" },
          h("button", { class: "primary grow", disabled: !adding.point || this.saving,
            onclick: () => this.save() }, physical ? "Save physical fence" : "Save mark"),
          h("button", { onclick: () => this.cancel() }, "Cancel")))
        : h("div", { class: "chips" }, Object.entries(MARK_KINDS).map(([kind, k]) =>
          h("button", { onclick: () => this.start(kind) }, `+ ${k.label}`)))),
      sandboxPage && h("p", { class: "muted" },
        "A marked trough gives simulated cows another place to drink. They choose whether and when to go there."));
  }
}
