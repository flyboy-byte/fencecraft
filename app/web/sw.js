// Keeps the app itself opening with a poor connection. Ranch data is not cached here: the app keeps its own last
// snapshot and always labels it with its age (A3), so an old map can't pass for a live one.
const CACHE = "pasture-115";
const SHELL = ["./", "app.css", "app.js", "sandbox-settings.js", "ui.js", "map.js", "fence.js", "marks.js", "move.js", "playback.js", "views.js", "chart.js", "report.js", "paddock.js", "snap.js",
  "planner.js", "setup.js", "vendor/maplibre-gl.js", "vendor/maplibre-gl.css", "vendor/inter-var.woff2", "manifest.webmanifest", "icon.svg", "icon-192.png", "icon-512.png"];
const SHELL_URLS = new Set(SHELL.map((path) => new URL(path, self.registration.scope).href));

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  url.search = "";
  const sandboxPage = e.request.mode === "navigate" && url.pathname === "/mine";
  if (!sandboxPage && !SHELL_URLS.has(url.href)) return;
  const shellUrl = sandboxPage ? self.registration.scope : url.href;
  e.respondWith(fetch(e.request).catch(async () => {
    const cache = await caches.open(CACHE);
    return (await cache.match(shellUrl)) ?? Response.error();
  }));
});

// Phone alerts by web push (#141): the engine encrypts each alert for this phone; show it, and open the app on a tap.
self.addEventListener("push", (e) => {
  let m = {};
  try { m = e.data?.json() ?? {}; } catch { m = { body: e.data?.text() ?? "" }; }
  e.waitUntil(self.registration.showNotification(m.title || "Fencecraft", {
    body: m.body || "", tag: m.tag || "fencecraft", renotify: true, icon: "icon-192.png", badge: "icon-192.png",
    data: { url: m.url || "./" },
  }));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const target = new URL(e.notification.data?.url || "./", self.registration.scope).href;
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((wins) => {
    const open = wins.find((w) => w.url.startsWith(self.registration.scope));
    if (open) { open.focus(); return open.navigate ? open.navigate(target) : undefined; }
    return self.clients.openWindow(target);
  }));
});
