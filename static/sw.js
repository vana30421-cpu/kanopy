// Fornave: offline shell for kanopy (pages open without internet, data loads when the connection returns)
const CACHE = 'kanopy-shell-v1';
const ASSETS = ['/', '/style.css', '/utils.js', '/manifest.webmanifest', '/vendor/marked.min.js', '/vendor/purify.min.js', '/vendor/Sortable.min.js', '/icons/favicon.svg'];
self.addEventListener('install', (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).catch(() => {}).then(() => self.skipWaiting())); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', (e) => {
	const u = new URL(e.request.url);
	if (e.request.method !== 'GET' || u.origin !== location.origin) return;
	if (u.pathname.startsWith('/api/') || u.pathname.startsWith('/mcp')) return;
	e.respondWith(fetch(e.request).then((res) => { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); return res; }).catch(() => caches.match(e.request).then((r) => r || caches.match('/'))));
});
