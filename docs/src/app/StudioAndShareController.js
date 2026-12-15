/**
 * Self-Serve Store Studio, Offline PWA Store Pack, QR Poster Share & Colab SSE Worker Controller.
 */

import { renderStorePosterCanvas } from '../ui/QrPoster.js';
import {
  BLUEPRINT_PRESETS,
  buildOnboardCommand,
  formatWaypointsText,
  parseWaypointsText,
  slugifySceneId,
  validateBlueprintWithGateway,
} from '../ui/BlueprintStudio.js';

export async function copyTextToClipboard(text) {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fallback below
  }
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.select();
  document.execCommand('copy');
  ta.remove();
  return true;
}

export class StudioAndShareController {
  constructor({
    store,
    i18n,
    themeManager,
    offlinePwa,
    resolveAssetUrl,
    buildCurrentDeepLink,
    onSyncWorkerBadge,
    onRenderManifest,
    onShowToast,
  }) {
    this.store = store;
    this.i18n = i18n;
    this.themeManager = themeManager;
    this.offlinePwa = offlinePwa;
    this.resolveAssetUrl = resolveAssetUrl;
    this.buildCurrentDeepLink = buildCurrentDeepLink;
    this.onSyncWorkerBadge = onSyncWorkerBadge;
    this.onRenderManifest = onRenderManifest;
    this.onShowToast = onShowToast;
  }

  syncOfflineUi() {
    const netBadge = document.getElementById('pwa-net-badge');
    const statusEl = document.getElementById('pwa-store-status');
    const cacheBtn = document.getElementById('btn-cache-store');
    const clearBtn = document.getElementById('btn-clear-store');
    const mobCacheBtn = document.getElementById('btn-mobile-cache');
    const sid = this.store.state.activeManifest?.scene_id;
    const meta = this.offlinePwa.getStoreMeta(sid);

    if (netBadge) {
      netBadge.textContent = this.i18n.t(this.offlinePwa.isOffline ? 'pwa.netOffline' : 'pwa.netOnline');
      netBadge.classList.toggle('status-offline-pill', this.offlinePwa.isOffline);
      netBadge.classList.toggle('status-online-pill', !this.offlinePwa.isOffline);
    }
    if (this.store.state.cachingInProgress) return;
    if (meta) {
      const kb = (meta.bytes / 1024).toFixed(0);
      if (statusEl) statusEl.textContent = this.i18n.t('pwa.cached', { kb, files: meta.fileCount });
      if (cacheBtn) cacheBtn.textContent = this.i18n.t('pwa.cachedBtn');
      if (mobCacheBtn) {
        mobCacheBtn.textContent = `${kb} KB ✓`;
        mobCacheBtn.classList.add('active');
      }
      if (clearBtn) clearBtn.disabled = false;
    } else {
      if (statusEl) statusEl.textContent = this.i18n.t('pwa.notCached');
      if (cacheBtn) cacheBtn.textContent = this.i18n.t('pwa.cacheBtn');
      if (mobCacheBtn) {
        mobCacheBtn.textContent = this.i18n.t('pwa.cacheBtn');
        mobCacheBtn.classList.remove('active');
      }
      if (clearBtn) clearBtn.disabled = true;
    }
  }

  async cacheCurrentStore() {
    const manifest = this.store.state.activeManifest;
    if (!manifest || this.store.state.cachingInProgress) return null;
    this.store.set({ cachingInProgress: true });
    const statusEl = document.getElementById('pwa-store-status');
    const cacheBtn = document.getElementById('btn-cache-store');
    if (cacheBtn) cacheBtn.disabled = true;
    try {
      const meta = await this.offlinePwa.cacheStorePack(
        manifest,
        this.resolveAssetUrl,
        ['low', 'mid'],
        (done, total) => {
          if (statusEl) statusEl.textContent = this.i18n.t('pwa.caching', { done, total });
        },
      );
      const kb = (meta.bytes / 1024).toFixed(0);
      const loc = this.i18n.localizeStoreMeta(manifest);
      this.onShowToast(this.i18n.t('pwa.cachedToast', { name: loc.storeName, kb }));
      return meta;
    } catch (err) {
      this.onShowToast(`Offline cache error: ${err.message}`);
      return null;
    } finally {
      this.store.set({ cachingInProgress: false });
      if (cacheBtn) cacheBtn.disabled = false;
      this.syncOfflineUi();
    }
  }

