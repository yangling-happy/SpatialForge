/**
 * SpatialForge WebGL2 Thin Assembly & Bootstrap Layer (< 250 lines).
 *
 * Composes independent modules: `AppStore`, `SceneCoordinator`, `RiderController`,
 * `InspectorView`, and `StudioAndShareController`.
 */

import { RendererCore } from './engine/RendererCore.js?v=ux6';
import { ThemeManager } from './ui/ThemeManager.js';
import { I18nManager } from './ui/i18n.js';
import { OfflinePwaManager } from './ui/OfflinePwa.js';
import { AppStore } from './app/AppStore.js';
import { buildDeepLinkUrl } from './app/DeepLink.js';
import { InspectorView } from './app/InspectorView.js';
import { RiderController } from './app/RiderController.js';
import { SceneCoordinator } from './app/SceneCoordinator.js';
import { StudioAndShareController, copyTextToClipboard } from './app/StudioAndShareController.js';

const i18n = new I18nManager();
const store = new AppStore({ search: window.location.search });
const state = store.state;

const resolveAssetUrl = (url) => {
  if (url.startsWith('http://') || url.startsWith('https://')) return url;
  if (state.workerLive && state.workerUrl && url.startsWith('/assets')) {
    return `${state.workerUrl.replace(/\/$/, '')}${url}`;
  }
  return `./${url.replace(/^\//, '')}`;
};

const buildCurrentDeepLink = () =>
  buildDeepLinkUrl(window.location.href, {
    sceneId: state.activeManifest?.scene_id || '',
    mode: state.activePersona,
    lod: state.activeLod,
    lang: i18n.lang,
    device: state.deviceMode,
    step: state.activeWaypointStep,
  });

const syncDeepLinkQuery = () => {
  if (!state.activeManifest?.scene_id) return;
  try {
    window.history.replaceState(null, '', buildCurrentDeepLink());
  } catch {
    // Ignore history API restrictions in sandboxed iframes
  }
};

let studio = null;
let coordinator = null;

const offlinePwa = new OfflinePwaManager(() => studio?.syncOfflineUi());
const themeManager = new ThemeManager((isLight) => {
  inspector.syncThemeButtonLabels(isLight);
  if (state.activeManifest) engine.applyEnvironment(state.activeManifest.lighting, isLight);
});

const engine = new RendererCore(
  document.getElementById('viewport'),
  (objectId) => {
    if (state.activeManifest?.scene_type === 'real_video_portal') return;
    const obj = state.activeManifest?.objects.find((o) => o.id === objectId);
    if (obj) inspector.selectAndFocusObject(obj);
  },
  (fps) => {
    const el = document.getElementById('fps-counter');
    if (el) el.textContent = `${fps} FPS`;
  },
);
engine.isLightTheme = themeManager.isLight;

const inspector = new InspectorView({ store, engine, i18n, resolveAssetUrl });
const rider = new RiderController({
  store,
  engine,
  i18n,
  onRenderLists: (manifest) => {
    inspector.renderWaypointList(manifest);
    inspector.renderMobileItems(manifest);
  },
  onSyncDeepLink: syncDeepLinkQuery,
  onShowToast: (msg) => inspector.showToast(msg),
});

studio = new StudioAndShareController({
  store,
  i18n,
  themeManager,
  offlinePwa,
  resolveAssetUrl,
  buildCurrentDeepLink,
  onSyncWorkerBadge: () => inspector.syncWorkerBadge(),
  onRenderManifest: (manifest, lod) => coordinator.renderManifest(manifest, lod),
  onShowToast: (msg) => inspector.showToast(msg),
});

coordinator = new SceneCoordinator({
  store,
  engine,
  i18n,
  themeManager,
  offlinePwa,
  inspector,
  rider,
  studio,
  resolveAssetUrl,
  syncDeepLinkQuery,
});

