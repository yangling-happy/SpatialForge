/**
 * SpatialForge Offline-First PWA & Per-Store Cache Manager.
 *
 * Registers `./sw.js` and caches complete offline store packs (scene.json + LOW/MID `.glb`
 * + reference frames + HDRI probe) inside Cache Storage so riders can reopen stores in zero-signal
 * B1/B2 underground basements.
 */

const STORE_PACK_CACHE = 'spatialforge-offline-stores-v1';
const META_STORAGE_KEY = 'spatialforge_offline_packs_v1';

const HDRI_BY_LIGHTING = {
  zen_daylight: './env/studio_small_08_1k.hdr',
  studio: './env/brown_photostudio_02_1k.hdr',
  mars_orbit: './env/industrial_workshop_foundry_1k.hdr',
  cyberpunk: './env/industrial_workshop_foundry_1k.hdr',
};

function readMetaMap() {
  try {
    return JSON.parse(localStorage.getItem(META_STORAGE_KEY) || '{}');
  } catch {
    return {};
  }
}

function writeMetaMap(map) {
  try {
    localStorage.setItem(META_STORAGE_KEY, JSON.stringify(map));
  } catch {
    // Ignore quota warnings
  }
}

export class OfflinePwaManager {
  constructor(onStatusChange = () => {}) {
    this.onStatusChange = onStatusChange;
    this.swReady = false;
    this.isOffline = typeof navigator !== 'undefined' ? !navigator.onLine : false;

    if (typeof window !== 'undefined') {
      window.addEventListener('online', () => {
        this.isOffline = false;
        this.onStatusChange();
      });
      window.addEventListener('offline', () => {
        this.isOffline = true;
        this.onStatusChange();
      });
    }
  }

  async registerServiceWorker() {
    if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return false;
    try {
      const reg = await navigator.serviceWorker.register('./sw.js', { scope: './' });
      this.swReady = Boolean(reg);
      await navigator.serviceWorker.ready;
      this.swReady = true;
      this.onStatusChange();
      return true;
    } catch {
      return false;
    }
  }

  getStoreMeta(sceneId) {
    if (!sceneId) return null;
    const map = readMetaMap();
    return map[sceneId] || null;
  }

  getAllCachedSummary() {
    const map = readMetaMap();
    const entries = Object.values(map);
    const totalBytes = entries.reduce((acc, item) => acc + (item.bytes || 0), 0);
    return {
      storeCount: entries.length,
      totalBytes,
    };
  }

  collectStoreUrls(manifest, resolveAssetUrl, tiers = ['low', 'mid']) {
    const urls = new Set();
    urls.add('./scenes/catalog.json');
    urls.add(`./scenes/${manifest.scene_id}/scene.json`);

    const hdrUrl = HDRI_BY_LIGHTING[manifest.lighting] || HDRI_BY_LIGHTING.studio;
    if (hdrUrl) urls.add(hdrUrl);

    for (const obj of manifest.objects || []) {
      for (const tier of tiers) {
        const asset = obj.lods?.[tier];
        if (asset?.url) urls.add(resolveAssetUrl(asset.url));
      }
    }
    for (const kf of manifest.source_keyframes || []) {
      if (kf.image_url) urls.add(resolveAssetUrl(kf.image_url));
    }
    return Array.from(urls);
  }

  async cacheStorePack(manifest, resolveAssetUrl, tiers = ['low', 'mid'], onProgress = () => {}) {
    if (!manifest || typeof caches === 'undefined') {
      throw new Error('Cache Storage unavailable');
    }
    const urls = this.collectStoreUrls(manifest, resolveAssetUrl, tiers);
    const cache = await caches.open(STORE_PACK_CACHE);
    let totalBytes = 0;
    let cachedCount = 0;

    for (let i = 0; i < urls.length; i++) {
      const u = urls[i];
      const resp = await fetch(u, { cache: 'no-cache' });
      if (!resp.ok) throw new Error(`HTTP ${resp.status} for ${u}`);
      const buf = await resp.clone().arrayBuffer();
      totalBytes += buf.byteLength;
      await cache.put(u, resp);
      cachedCount++;
      onProgress(cachedCount, urls.length, totalBytes);
    }

    const meta = {
      sceneId: manifest.scene_id,
      tiers,
      urls,
      fileCount: cachedCount,
      bytes: totalBytes,
      cachedAt: new Date().toISOString(),
    };
    const map = readMetaMap();
    map[manifest.scene_id] = meta;
    writeMetaMap(map);
    this.onStatusChange();
    return meta;
  }

  async clearStorePack(sceneId) {
    if (!sceneId || typeof caches === 'undefined') return;
    const map = readMetaMap();
    const entry = map[sceneId];
    if (entry?.urls?.length) {
      const cache = await caches.open(STORE_PACK_CACHE);
      await Promise.all(
        entry.urls
          .filter((u) => !u.endsWith('catalog.json') && !u.endsWith('.hdr'))
          .map((u) => cache.delete(u, { ignoreSearch: true })),
      );
    }
    delete map[sceneId];
    writeMetaMap(map);
    this.onStatusChange();
  }
}
