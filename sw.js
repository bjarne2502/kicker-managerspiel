// Service Worker: Seite sofort aus dem Speicher zeigen, im Hintergrund nach neuen Daten schauen,
// ohne Netz die zuletzt geladene Fassung anzeigen (auch die zuletzt angesehenen Bundesliga-Daten).
const CACHE = 'managerspiel-v1';
const PAGE = new URL('./', self.location).href;
const CORE = [PAGE, 'manifest.webmanifest', 'icon-192.png', 'apple-touch-icon.png', 'favicon-64.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => Promise.all(CORE.map(u => c.add(new Request(u, {cache: 'reload'})).catch(() => {})))).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

// Stand der Seite vergleichen: ETag/Last-Modified von GitHub Pages, sonst der Inhalt selbst
async function sameVersion(a, b) {
  const tag = r => r.headers.get('etag') || r.headers.get('last-modified');
  if (tag(a) && tag(b)) return tag(a) === tag(b);
  return (await a.clone().text()) === (await b.clone().text());
}

async function refreshPage(notify) {
  const cache = await caches.open(CACHE);
  const old = await cache.match(PAGE);
  const fresh = await fetch(PAGE, {cache: 'no-store'});
  if (!fresh.ok) return fresh;
  await cache.put(PAGE, fresh.clone());
  if (notify && old && !(await sameVersion(old, fresh))) {
    for (const c of await self.clients.matchAll({type: 'window'})) c.postMessage({type: 'neu'});
  }
  return fresh;
}

self.addEventListener('message', e => {
  if (e.data?.type === 'pruefen') e.waitUntil(refreshPage(true).catch(() => {}));
});

self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET') return;

  // Die Seite selbst: sofort aus dem Speicher, parallel neu laden und bei Änderung Bescheid geben
  if (req.mode === 'navigate' && url.origin === self.location.origin) {
    e.respondWith((async () => {
      const cached = await caches.match(PAGE);
      const net = refreshPage(!!cached);
      if (cached) { e.waitUntil(net.catch(() => {})); return cached; }
      try { return await net; } catch (err) { return new Response('Keine Verbindung – bitte später noch einmal öffnen.', {status: 503, headers: {'content-type': 'text/plain; charset=utf-8'}}); }
    })());
    return;
  }

  // Echte Bundesliga: erst Netz, ohne Netz die zuletzt geladenen Daten
  if (url.hostname === 'api.openligadb.de') {
    e.respondWith(fetch(req).then(r => { if (r.ok) { const c = r.clone(); caches.open(CACHE).then(x => x.put(req, c)); } return r; })
      .catch(() => caches.match(req).then(r => r || Promise.reject(new Error('offline')))));
    return;
  }

  // Schriften, Symbole, Wappen: einmal laden, dann aus dem Speicher
  if (url.origin === self.location.origin || url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(r => {
      if (r.ok || r.type === 'opaque') { const c = r.clone(); caches.open(CACHE).then(x => x.put(req, c)); }
      return r;
    })));
  }
});