inspector.bindHandlers({
  onSelectScene: (sceneId) => coordinator.loadSceneById(sceneId),
  onFocusWaypoint: (wp, speak) => rider.focusWaypoint(wp, speak),
  onToggleStepArrived: (sid, step) => rider.toggleStepArrived(sid, step),
  onStopWalkthrough: () => rider.stopWalkthrough(),
  onUpdateWalkBanner: (payload) => rider.updateWalkBanner(payload),
  onUpdateWalkButtonLabel: () => rider.updateWalkButtonLabel(),
  onUpdateRiderProgress: (manifest) => rider.updateProgressUi(manifest),
});

const setLeftPanelOpen = (open) => { store.setPanelOpen('left', open); inspector.applyPanelState(); };
const setRightPanelOpen = (open) => { store.setPanelOpen('right', open); inspector.applyPanelState(); };
const setHudHidden = (hidden) => {
  themeManager.setHudHidden(hidden);
  engine.setOverlaysVisible(!hidden && state.pinsVisible);
  document.getElementById('btn-hud-restore')?.classList.toggle('hidden', !hidden);
};

function bindUiEvents() {
  const byId = (id) => document.getElementById(id);
  document.querySelectorAll('#scene-group-buttons .seg-btn').forEach((b) => { b.onclick = () => coordinator.setSceneGroup(b.dataset.group); });
  document.querySelectorAll('#persona-buttons .seg-btn, #mobile-persona-buttons .seg-btn').forEach((b) => { b.onclick = () => coordinator.setPersona(b.dataset.persona, true); });
  document.querySelectorAll('#lod-buttons .seg-btn, #mobile-lod-buttons .seg-btn').forEach((b) => { b.onclick = () => state.activeManifest && coordinator.renderManifest(state.activeManifest, b.dataset.lod); });
  document.querySelectorAll('#lighting-buttons .seg-btn').forEach((b) => {
    b.onclick = () => {
      engine.applyEnvironment(b.dataset.lighting, themeManager.isLight);
      document.querySelectorAll('#lighting-buttons .seg-btn').forEach((el) => el.classList.toggle('active', el.dataset.lighting === b.dataset.lighting));
    };
  });

  byId('btn-start-walk').onclick = () => rider.toggleWalkthrough();
  byId('btn-mobile-walk').onclick = () => rider.toggleWalkthrough();
  byId('btn-theme-toggle').onclick = () => themeManager.toggleTheme();
  byId('btn-mobile-theme').onclick = () => themeManager.toggleTheme();
  byId('btn-lang-toggle').onclick = () => i18n.cycleLang();
  byId('btn-mobile-lang').onclick = () => i18n.cycleLang();

  const togglePins = () => {
    store.set({ pinsVisible: !state.pinsVisible });
    engine.setOverlaysVisible(state.pinsVisible);
    inspector.syncPinsButtonLabels();
    inspector.showToast(i18n.t(state.pinsVisible ? 'toast.pinsOn' : 'toast.pinsOff'));
  };
  byId('btn-pins-toggle').onclick = togglePins;
  byId('btn-mobile-pins').onclick = togglePins;

  byId('btn-collapse-left').onclick = () => setLeftPanelOpen(false);
  byId('btn-collapse-right').onclick = () => setRightPanelOpen(false);
  byId('btn-reopen-left').onclick = () => setLeftPanelOpen(true);
  byId('btn-reopen-right').onclick = () => setRightPanelOpen(true);
  byId('btn-mobile-preview').onclick = () => inspector.setDeviceMode(state.deviceMode === 'desktop' ? 'ios' : 'desktop');
  document.querySelectorAll('#device-switch-buttons .seg-btn').forEach((b) => { b.onclick = () => inspector.setDeviceMode(b.dataset.device); });
  byId('btn-mobile-sheet-toggle').onclick = () => inspector.setMobileSheetExpanded(!state.mobileSheetExpanded);
  byId('btn-hud-toggle').onclick = () => setHudHidden(themeManager.toggleHud());
  byId('btn-hud-restore').onclick = () => setHudHidden(false);

  window.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
    if (e.key.toLowerCase() === 'h') setHudHidden(themeManager.toggleHud());
    else if (e.key === '[') setLeftPanelOpen(!state.leftPanelOpen);
    else if (e.key === ']') setRightPanelOpen(!state.rightPanelOpen);
  });

  byId('btn-reset-cam').onclick = () => { rider.stopWalkthrough(); rider.updateWalkBanner(null); engine.resetCamera(); };
  byId('btn-toggle-wireframe').onclick = () => engine.toggleWireframe();
  byId('btn-toggle-tour').onclick = () => {
    rider.stopWalkthrough();
    rider.updateWalkBanner(null);
    byId('btn-toggle-tour').classList.toggle('active', engine.sequencer.toggle());
  };

  byId('btn-focus').onclick = () => coordinator.locateByQuery(byId('command-input').value);
  byId('btn-generate').onclick = () => studio.runLiveGeneration(byId('command-input').value);
  byId('command-input').addEventListener('keydown', (e) => { if (e.key === 'Enter') byId('btn-focus').click(); });

  // Studio, Colab Worker, QR Share, Offline PWA & Rider Controls
  byId('btn-worker-modal').onclick = () => { byId('worker-url-input').value = state.workerUrl; studio.setModalTab('studio'); byId('worker-modal').classList.remove('hidden'); };
  byId('btn-close-modal').onclick = () => byId('worker-modal').classList.add('hidden');
  document.querySelectorAll('#modal-tab-buttons .seg-btn').forEach((b) => { b.onclick = () => studio.setModalTab(b.dataset.modalTab); });
  document.querySelectorAll('#studio-preset-buttons .seg-btn').forEach((b) => { b.onclick = () => studio.loadStudioPreset(b.dataset.archetype); });
  ['bp-store-name', 'bp-signage', 'bp-floor', 'bp-pickup', 'bp-color', 'bp-waypoints'].forEach((id) => byId(id)?.addEventListener('input', () => studio.syncStudioCommand()));
  byId('btn-bp-pick-video')?.addEventListener('click', () => byId('bp-video-file')?.click());
  byId('bp-video-file')?.addEventListener('change', (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    store.set({ studioVideoName: file.name });
    const nameEl = byId('bp-video-name');
    if (nameEl) nameEl.textContent = `${file.name} (${(file.size / (1024 * 1024)).toFixed(1)} MB)`;
    studio.syncStudioCommand();
  });
  byId('btn-bp-validate')?.addEventListener('click', () => studio.validateStudioBlueprint());
  byId('btn-bp-export')?.addEventListener('click', () => studio.exportBlueprintJson());
  byId('btn-bp-copy-cmd')?.addEventListener('click', async () => {
    const cmd = byId('bp-onboard-cmd')?.value || '';
    if (cmd) { await copyTextToClipboard(cmd); inspector.showToast(i18n.t('studio.copiedCmd')); }
  });

  byId('btn-share-modal')?.addEventListener('click', () => studio.openShareModal());
  byId('btn-mobile-share')?.addEventListener('click', () => studio.openShareModal());
  byId('btn-close-share')?.addEventListener('click', () => byId('share-modal')?.classList.add('hidden'));
  byId('btn-copy-deeplink')?.addEventListener('click', async () => {
    await copyTextToClipboard(byId('share-deeplink-input')?.value || buildCurrentDeepLink());
    inspector.showToast(i18n.t('share.copiedToast'));
  });
  byId('btn-download-poster')?.addEventListener('click', () => {
    const canvas = byId('qr-poster-canvas');
    if (!canvas) return;
    const a = document.createElement('a');
    a.href = canvas.toDataURL('image/png');
    a.download = `spatialforge_${state.activeManifest?.scene_id || 'store'}_qr.png`;
    a.click();
    inspector.showToast(i18n.t('share.downloadedToast'));
  });

  byId('btn-cache-store')?.addEventListener('click', () => studio.cacheCurrentStore());
  byId('btn-mobile-cache')?.addEventListener('click', () => studio.cacheCurrentStore());
  byId('btn-clear-store')?.addEventListener('click', () => studio.clearCurrentStore());
  byId('btn-rider-recenter')?.addEventListener('click', () => rider.recenterToCurrentLandmark());
  byId('btn-mobile-recenter')?.addEventListener('click', () => rider.recenterToCurrentLandmark());
  byId('btn-rider-voice')?.addEventListener('click', () => rider.toggleVoice());
  byId('btn-mobile-voice')?.addEventListener('click', () => rider.toggleVoice());

  byId('btn-connect-worker').onclick = async () => {
    if (await studio.probeWorker(byId('worker-url-input').value)) {
      await coordinator.bootstrapCatalog();
      byId('worker-modal').classList.add('hidden');
    }
  };
  byId('btn-disconnect-worker').onclick = async () => {
    store.setWorkerConnection({ url: '', live: false, device: '' });
    inspector.syncWorkerBadge();
    await coordinator.bootstrapCatalog();
    byId('worker-modal').classList.add('hidden');
  };
}

