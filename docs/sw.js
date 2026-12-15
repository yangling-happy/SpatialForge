/* SpatialForge Offline-First Service Worker (Local Go Gateway & GitHub Pages compatible) */

const APP_SHELL_CACHE = 'spatialforge-shell-v7';
const STORE_PACK_CACHE = 'spatialforge-offline-stores-v1';
const RUNTIME_CACHE = 'spatialforge-runtime-v7';

const APP_SHELL_URLS = [
  './',
  './index.html',
  './styles.css',
  './manifest.webmanifest',
  './icon.svg',
  './scenes/catalog.json',
  './src/main.js',
  './src/app/DeepLink.js',
  './src/app/AppStore.js',
  './src/app/RiderController.js',
  './src/app/SceneCoordinator.js',
  './src/app/InspectorView.js',
  './src/app/StudioAndShareController.js',
  './src/ui/i18n.js',
  './src/ui/locales/zh-CN.js',
  './src/ui/locales/en.js',
  './src/ui/locales/ja.js',
  './src/ui/ThemeManager.js',
  './src/ui/OfflinePwa.js',
  './src/ui/QrPoster.js',
  './src/ui/BlueprintStudio.js',
  './src/engine/RendererCore.js',
  './src/engine/EnvironmentRig.js',
  './src/engine/MaterialEnhancer.js',
  './src/engine/SceneArchitecture.js',
  './src/engine/CameraSequencer.js',
  './src/engine/LruCache.js',
  './src/engine/SpatialFocus.js',
  './src/engine/StoreOverlayEngine.js',
  './src/engine/AmbientEffectsEngine.js',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(APP_SHELL_CACHE).then(async (cache) => {
      await Promise.allSettled(
        APP_SHELL_URLS.map(async (relUrl) => {
          try {
            const req = new Request(relUrl, { cache: 'reload' });
            const res = await fetch(req);
            if (res && res.ok) await cache.put(relUrl, res.clone());
          } catch {
            // Skip unreachable entries during install
          }
        }),
      );
    }).then(() => self.skipWaiting()),
  );
});

self.addEventListener('activate', (event) => {
  const keep = new Set([APP_SHELL_CACHE, STORE_PACK_CACHE, RUNTIME_CACHE]);
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(names.filter((n) => !keep.has(n)).map((n) => caches.delete(n))))
      .then(() => self.clients.claim()),
  );
});

async function matchAcrossCaches(request) {
  const exact = await caches.match(request);
  if (exact) return exact;
  return caches.match(request, { ignoreSearch: true });
}

function isImmutableAsset(url) {
  const path = url.pathname.toLowerCase();
  if (path.endsWith('.glb') || path.endsWith('.hdr') || path.endsWith('.wasm') || path.endsWith('.png') || path.endsWith('.jpg') || path.endsWith('.webp')) {
    return true;
  }
  return (
    url.hostname === 'cdn.jsdelivr.net' ||
    url.hostname === 'unpkg.com' ||
    url.hostname === 'www.gstatic.com'
  );
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return;
  if (url.pathname.startsWith('/api/v1/generate') || url.pathname === '/health' || url.pathname === '/healthz') {
    return;
  }

  // SPA navigation requests (including deep links like ?scene=...&mode=rider&lod=low)
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(APP_SHELL_CACHE).then((c) => c.put('./index.html', copy));
          }
          return res;
        })
        .catch(async () => {
          const cached = await caches.match('./index.html', { ignoreSearch: true });
          return cached || Response.error();
        }),
    );
    return;
  }

  // Immutable 3D assets, HDRIs, and Three.js/Draco CDN modules: Cache-first with background fill
  if (isImmutableAsset(url)) {
    event.respondWith(
      matchAcrossCaches(request).then((cached) => {
        if (cached) return cached;
        return fetch(request).then((res) => {
          if (res && (res.ok || res.type === 'opaque')) {
            const copy = res.clone();
            caches.open(RUNTIME_CACHE).then((c) => c.put(request, copy));
          }
          return res;
        });
      }),
    );
    return;
  }

  // Same-origin JS / CSS / JSON manifests: Network-first, falling back to cached store packs / shell offline
  if (url.origin === self.location.origin) {
    event.respondWith(
      fetch(request)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(APP_SHELL_CACHE).then((c) => c.put(request, copy));
          }
          return res;
        })
        .catch(async () => {
          const cached = await matchAcrossCaches(request);
          return cached || Response.error();
        }),
    );
  }
});
