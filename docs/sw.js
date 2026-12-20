// Newest version first, saved copy when offline. Only touches its own cache: other apps share this web address.
const C = "trading-ai-v1", FILES = ["index.html", "base.css", "command.js", "meta.json", "runs.json", "manifest.json", "icon-192.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(C).then(c => c.addAll(FILES))); self.skipWaiting(); });
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x.startsWith("trading-ai-") && x != C).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url), name = u.pathname.slice(new URL(self.registration.scope).pathname.length) || "index.html";
  if (e.request.method != "GET" || u.origin != location.origin || !FILES.includes(name)) return;
  e.respondWith(fetch(e.request, { cache: "no-cache" }).then(r => { if (r.ok) { const k = r.clone(); caches.open(C).then(c => c.put(name, k)); } return r; }).catch(() => caches.open(C).then(c => c.match(name)).then(r => r || Response.error())));
});
