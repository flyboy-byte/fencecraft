// The map: fences with their warning zone, animals, marks, one animal's track, the heat map and the fence drawing
// handles.
import { MARK_KINDS, markIcon } from "./marks.js";
import { snapPoint } from "./snap.js";

const EMPTY = { type: "FeatureCollection", features: [] };
const fc = (features) => ({ type: "FeatureCollection", features });
const feature = (geometry, properties = {}) => ({ type: "Feature", geometry, properties });

// Signed area: positive when the ring runs anticlockwise on a north-up map.
function area(ring) {
  return ring.reduce((s, [x, y], i) => {
    const [u, v] = ring[(i + 1) % ring.length];
    return s + (x * v - u * y);
  }, 0) / 2;
}
// Outer rings anticlockwise and keep-outs clockwise, so "left of the line" is always the grazing side.
const oriented = (ring, anticlockwise) => (area(ring) > 0) === anticlockwise ? ring : [...ring].reverse();
const closed = (ring) => [...ring, ring[0]];
// Area-weighted centre of a ring [[lon, lat], ...] (where a paddock's name goes).
function centre(ring) {
  let a = 0, x = 0, y = 0;
  for (let i = 0; i < ring.length; i++) {
    const [x0, y0] = ring[i], [x1, y1] = ring[(i + 1) % ring.length];
    const f = x0 * y1 - x1 * y0;
    a += f; x += (x0 + x1) * f; y += (y0 + y1) * f;
  }
  if (Math.abs(a) < 1e-14) return ring[0];
  return [x / (3 * a), y / (3 * a)];
}
// The same loop as a line that starts halfway along an edge, so every corner gets a proper join.
const loop = (ring) => {
  const [a, b] = [ring[ring.length - 1], ring[0]];
  const mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  return [mid, ...ring, mid];
};

