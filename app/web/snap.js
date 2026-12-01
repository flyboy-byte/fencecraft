// Snapping while drawing a paddock (#100): no imports, so node can test it (tests/web/snap.test.mjs).
// Snap a [lon, lat] to the nearest corner within px pixels, else the nearest edge within 0.8 px; `project` gives
// screen {x, y}. Pure, so it can be tested without a map .
export function snapPoint(lngLat, rings, project, px = 14) {
  const at = project(lngLat);
  const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  let best = null, bestD = px;
  for (const ring of rings) for (const q of ring) {
    const d = dist(project(q), at);
    if (d < bestD) { bestD = d; best = q; }
  }
  if (best) return [best[0], best[1]];
  bestD = px * 0.8;
  for (const ring of rings) ring.forEach((a, i) => {
    const b = ring[(i + 1) % ring.length], pa = project(a), pb = project(b);
    const dx = pb.x - pa.x, dy = pb.y - pa.y, len2 = dx * dx + dy * dy;
    if (!len2) return;
    const t = Math.max(0, Math.min(1, ((at.x - pa.x) * dx + (at.y - pa.y) * dy) / len2));
    const d = Math.hypot(at.x - (pa.x + t * dx), at.y - (pa.y + t * dy));
    if (d < bestD) { bestD = d; best = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]; }
  });
  return best ?? lngLat;
}