  async clearCurrentStore() {
    const sid = this.store.state.activeManifest?.scene_id;
    if (!sid) return;
    await this.offlinePwa.clearStorePack(sid);
    this.onShowToast(this.i18n.t('pwa.clearedToast'));
  }

  openShareModal() {
    const manifest = this.store.state.activeManifest;
    if (!manifest) return;
    const link = this.buildCurrentDeepLink();
    const input = document.getElementById('share-deeplink-input');
    if (input) input.value = link;

    const loc = this.i18n.localizeStoreMeta(manifest);
    const canvas = document.getElementById('qr-poster-canvas');
    renderStorePosterCanvas(canvas, {
      url: link,
      storeName: loc.storeName,
      floorTag: loc.floorTag,
      pickupCode: this.i18n.t('panel.pickupTag', { code: loc.pickupCode }),
      hygieneLabel: `${loc.grade} · ${loc.score}`,
      subtitle: this.i18n.t('share.subtitle'),
      hint: this.i18n.t('share.posterHint'),
      isLight: this.themeManager.isLight,
    });
    document.getElementById('share-modal')?.classList.remove('hidden');
  }

  setModalTab(tab) {
    const next = tab === 'worker' ? 'worker' : 'studio';
    this.store.set({ studioTab: next });
    document.querySelectorAll('#modal-tab-buttons .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.modalTab === next);
    });
    document.getElementById('modal-tab-studio')?.classList.toggle('hidden', next !== 'studio');
    document.getElementById('modal-tab-worker')?.classList.toggle('hidden', next !== 'worker');
  }

  collectStudioBlueprint() {
    const arch = this.store.state.studioArchetype;
    const preset = BLUEPRINT_PRESETS[arch] || BLUEPRINT_PRESETS.urban_village_street;
    const name = (document.getElementById('bp-store-name')?.value || '').trim();
    const signage = (document.getElementById('bp-signage')?.value || '').trim();
    const floor = (document.getElementById('bp-floor')?.value || '').trim();
    const pickup = (document.getElementById('bp-pickup')?.value || '').trim();
    const color = (document.getElementById('bp-color')?.value || preset.primary_color).trim();
    const waypoints = parseWaypointsText(document.getElementById('bp-waypoints')?.value || '');
    return {
      scene_id: slugifySceneId(name || signage || preset.scene_id),
      store_name: name || preset.store_name,
      store_name_zh: name || preset.store_name_zh,
      signage_text: signage || name || preset.signage_text,
      archetype: arch,
      primary_color: color,
      accent_color: preset.accent_color,
      floor_tag: floor || preset.floor_tag,
      pickup_window_code: pickup || preset.pickup_window_code,
      waypoints,
      audit_items: preset.audit_items,
    };
  }

  syncStudioCommand() {
    const bp = this.collectStudioBlueprint();
    const cmdEl = document.getElementById('bp-onboard-cmd');
    if (cmdEl) cmdEl.value = buildOnboardCommand(bp, this.store.state.studioVideoName);
    const hexEl = document.getElementById('bp-color-hex');
    if (hexEl) hexEl.textContent = bp.primary_color;
  }

  loadStudioPreset(archetype) {
    const key = BLUEPRINT_PRESETS[archetype] ? archetype : 'urban_village_street';
    this.store.set({ studioArchetype: key });
    const p = BLUEPRINT_PRESETS[key];
    document.querySelectorAll('#studio-preset-buttons .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.archetype === key);
    });
    const setVal = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.value = val;
    };
    setVal('bp-store-name', p.store_name_zh);
    setVal('bp-signage', p.signage_text);
    setVal('bp-floor', p.floor_tag);
    setVal('bp-pickup', p.pickup_window_code);
    setVal('bp-color', p.primary_color);
    setVal('bp-waypoints', formatWaypointsText(p.waypoints));
    this.syncStudioCommand();
    const resEl = document.getElementById('bp-validate-result');
    if (resEl) {
      resEl.className = 'studio-validate-box muted tiny';
      resEl.textContent = '';
    }
  }

  async validateStudioBlueprint() {
    const bp = this.collectStudioBlueprint();
    const res = await validateBlueprintWithGateway(bp, this.store.state.studioVideoName);
    const box = document.getElementById('bp-validate-result');
    const cmdEl = document.getElementById('bp-onboard-cmd');
    if (res.recommended_command && cmdEl) cmdEl.value = res.recommended_command;
    if (!box) return res;
    if (res.valid) {
      box.className = 'studio-validate-box valid tiny';
      const low = res.estimated_lod?.low_kb ?? 320;
      const sav = res.estimated_lod?.low_savings_pct ?? 78;
      const src = res.source === 'go-gateway' ? 'Go Gateway' : 'Local';
      box.textContent = (res.collisions_detected || 0) === 0
        ? this.i18n.t('studio.validOk', { src, low, sav })
        : this.i18n.t('studio.validWarn', { col: res.collisions_detected, low });
    } else {
      box.className = 'studio-validate-box invalid tiny';
      box.textContent = this.i18n.t('studio.validErr', { errs: (res.errors || []).join('; ') });
    }
    return res;
  }

  exportBlueprintJson() {
    const bp = this.collectStudioBlueprint();
    const blob = new Blob([JSON.stringify(bp, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `blueprint_${bp.scene_id}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
    this.onShowToast(this.i18n.t('studio.exportedJson'));
  }

  async probeWorker(url, silent = false) {
    const clean = url.trim().replace(/\/$/, '');
    const probeEl = document.getElementById('worker-probe-result');
    try {
      const resp = await fetch(`${clean}/health`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const device = data.hardware?.device_name || data.service || 'Colab GPU';
      this.store.setWorkerConnection({ url: clean, live: true, device });
      this.onSyncWorkerBadge();
      if (!silent && probeEl) probeEl.textContent = this.i18n.t('modal.connected', { device });
      return true;
    } catch (err) {
      this.store.setWorkerConnection({ url: this.store.state.workerUrl, live: false, device: '' });
      this.onSyncWorkerBadge();
      if (!silent && probeEl) probeEl.textContent = this.i18n.t('modal.unreachable', { msg: err.message });
      return false;
    }
  }

  async runLiveGeneration(prompt) {
    if (!prompt.trim()) return;
    const { workerLive, workerUrl, activeLod } = this.store.state;
    if (!workerLive || !workerUrl) {
      this.onShowToast(this.i18n.t('toast.workerOffline'));
      this.setModalTab('worker');
      document.getElementById('worker-modal')?.classList.remove('hidden');
      return;
    }
    const wrap = document.getElementById('sse-progress-wrap');
    const badge = document.getElementById('sse-phase-badge');
    const msgEl = document.getElementById('sse-message');
    const fill = document.getElementById('sse-progress-fill');
    wrap?.classList.remove('hidden');

    try {
      const resp = await fetch(`${workerUrl}/api/v1/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
        body: JSON.stringify({ prompt }),
      });
      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';
        for (const line of lines) {
          if (!line.startsWith('data:')) continue;
          const ev = JSON.parse(line.slice(5).trim());
          badge.textContent = ev.phase.toUpperCase();
          msgEl.textContent = ev.message;
          fill.style.width = `${Math.round(ev.progress * 100)}%`;
          if (ev.phase === 'ready' && ev.scene) {
            this.store.state.catalog.unshift({
              scene_id: ev.scene.scene_id,
              scene_type: 'synthetic_store',
              title: ev.scene.title,
              prompt: ev.scene.prompt,
              lighting: ev.scene.lighting,
            });
            await this.onRenderManifest(ev.scene, activeLod);
            this.onShowToast(this.i18n.t('toast.reconstructed', { title: ev.scene.title }));
          }
        }
      }
    } catch (err) {
      this.onShowToast(this.i18n.t('toast.streamError', { msg: err.message }));
    }
  }
}
