// Comic Shelf service worker: app shell + vendored pdf.js cached for offline use.
// Comics themselves live in IndexedDB and are never fetched over the network.
const VERSION = 'cr-v86';
const CORE = ['./', './index.html', './manifest.webmanifest', './vendor/pdf.min.mjs', './vendor/pdf.worker.min.mjs',
  './icons/apple-touch-icon.png', './icons/icon-192.png', './icons/icon-512.png', './icons/icon.svg', './icons/favicon-32.png', './icons/favicon-16.png', './icons/icon-maskable-512.png',
  './fonts/Bangers.woff2', './fonts/Bungee.woff2', './fonts/LuckiestGuy.woff2', './fonts/BlackOpsOne.woff2', './fonts/Creepster.woff2', './fonts/CinzelDecorative.woff2', './fonts/Orbitron.woff2', './fonts/PermanentMarker.woff2', './upscale-worker.js'];
self.addEventListener('install', e => { e.waitUntil(caches.open(VERSION).then(c => c.addAll(CORE)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('cr-') && k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const req = e.request; if (req.method !== 'GET') return;
  const url = new URL(req.url);
  // never touch Google sign-in / Picker / Drive API traffic (or anything else cross-origin): straight to the network, never cached
  if (url.origin !== location.origin || /(^|\.)(google|googleapis|gstatic|googleusercontent)\.com$/.test(url.hostname)) return;
  if (req.mode === 'navigate' || url.pathname.endsWith('/index.html') || url.pathname.endsWith('/')) {
    // v56: cache-first for the page (instant launch, no network wait); refresh the saved copy in the background.
    // A new sw.js still takes over via skipWaiting + controllerchange reload, so updates arrive the same session.
    const net = fetch(req, {cache:'no-store'}).then(r => { if (r.ok) { const cp = r.clone(); caches.open(VERSION).then(c => c.put('./index.html', cp)); } return r; });
    e.waitUntil(net.catch(() => {}));
    e.respondWith(caches.match('./index.html', { ignoreSearch: true }).then(hit => hit || net));
    return;
  }
  // AI upscale model + onnxruntime-web live in a durable cache so a later app-shell
  // bump does not force another 24 MB download. Filled on first request (when AI is enabled).
  const isUpscale = /\/vendor\/(ort|upscale)\//.test(url.pathname) || url.pathname.endsWith('/upscale-worker.js');
  const cacheName = isUpscale ? 'upscale-assets-v1' : VERSION;
  // cache-first for vendored assets (pdf.js, font, cmaps, icons, upscale), filled on demand
  e.respondWith(caches.match(req, { ignoreSearch: true }).then(hit => hit || fetch(req).then(r => {
    if (r.ok && r.type === 'basic') { const cp = r.clone(); caches.open(cacheName).then(c => c.put(req, cp)); } return r; })));
});