export class RanchMap {
  constructor(container, { onAnimal, onTap, onShock, onMark }) {
    this.map = new maplibregl.Map({
      container, center: [-104.95, 34.30], zoom: 14, maxZoom: 20, attributionControl: { compact: true },
      dragRotate: false, pitchWithRotate: false,
      style: {
        version: 8,
        sources: {
          // Aerial photos of the USA, public domain, from the USGS National Map. Sharpest at zoom 16.
          aerial: { type: "raster", tileSize: 256, maxzoom: 16, attribution: "USGS The National Map",
            tiles: ["https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}"] },
          osm: { type: "raster", tileSize: 256, maxzoom: 19, attribution: "© OpenStreetMap contributors",
            tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"] },
        },
        layers: [
          { id: "bg", type: "background", paint: { "background-color": "#c9cfc0" } },
          { id: "osm", type: "raster", source: "osm", paint: { "raster-saturation": -0.4 },
            layout: { visibility: "none" } },
          // start() enables the selected background once the local layers are ready.
          { id: "aerial", type: "raster", source: "aerial", layout: { visibility: "none" } },
        ],
      },
    });
    this.map.touchZoomRotate.disableRotation();
    this.map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    const locate = new maplibregl.GeolocateControl({ trackUserLocation: true });
    this.map.addControl(locate, "top-right");
    // Where the phone is, once the rancher has tapped locate: the cow page says how far and which way she is.
    this.me = null;
    this.goToMe = () => locate.trigger();
    locate.on("geolocate", (e) => { this.me = { lat: e.coords.latitude, lon: e.coords.longitude, t: Date.now() }; });
    this.map.addControl(new maplibregl.ScaleControl({ unit: "imperial" }), "bottom-left");
    this.onAnimal = onAnimal;
    this.onTap = onTap;
    this.onShock = onShock;
    this.popup = null;
    this.handles = [];
    this.fitted = false;
    this.ready = new Promise((resolve) => this.map.once("load", () => { this.layers(); resolve(); }));
    this.map.on("click", (e) => {
      if (this.onTap?.([e.lngLat.lng, e.lngLat.lat])) return;
      const box = [[e.point.x - 12, e.point.y - 12], [e.point.x + 12, e.point.y + 12]];
      const hit = this.map.queryRenderedFeatures(box, { layers: ["animals"] })[0];
      const shock = this.map.queryRenderedFeatures(box, { layers: ["shocks"] })[0];
      // A cow and a shock under one finger: the nearer one.
      const away = (f) => this.map.project(f.geometry.coordinates).dist(e.point);
      if (shock && (!hit || away(shock) <= away(hit))) return this.onShock?.(shock.properties.key);
      this.onAnimal(hit ? hit.properties.id : null);
      const mark = !hit && this.map.queryRenderedFeatures(box, { layers: ["marks"] })[0];
      if (mark) onMark?.(mark.properties.id);
    });
  }

  layers() {
    const m = this.map;
    for (const id of ["heat", "land", "lanes", "barriers", "paddocks", "archive", "groups", "fence", "next", "zone", "dest", "then", "draft", "track", "marks", "across", "truth-links", "truth", "guide", "animals",
      "selected", "shocks"]) m.addSource(id, { type: "geojson", data: EMPTY });
    for (const kind of Object.keys(MARK_KINDS)) m.addImage(`mark-${kind}`, markIcon(kind), { pixelRatio: 2 });
    const add = (id, type, source, paint, extra = {}) => m.addLayer({ id, type, source, paint, ...extra });
    add("heat", "fill", "heat", { "fill-color": "#1c5cab", "fill-opacity": ["get", "o"] });
    add("land-edge", "line", "land", { "line-color": "#3a2920", "line-width": 4,
      "line-dasharray": [2, 1] });
    // Saved paddocks: tinted by where they are in the rotation (herd in, ready, resting, never grazed), with a name
    // chip each (HTML markers: the map has no text font). The herd's own paddock is drawn as the fence anyway.
    // Saved lanes between paddocks (O51): what a rotation walks the herd through.
    add("lane-fill", "fill", "lanes", { "fill-color": "#e07b24", "fill-opacity": 0.12 });
    add("lane-line", "line", "lanes", { "line-color": "#e07b24", "line-width": 2, "line-dasharray": [1, 1.5] });
    add("paddock-fill", "fill", "paddocks", { "fill-color": ["get", "color"], "fill-opacity": 0.13 });
    add("paddocks", "line", "paddocks", { "line-color": ["get", "color"], "line-width": 2, "line-opacity": 0.9,
      "line-dasharray": [3, 2] });
    // Only the archive currently being read: distinct from any active fence or planning paddock.
    add("archive-line", "line", "archive", { "line-color": "#7d847f", "line-width": 3,
      "line-dasharray": [1, 2] });
    // Groups with their own fence (A4): each in its group's colour.
    add("group-fill", "fill", "groups", { "fill-color": ["get", "color"], "fill-opacity": 0.08 });
    add("group-line", "line", "groups", { "line-color": ["get", "color"], "line-width": 3, "line-dasharray": [3, 1] });
    add("fence-fill", "fill", "fence", { "fill-color": "#2f9e5c", "fill-opacity": 0.1 });
    add("zone", "line", "zone", { "line-color": "#e0a100", "line-opacity": 0.28, "line-width": 1, "line-offset": 0 },
      { layout: { "line-join": "miter" } });
    add("fence-line", "line", "fence", { "line-color": "#17663a", "line-width": 3 });
    add("next-line", "line", "next", { "line-color": "#1565c0", "line-width": 3, "line-dasharray": [2, 1.5] });
    add("dest-fill", "fill", "dest", { "fill-color": "#6a1b9a", "fill-opacity": 0.14 });
    add("dest-line", "line", "dest", { "line-color": "#6a1b9a", "line-width": 2.5 });
    add("then-line", "line", "then", { "line-color": "#c2185b", "line-width": 2.5, "line-dasharray": [1.5, 1.2] });
    add("draft-fill", "fill", "draft", { "fill-color": "#e0662f", "fill-opacity": 0.12 },
      { filter: ["==", ["geometry-type"], "Polygon"] });
    add("draft-line", "line", "draft", { "line-color": "#e0662f", "line-width": 3 });
    add("track", "line", "track", { "line-color": "#3b2f8f", "line-width": 2, "line-opacity": 0.85 });
    add("track-points", "circle", "track", { "circle-radius": 2.5, "circle-color": "#3b2f8f" },
      { filter: ["==", ["geometry-type"], "Point"] });
    add("physical-casing", "line", "barriers", {"line-color": "#fff", "line-width": 5});
    add("physical-line", "line", "barriers", {"line-color": "#582b17", "line-width": 3, "line-dasharray": [3, 1]});
    add("marks", "symbol", "marks", { "icon-opacity": ["case", ["get", "pending"], 0.65, 1] },
      { layout: { "icon-image": ["concat", "mark-", ["get", "kind"]], "icon-allow-overlap": true } });
    add("selected", "circle", "selected", { "circle-radius": 13, "circle-color": "rgba(0,0,0,0)",
      "circle-stroke-color": "#111", "circle-stroke-width": 3 });
    // A ring round the cows that have arrived where the herd is moving to.
    add("across", "circle", "across", { "circle-radius": ["interpolate", ["linear"], ["zoom"], 12, 7, 17, 13],
      "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": "#6a1b9a", "circle-stroke-width": 3 });
    // Sandbox only (E4): the simulator's truth. Faint radio lines from the base mast, a dashed line from the app's dot
    // to where the collar really is, and a ring there: amber sounding, pink pulsing, brown a dropped collar.
    add("truth-links", "line", "truth-links", { "line-color": ["get", "color"], "line-width": ["get", "w"],
      "line-opacity": ["get", "o"], "line-dasharray": [2, 2] });
    add("truth", "circle", "truth", { "circle-radius": ["get", "r"], "circle-color": "rgba(0,0,0,0)",
      "circle-stroke-color": ["get", "color"], "circle-stroke-width": 2.5 });
    // A guided move at work (#100): each cow's trend to where she could be when the next fence lands (red: walking back
    // at the line), the back of the fence now (solid) and where it would go next (dashed).
    add("guide-lines", "line", "guide", { "line-color": ["get", "color"], "line-width": ["get", "w"],
      "line-dasharray": ["case", ["get", "dash"], ["literal", [2, 1.5]], ["literal", [1, 0]]] },
      { filter: ["==", ["geometry-type"], "LineString"] });
    add("guide-ends", "circle", "guide", { "circle-radius": 3, "circle-color": ["get", "color"] },
      { filter: ["==", ["geometry-type"], "Point"] });
    add("animals", "circle", "animals", { "circle-radius": ["interpolate", ["linear"], ["zoom"], 12, 3, 17, 6],
      "circle-color": ["get", "color"], "circle-stroke-color": ["get", "ring"],
      "circle-stroke-width": ["case", ["==", ["get", "ring"], "#fff"], 1.5, 2.5] });
    add("shocks", "circle", "shocks", { "circle-radius": ["case", ["get", "big"], 10, 5.5],
      "circle-color": "#e0197d", "circle-opacity": 0.9, "circle-stroke-color": "#1b0010", "circle-stroke-width": 1.5 });
  }

  // Physical simulator limit; distinct from a virtual fence or saved paddock.
  land(ring) {
    this.set("land", ring ? [feature({ type: "LineString", coordinates: closed(ring) })] : []);
  }

  // Water, gates and other marks. `pending`: one being placed, {kind, point}.
  marks(list, pending) {
    const out = list.map((m) => feature({ type: "Point", coordinates: [m.lon, m.lat] },
      { id: m.id, kind: m.kind, pending: false }));
    if (pending?.point) out.push(feature({ type: "Point", coordinates: pending.point },
      { id: 0, kind: pending.kind, pending: true }));
    this.set("marks", out);
  }

  // Where collars pulsed. Each: {key, lat, lon, big}; ones without a position are left out.
  shocks(list) {
    this.set("shocks", list.filter((p) => p.lat !== null).map((p) =>
      feature({ type: "Point", coordinates: [p.lon, p.lat] }, { key: p.key, big: Boolean(p.big) })));
  }

  // The paddock the herd is moving to (null: no move), and which animals have arrived.
  move(rings, arrived = []) {
    this.set("dest", rings ? [feature({ type: "Polygon", coordinates: rings.map(closed) })] : []);
    this.set("across", arrived.filter((c) => c.lat !== null).map((c) =>
      feature({ type: "Point", coordinates: [c.lon, c.lat] })));
  }

  // Each group's own fence: [{rings, color}].
  groupFences(list) {
    this.set("groups", list.map((g) => feature({ type: "Polygon", coordinates: g.rings.map(closed) }, { color: g.color })));
  }

  lanes(list) {
    this.set("lanes", (list ?? []).map((l) => feature({ type: "Polygon", coordinates: [closed(l.ring)] }, {})));
  }

  // Saved paddocks: [{id, name, rings, status, chip}]; a tap on a chip calls onPick(id).
  paddocks(list, onPick, chips = true) {
    const COLORS = { herd: "#17663a", ready: "#2f9e5c", resting: "#d08a1e", never: "#6b8fb3" };
    this.set("paddocks", list.map((p) => feature({ type: "Polygon", coordinates: [closed(p.rings[0])] },
      { color: COLORS[p.status] ?? "#f5f5ef" })));
    for (const m of this.chips ?? []) m.remove();
    this.chips = (chips ? list : []).map((p) => {
      const el = document.createElement("button");
      el.className = `pchip ${p.status}`;
      el.style.borderColor = COLORS[p.status] ?? "#999";
      const b = document.createElement("b");
      b.textContent = p.name;
      const sub = document.createElement("span");
      sub.textContent = p.chip;
      el.append(b, sub);
      el.addEventListener("click", (e) => { e.stopPropagation(); onPick?.(p.id); });
      el.dataset.rank = p.status === "herd" ? 0 : (p.size?.area_m2 ? 1 / p.size.area_m2 : 1);
      // at the paddock's north edge, so the name doesn't sit on the cattle
      const top = [centre(p.rings[0])[0], Math.max(...p.rings[0].map((c) => c[1]))];
      return new maplibregl.Marker({ element: el, anchor: "top", offset: [0, 6] }).setLngLat(top).addTo(this.map);
    });
    if (!this.declutterOn) {  // O19: many paddocks: chips that would overlap hide until you zoom in
      this.declutterOn = true;
      this.map.on("moveend", () => this.declutter());
    }
    this.declutter();
  }

  // Show chips herd first, then bigger paddocks first; one that overlaps a shown chip hides (its outline stays).
  declutter() {
    const card = document.getElementById("ranch-brief");  // a name half under the ranch card hides too
    const shown = card && !card.hidden ? [card.getBoundingClientRect()] : [];
    const order = [...(this.chips ?? [])].sort((a, b) => a.getElement().dataset.rank - b.getElement().dataset.rank);
    for (const m of order) {
      const el = m.getElement();
      el.style.visibility = "";
      const r = el.getBoundingClientRect();
      const hit = shown.some((s) => r.left < s.right + 4 && r.right + 4 > s.left && r.top < s.bottom + 4 && r.bottom + 4 > s.top);
      if (hit) el.style.visibility = "hidden";
      else shown.push(r);
    }
  }

  // The fence as it was at an earlier moment, dashed, over today's.
  thenFence(f) {
    this.set("then", f ? f.rings.map((r) => feature({ type: "LineString", coordinates: closed(r) })) : []);
  }

  note(point, text) { // a small label at a point; null removes it
    this.popup?.remove();
    this.popup = point && new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 12 })
      .setLngLat(point).setText(text).addTo(this.map);
  }

  archive(rings) {
    this.set("archive", rings ? [feature({ type: "Polygon", coordinates: rings.map(closed) })] : []);
  }

  set(source, features) { this.map.getSource(source)?.setData(fc(features)); }

  basemap(name) { // "aerial", "osm" or anything else for a plain background
    for (const id of ["aerial", "osm"])
      this.map.setLayoutProperty(id, "visibility", id === name ? "visible" : "none");
  }

  fences(current, next) {
    const polygon = (f) => f ? [feature({ type: "Polygon", coordinates: f.rings.map(closed) })] : [];
    this.set("fence", polygon(current));
    this.set("next", polygon(next));
    const f = current ?? next;
    if (!f) return this.set("zone", []);
    this.set("zone", f.rings.map((r, i) => feature({ type: "LineString", coordinates: loop(oriented(r, i === 0)) })));
    // A band the width of the warning zone, inside the line, at every zoom.
    const lat = f.rings[0][0][1];
    const px = (z) => f.zone_width_m / (78271.517 * Math.cos(lat * Math.PI / 180) / 2 ** z);
    const stops = (k) => ["interpolate", ["exponential", 2], ["zoom"], 8, px(8) * k, 20, px(20) * k];
    if (!this.map.getLayer("zone")) return; // style still loading: the next refresh sets the band
    this.map.setPaintProperty("zone", "line-width", stops(1));
    this.map.setPaintProperty("zone", "line-offset", stops(-0.5));
    if (!this.fitted) this.fit(f.rings[0]);
  }

  fit(points, covered = 0) { // `covered`: pixels hidden at the bottom
    if (!points.length) return;
    const b = points.reduce((box, p) => box.extend(p), new maplibregl.LngLatBounds(points[0], points[0]));
    const room = this.map.getContainer().clientHeight - covered;
    const edge = Math.max(8, Math.min(48, room / 6));
    this.map.fitBounds(b, { padding: { top: edge, left: edge, right: edge, bottom: edge + covered },
      maxZoom: 17, duration: 0 });
    this.fitted = true;
  }

  animals(list, selected) {
    const placed = list.filter((c) => c.lat !== null);
    this.set("animals", placed.map((c) => feature({ type: "Point", coordinates: [c.lon, c.lat] },
      { id: c.id, color: c.color, ring: c.groupColor ?? "#fff" })));
    const s = placed.find((c) => c.id === selected);
    this.set("selected", s ? [feature({ type: "Point", coordinates: [s.lon, s.lat] })] : []);
    if (!this.fitted && placed.length) this.fit(placed.map((c) => [c.lon, c.lat]));
  }

  // A guided move's view from the engine (guide._view), or null.
  guide(view) {
    if (!view) return this.set("guide", []);
    const out = [];
    for (const [, from, to, back] of view.arrows) {
      const color = back ? "#d63b2f" : "#6a1b9a";
      out.push(feature({ type: "LineString", coordinates: [from, to] }, { color, w: back ? 2.5 : 1.5, dash: false }));
      out.push(feature({ type: "Point", coordinates: to }, { color }));
    }
    if (view.line_now) out.push(feature({ type: "LineString", coordinates: view.line_now }, { color: "#6a1b9a", w: 5, dash: false }));
    if (view.line_next) out.push(feature({ type: "LineString", coordinates: view.line_next }, { color: "#6a1b9a", w: 3, dash: true }));
    this.set("guide", out);
  }

  // E4 (sandbox): `truth` from Runner.collar_truth() or null to hide; `reported`: the app's collars, for the gap lines.
  truth(truth, reported = []) {
    if (!truth) { this.set("truth-links", []); this.set("truth", []); return; }
    const seen = new Map(reported.filter((c) => c.lat !== null).map((c) => [String(c.id), [c.lon, c.lat]]));
    const links = [], rings = [];
    for (const [id, t] of Object.entries(truth.collars)) {
      links.push(feature({ type: "LineString", coordinates: [truth.base, t.at] },
        { color: truth.base_off ? "#d63b2f" : "#6b8fb3", w: 1, o: truth.base_off ? 0.5 : 0.25 }));
      const dot = seen.get(id);
      if (dot && Math.hypot((dot[0] - t.at[0]) * 92000, (dot[1] - t.at[1]) * 111000) > 8)
        links.push(feature({ type: "LineString", coordinates: [dot, t.at] }, { color: "#333", w: 1.5, o: 0.7 }));
      const color = !t.on_cow ? "#8d6e63" : t.state === 2 ? "#e0197d" : t.sound ? "#e0a100" : "#222";
      rings.push(feature({ type: "Point", coordinates: t.at }, { color, r: t.sound || t.state === 2 ? 10 : 5 }));
    }
    rings.push(feature({ type: "Point", coordinates: truth.base }, { color: truth.base_off ? "#d63b2f" : "#111", r: 8 }));
    this.set("truth-links", links);
    this.set("truth", rings);
  }

  // Move the map just enough that a point isn't hidden under a sheet `covered` pixels tall.
  reveal(point, covered, zoom) {
    const height = this.map.getContainer().clientHeight, at = this.map.project(point);
    const hidden = at.y > height - covered - 24 || at.y < 90 || at.x < 24 || at.x > this.map.getContainer().clientWidth - 24;
    if (!zoom && !hidden) return;
    this.map.easeTo({ center: point, zoom: Math.max(this.map.getZoom(), zoom ?? 0), offset: [0, -covered / 2] });
  }

  // Pieces break where the engine marks a gap (p[5]: no fix or a long silence before it), so a gap isn't drawn as a walk.
  track(points) {
    const coords = points.map((p) => [p[2], p[1]]), pieces = [];
    points.forEach((p, i) => { if (!pieces.length || p[5]) pieces.push([]); pieces.at(-1).push(coords[i]); });
    const lines = pieces.filter((x) => x.length > 1);  // a lone fix still shows as a dot (Codex #77)
    this.set("track", [...(lines.length ? [feature({ type: "MultiLineString", coordinates: lines })] : []),
      ...coords.map((c) => feature({ type: "Point", coordinates: c }))]);
  }

  heat(data) {
    if (!data || !data.cells.length) return this.set("heat", []);
    const top = Math.max(...data.cells.map((c) => c[2]));
    this.set("heat", data.cells.map(([lat, lon, n]) => feature({ type: "Polygon", coordinates: [[
      [lon, lat], [lon + data.dlon, lat], [lon + data.dlon, lat + data.dlat], [lon, lat + data.dlat], [lon, lat]]] },
      { o: 0.12 + 0.7 * Math.sqrt(n / top) })));
  }

  // Snapping while drawing (#100): a corner within SNAP_PX of another paddock's corner (or the land boundary's) lands
  // on it; else within SNAP_PX of one of their edges, on the edge. So neighbouring paddocks share a fence line with no
  // gap or overlap. `snapTo`: rings [[lon, lat], ...] set by the fence editor.
  snap(lngLat) {
    return snapPoint(lngLat, this.snapTo ?? [], (q) => this.map.project(q));
  }

  // The fence being drawn: draggable corners, small handles between them that add a corner.
  // `separate`: each ring is its own shape (a paddock and a lane), not an outline with keep-outs.
  draft(rings, active, selected, change, moving, separate = false) {
    this.separate = separate;
    this.handles.forEach((m) => m.remove());
    this.handles = [];
    this.redrawDraft(rings);
    if (!rings) return;
    rings.forEach((ring, r) => {
      const handle = (cls, at) => {
        const el = document.createElement("div");
        el.className = cls;
        const m = new maplibregl.Marker({ element: el, draggable: true }).setLngLat(at).addTo(this.map);
        this.handles.push(m);
        return m;
      };
      ring.forEach((p, i) => {
        const chosen = selected && selected[0] === r && selected[1] === i;
        const m = handle(`vertex${chosen ? " sel" : ""}`, p);
        m.on("drag", () => {
          const l = m.getLngLat();
          ring[i] = this.snap([l.lng, l.lat]);
          if (ring[i][0] !== l.lng || ring[i][1] !== l.lat) m.setLngLat(ring[i]);  // show it stuck
          this.redrawDraft(rings);
          moving?.();
        });
        m.on("dragend", () => change([r, i]));
        m.getElement().addEventListener("click", (e) => { e.stopPropagation(); change([r, i]); });
      });
      if (r !== active || ring.length < 3 || ring.length >= 64) return;
      ring.forEach((p, i) => {
        const q = ring[(i + 1) % ring.length];
        const m = handle("vertex mid", [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]);
        const insert = () => {
          const l = m.getLngLat();
          ring.splice(i + 1, 0, this.snap([l.lng, l.lat]));
          change([r, i + 1]);
        };
        m.on("dragend", insert);
        m.getElement().addEventListener("click", (e) => { e.stopPropagation(); insert(); });
      });
    });
  }

  redrawDraft(rings) {
    const out = [];
    if (rings) {
      const whole = rings.filter((r) => r.length >= 3).map(closed);
      if (this.separate) out.push(...whole.map((r) => feature({ type: "Polygon", coordinates: [r] })));
      else if (rings[0].length >= 3) out.push(feature({ type: "Polygon", coordinates: whole }));
      for (const r of rings)
        if (r.length === 2) out.push(feature({ type: "LineString", coordinates: r }));
    }
    this.set("draft", out);
  }
}
