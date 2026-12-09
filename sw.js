// Offline-Unterstützung: immer erst die neueste Version aus dem Netz holen,
// ohne Netz (z. B. im Gym) die gespeicherte Version anzeigen.
const C = 'unbreakable-v2';
const CORE = ['./', './index.html', './manifest.webmanifest', './apple-touch-icon.png', './icon-192.png', './icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.addAll(CORE)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== C).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
const put = (req, res) => { if (res && res.ok) { const cp = res.clone(); caches.open(C).then(c => c.put(req, cp)); } return res; };
self.addEventListener('fetch', e => {
  const r = e.request; if (r.method !== 'GET') return;
  const u = new URL(r.url);
  if (u.origin === location.origin) {
    e.respondWith((async () => {
      const net = fetch(r, {cache: r.mode === 'navigate' ? 'no-store' : 'no-cache'}).then(res => put(r, res));
      try { return await Promise.race([net, new Promise((_, rej) => setTimeout(rej, 8000))]); }
      catch (err) {
        const m = await caches.match(r, {ignoreSearch: true}) || (r.mode === 'navigate' ? await caches.match('./index.html') : null);
        return m || net;
      }
    })());
    return;
  }
  if (u.hostname === 'unpkg.com') e.respondWith(caches.match(r).then(m => m || fetch(r).then(res => put(r, res))));
});