window.__SPATIALFORGE__ = {
  engine, themeManager, i18n, offlinePwa, store, coordinator,
  loadSceneById: (id, lod) => coordinator.loadSceneById(id, lod),
  setSceneGroup: (g) => coordinator.setSceneGroup(g),
  focusKeyframe: (idx) => inspector.focusSourceKeyframe(idx),
  setCamera: (x, y, z, tx, ty, tz) => {
    engine.cameraAnim = null;
    engine.camera.position.set(x, y, z);
    engine.controls.target.set(tx, ty, tz);
    engine.controls.update();
  },
  selectPortal: (idx) => inspector.selectPortalStation(idx),
  setPersona: (p, auto) => coordinator.setPersona(p, auto),
  setLod: (tier) => state.activeManifest && coordinator.renderManifest(state.activeManifest, tier),
  setLang: (lang) => i18n.setLang(lang),
  setLeftPanelOpen, setRightPanelOpen,
  setDeviceMode: (m) => inspector.setDeviceMode(m),
  setMobileSheetExpanded: (ex) => inspector.setMobileSheetExpanded(ex),
  openShareModal: () => studio.openShareModal(),
  openStudioModal: (tab = 'studio') => { studio.setModalTab(tab); document.getElementById('worker-modal')?.classList.remove('hidden'); },
  loadStudioPreset: (arch) => studio.loadStudioPreset(arch),
  validateStudioBlueprint: () => studio.validateStudioBlueprint(),
  cacheCurrentStore: () => studio.cacheCurrentStore(),
  toggleStepArrived: (sid, step) => rider.toggleStepArrived(sid, step),
  recenterToCurrentLandmark: () => rider.recenterToCurrentLandmark(),
  buildCurrentDeepLink,
  setWalkProgress: (u) => rider.setWalkProgress(u),
  inspectAudit: (index = 0) => {
    const item = state.activeManifest?.kitchen_audit?.[index];
    if (item) inspector.inspectAuditItem(item);
    return item?.area_name || null;
  },
  setTourProgress: (u) => engine.sequencer.setProgress(u),
  setTheme: (isLight) => {
    themeManager.setLight(isLight);
    inspector.syncThemeButtonLabels(isLight);
    if (state.activeManifest) engine.applyEnvironment(state.activeManifest.lighting, isLight);
  },
  setPinsVisible: (visible) => {
    store.set({ pinsVisible: Boolean(visible) });
    engine.setOverlaysVisible(state.pinsVisible);
    inspector.syncPinsButtonLabels();
  },
  setHudHidden,
};

i18n.onChange(() => coordinator.refreshLocalizedViews());
bindUiEvents();
studio.loadStudioPreset('urban_village_street');
coordinator.refreshLocalizedViews();
inspector.applyPanelState();
inspector.setDeviceMode(state.deviceMode);
offlinePwa.registerServiceWorker();
coordinator.bootstrapCatalog();
