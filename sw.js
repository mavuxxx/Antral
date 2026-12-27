// Antral service worker — кеширует одностраничное приложение для офлайна и установки (PWA)
const C = 'antal-v1';
const A = 'Antral v0.1.2.1-beta.html';

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(C).then((c) => c.add(A)));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((ks) =>
      Promise.all(ks.filter((k) => k !== C).map((k) => caches.delete(k)))
    )
  );
});

self.addEventListener('fetch', (e) => {
  e.respondWith(
    caches.match(e.request).then((r) => r || fetch(e.request))
  );
});
