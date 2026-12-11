import * as THREE from 'three';
import { RendererCore } from './engine/RendererCore.js?v=ux6';
import { resolveSpatialFocus } from './engine/SpatialFocus.js';
import { ThemeManager } from './ui/ThemeManager.js';
import { I18nManager } from './ui/i18n.js';
import { OfflinePwaManager } from './ui/OfflinePwa.js';
import { renderStorePosterCanvas } from './ui/QrPoster.js';
import {
  BLUEPRINT_PRESETS,
  buildOnboardCommand,
  formatWaypointsText,
  parseWaypointsText,
  slugifySceneId,
  validateBlueprintWithGateway,
} from './ui/BlueprintStudio.js';

const i18n = new I18nManager();

function parseInitialDeepLink() {
  const params = new URLSearchParams(window.location.search);
  const scene = params.get('scene') || params.get('store') || '';
  const mode = params.get('mode');
  const lod = params.get('lod');
  const stepRaw = parseInt(params.get('step') || '', 10);
  return {
    scene: scene.trim(),
    mode: mode === 'consumer' || mode === 'rider' ? mode : null,
    lod: lod === 'high' || lod === 'mid' || lod === 'low' ? lod : null,
    step: Number.isFinite(stepRaw) && stepRaw > 0 ? stepRaw : null,
  };
}

const initialDeepLink = parseInitialDeepLink();

function loadCheckedStepsMap() {
  try {
    return JSON.parse(localStorage.getItem('spatialforge_checked_steps_v1') || '{}');
  } catch {
    return {};
  }
}

function saveCheckedStepsMap(map) {
  try {
    localStorage.setItem('spatialforge_checked_steps_v1', JSON.stringify(map));
  } catch {
    // Ignore storage quota issues
  }
}

const state = {
  workerUrl: localStorage.getItem('spatialforge_worker_url') || '',
  workerLive: false,
  workerDevice: '',
  catalog: [],
  sceneGroup: 'real', // 'real' | 'synthetic'
  activeManifest: null,
  activePortalIndex: 0,
  activePersona: initialDeepLink.mode || 'rider', // 'rider' | 'consumer'
  activeLod: initialDeepLink.lod || 'high',
  lodExplicitFromLink: Boolean(initialDeepLink.lod),
  pinsVisible: true,
  leftPanelOpen: localStorage.getItem('spatialforge_left_open') !== '0',
  rightPanelOpen: localStorage.getItem('spatialforge_right_open') !== '0',
  deviceMode: resolveInitialDeviceMode(),
  mobileSheetExpanded: false,
  selectedObjectId: null,
  activeWaypointStep: null,
  activeAuditId: null,
  walking: false,
  voiceEnabled: false,
  checkedStepsMap: loadCheckedStepsMap(),
  cachingInProgress: false,
  studioArchetype: 'urban_village_street',
  studioVideoName: 'path/to/store.mp4',
  studioTab: 'studio',
};

const offlinePwa = new OfflinePwaManager(() => syncOfflineUi());

function resolveInitialDeviceMode() {
  const dev = new URLSearchParams(window.location.search).get('device');
  if (dev === 'ios' || dev === 'android' || dev === 'desktop') return dev;
  return 'desktop';
}

const themeManager = new ThemeManager((isLight) => {
  syncThemeButtonLabels(isLight);
  if (state.activeManifest) {
    engine.applyEnvironment(state.activeManifest.lighting, isLight);
  }
});

const engine = new RendererCore(
  document.getElementById('viewport'),
  (objectId) => {
    if (state.activeManifest?.scene_type === 'real_video_portal') return;
    const obj = state.activeManifest?.objects.find((o) => o.id === objectId);
    if (obj) selectAndFocusObject(obj);
  },
  (fps) => {
    const el = document.getElementById('fps-counter');
    if (el) el.textContent = `${fps} FPS`;
  },
);
engine.isLightTheme = themeManager.isLight;

function resolveAssetUrl(url) {
  if (url.startsWith('http://') || url.startsWith('https://')) return url;
  if (state.workerLive && state.workerUrl && url.startsWith('/assets')) {
    return `${state.workerUrl.replace(/\/$/, '')}${url}`;
  }
  return `./${url.replace(/^\//, '')}`;
}

function showToast(msg) {
  const el = document.getElementById('focus-toast');
  if (!el) return;
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add('hidden'), 3600);
}

function isRealPortalManifest(manifest) {
  return (
    manifest?.scene_type === 'real_video_portal' &&
    Array.isArray(manifest?.portals) &&
    manifest.portals.length > 0
  );
}

function isRealVideoScene(entryOrManifest) {
  return (
    entryOrManifest?.scene_type === 'real_video_architecture' ||
    entryOrManifest?.scene_type === 'real_video_portal'
  );
}

function filteredCatalog() {
  const wantReal = state.sceneGroup === 'real';
  const list = state.catalog.filter((s) => (wantReal ? isRealVideoScene(s) : !isRealVideoScene(s)));
  return list.length > 0 ? list : state.catalog;
}

function syncThemeButtonLabels(isLight) {
  const label = i18n.t(isLight ? 'nav.themeDark' : 'nav.themeLight');
  const deskBtn = document.getElementById('btn-theme-toggle');
  const mobBtn = document.getElementById('btn-mobile-theme');
  if (deskBtn) deskBtn.textContent = label;
  if (mobBtn) mobBtn.textContent = label;
}

function syncPinsButtonLabels() {
  const key = state.pinsVisible ? 'nav.pinsClean' : 'nav.pinsShow';
  const label = i18n.t(key);
  ['btn-pins-toggle', 'btn-mobile-pins'].forEach((id) => {
    const btn = document.getElementById(id);
    if (!btn) return;
    btn.classList.toggle('active', state.pinsVisible);
    btn.textContent = label;
  });
}

function syncWorkerBadge() {
  const badge = document.getElementById('worker-badge');
  const textEl = document.getElementById('worker-badge-text');
  if (!badge || !textEl) return;
  badge.className = `status-pill ${state.workerLive ? 'status-live' : 'status-offline'}`;
  textEl.textContent = state.workerLive
    ? (state.workerDevice || 'Colab GPU')
    : i18n.t('nav.statusLocal');
}

function applyPanelState() {
  const leftEl = document.getElementById('panel-left');
  const rightEl = document.getElementById('panel-right');
  const reopenLeft = document.getElementById('btn-reopen-left');
  const reopenRight = document.getElementById('btn-reopen-right');
  if (leftEl) leftEl.classList.toggle('collapsed', !state.leftPanelOpen);
  if (rightEl) rightEl.classList.toggle('collapsed', !state.rightPanelOpen);
  if (reopenLeft) reopenLeft.classList.toggle('hidden', state.leftPanelOpen);
  if (reopenRight) reopenRight.classList.toggle('hidden', state.rightPanelOpen);

  engine.storeOverlay.setPanelMargins(
    state.leftPanelOpen ? 302 : 24,
    state.rightPanelOpen ? 302 : 24,
    78,
    88,
  );
  localStorage.setItem('spatialforge_left_open', state.leftPanelOpen ? '1' : '0');
  localStorage.setItem('spatialforge_right_open', state.rightPanelOpen ? '1' : '0');
}

function setLeftPanelOpen(open) {
  state.leftPanelOpen = Boolean(open);
  applyPanelState();
}

function setRightPanelOpen(open) {
  state.rightPanelOpen = Boolean(open);
  applyPanelState();
}

function setDeviceMode(mode) {
  const next = mode === 'ios' || mode === 'android' ? mode : 'desktop';
  state.deviceMode = next;
  document.body.dataset.device = next;

  const isPreview = next !== 'desktop';
  document.getElementById('mobile-preview-bar')?.classList.toggle('hidden', !isPreview);
  document.getElementById('btn-mobile-preview')?.classList.toggle('active', isPreview);
  document.querySelectorAll('#device-switch-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.device === next);
  });

  if (state.activeManifest && !isRealPortalManifest(state.activeManifest)) {
    updateMobileSheet(state.activeManifest);
  }
  requestAnimationFrame(() => engine.resizeToContainer());
  setTimeout(() => engine.resizeToContainer(), 300);
}

function setMobileSheetExpanded(expanded) {
  state.mobileSheetExpanded = Boolean(expanded);
  const sheet = document.getElementById('mobile-sheet');
  const btn = document.getElementById('btn-mobile-sheet-toggle');
  const hint = document.getElementById('mobile-sheet-hint');
  if (sheet) sheet.classList.toggle('expanded', state.mobileSheetExpanded);
  if (btn) btn.setAttribute('aria-expanded', state.mobileSheetExpanded ? 'true' : 'false');
  if (hint) hint.textContent = i18n.t(state.mobileSheetExpanded ? 'mobile.detailsClose' : 'mobile.detailsOpen');
}

function updateWalkButtonLabel() {
  const loc = i18n.localizeStoreMeta(state.activeManifest);
  const label = state.walking
    ? i18n.t('panel.walkStop')
    : i18n.t('panel.walkStart', { sec: loc.avgSec });
  const btn = document.getElementById('btn-start-walk');
  const mobBtn = document.getElementById('btn-mobile-walk');
  if (btn) btn.textContent = label;
  if (mobBtn) mobBtn.textContent = label;
}

function stopWalkthrough() {
  if (state.walking) {
    engine.sequencer.stop();
    state.walking = false;
  }
  updateWalkButtonLabel();
}

function updateWalkBanner(payload) {
  const banner = document.getElementById('walk-banner');
  const mobBanner = document.getElementById('mobile-walk-status');
  if (!payload) {
    banner?.classList.add('hidden');
    mobBanner?.classList.add('hidden');
    return;
  }
  const sid = state.activeManifest?.scene_id;
  const wpLoc = i18n.localizeWaypoint(sid, payload.waypoint);
  const stepText = i18n.t('panel.stepBadge', {
    step: payload.stepIndex,
    total: payload.totalSteps,
  });
  const remText = payload.remainingM <= 0.1
    ? i18n.t('panel.arrived')
    : i18n.t('panel.distanceRemaining', { dist: payload.remainingM.toFixed(1) });
  const instText = `${wpLoc.label} · ${wpLoc.instruction}`;

  banner?.classList.remove('hidden');
  document.getElementById('walk-step-pill').textContent = stepText;
  document.getElementById('walk-instruction').textContent = instText;
  document.getElementById('walk-remaining').textContent = remText;

  mobBanner?.classList.remove('hidden');
  document.getElementById('m-walk-step').textContent = `${payload.stepIndex}/${payload.totalSteps}`;
  document.getElementById('m-walk-inst').textContent = wpLoc.label;
  document.getElementById('m-walk-rem').textContent = remText;

  state.activeWaypointStep = payload.stepIndex;
  engine.storeOverlay.setActiveWaypoint(payload.stepIndex);
  renderWaypointList(state.activeManifest);
  renderMobileItems(state.activeManifest);
}

function renderScenePills() {
  document.querySelectorAll('#scene-group-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.group === state.sceneGroup);
  });

  const targets = [
    document.getElementById('scene-pills'),
    document.getElementById('mobile-scene-pills'),
  ];
  const list = filteredCatalog();
  for (const wrap of targets) {
    if (!wrap) continue;
    wrap.innerHTML = '';
    for (const item of list) {
      const btn = document.createElement('button');
      btn.className = `pill ${state.activeManifest?.scene_id === item.scene_id ? 'active' : ''}`;
      btn.textContent = i18n.localizeCatalogName(item);
      btn.onclick = () => loadSceneById(item.scene_id);
      wrap.appendChild(btn);
    }
  }
}

function renderStoreCard(manifest) {
  if (!manifest?.store_meta) return;
  const loc = i18n.localizeStoreMeta(manifest);
  document.getElementById('store-name-zh').textContent = loc.storeName;
  document.getElementById('store-hygiene-pill').innerHTML =
    `<span class="dot"></span>${i18n.t('panel.gradeScore', { grade: loc.grade, score: loc.score })}`;
  document.getElementById('store-floor-tag').textContent = loc.floorTag;
  document.getElementById('store-pickup-tag').textContent = i18n.t('panel.pickupTag', { code: loc.pickupCode });
  document.getElementById('store-eta-tag').textContent = `~${loc.avgSec}s`;

  const mobName = document.getElementById('m-store-name');
  const mobSub = document.getElementById('m-store-sub');
  const mobHyg = document.getElementById('m-hygiene-pill');
  if (mobName) mobName.textContent = loc.storeName;
  if (mobSub) mobSub.textContent = `${loc.floorTag} · ${loc.pickupCode}`;
  if (mobHyg) mobHyg.innerHTML = `<span class="dot"></span>${loc.grade} · ${loc.score}`;

  updateWalkButtonLabel();
}

function buildCurrentDeepLink() {
  const url = new URL(window.location.href);
  url.search = '';
  if (state.activeManifest?.scene_id) url.searchParams.set('scene', state.activeManifest.scene_id);
  url.searchParams.set('mode', state.activePersona);
  url.searchParams.set('lod', state.activeLod);
  url.searchParams.set('lang', i18n.lang);
  if (state.deviceMode !== 'desktop') url.searchParams.set('device', state.deviceMode);
  if (state.activeWaypointStep && state.activePersona === 'rider') {
    url.searchParams.set('step', String(state.activeWaypointStep));
  }
  return url.toString();
}

function syncDeepLinkQuery() {
  if (!state.activeManifest?.scene_id) return;
  try {
    const nextUrl = buildCurrentDeepLink();
    window.history.replaceState(null, '', nextUrl);
  } catch {
    // Ignore history API restrictions in sandboxed environments
  }
}

function getCheckedSteps(sceneId) {
  const arr = state.checkedStepsMap[sceneId];
  return new Set(Array.isArray(arr) ? arr : []);
}

function speakInstruction(text) {
  if (!state.voiceEnabled || !text || typeof window === 'undefined' || !('speechSynthesis' in window)) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = i18n.lang === 'zh-CN' ? 'zh-CN' : i18n.lang === 'ja' ? 'ja-JP' : 'en-US';
    utter.rate = 1.05;
    window.speechSynthesis.speak(utter);
  } catch {
    // Gracefully ignore speech synthesis failures
  }
}

function syncVoiceButtons() {
  const key = state.voiceEnabled ? 'panel.voiceOn' : 'panel.voiceOff';
  const label = i18n.t(key);
  ['btn-rider-voice', 'btn-mobile-voice'].forEach((id) => {
    const btn = document.getElementById(id);
    if (!btn) return;
    btn.textContent = label;
    btn.classList.toggle('active', state.voiceEnabled);
  });
}

function updateRiderProgressUi(manifest) {
  const fill = document.getElementById('rider-progress-fill');
  const text = document.getElementById('rider-progress-text');
  const route = manifest?.navigation_route;
  if (!fill || !text || !route?.waypoints?.length) return;
  const total = route.waypoints.length;
  const checked = getCheckedSteps(manifest.scene_id);
  const doneCount = route.waypoints.filter((w) => checked.has(w.step_index)).length;
  const pct = Math.round((doneCount / total) * 100);
  fill.style.width = `${pct}%`;

  const totalSec = route.estimated_walk_sec || manifest.store_meta?.avg_pickup_sec || 25;
  const remSec = Math.max(0, Math.round(totalSec * (1 - doneCount / total)));
  text.textContent = doneCount >= total
    ? i18n.t('panel.progressComplete', { total })
    : i18n.t('panel.progressDone', { done: doneCount, total, sec: remSec });
}

function toggleStepArrived(sceneId, stepIndex) {
  if (!sceneId) return;
  const set = getCheckedSteps(sceneId);
  if (set.has(stepIndex)) set.delete(stepIndex);
  else set.add(stepIndex);
  state.checkedStepsMap[sceneId] = Array.from(set).sort((a, b) => a - b);
  saveCheckedStepsMap(state.checkedStepsMap);

  const manifest = state.activeManifest;
  if (manifest && manifest.scene_id === sceneId) {
    renderWaypointList(manifest);
    renderMobileItems(manifest);
    updateRiderProgressUi(manifest);
    const nextWp = (manifest.navigation_route?.waypoints || []).find((w) => !set.has(w.step_index));
    if (nextWp && set.has(stepIndex)) {
      const wpLoc = i18n.localizeWaypoint(sceneId, nextWp);
      speakInstruction(`${wpLoc.label}，${wpLoc.instruction}`);
    } else if (!nextWp && set.has(stepIndex)) {
      speakInstruction(i18n.t('panel.arrived'));
    }
  }
}

function recenterToCurrentLandmark() {
  const manifest = state.activeManifest;
  const wps = manifest?.navigation_route?.waypoints || [];
  if (!wps.length) return;
  const checked = getCheckedSteps(manifest.scene_id);
  const target = wps.find((w) => !checked.has(w.step_index))
    || wps.find((w) => w.step_index === state.activeWaypointStep)
    || wps[0];
  focusWaypoint(target, true);
}

function syncOfflineUi() {
  const netBadge = document.getElementById('pwa-net-badge');
  const statusEl = document.getElementById('pwa-store-status');
  const cacheBtn = document.getElementById('btn-cache-store');
  const clearBtn = document.getElementById('btn-clear-store');
  const mobCacheBtn = document.getElementById('btn-mobile-cache');
  const sid = state.activeManifest?.scene_id;
  const meta = offlinePwa.getStoreMeta(sid);

  if (netBadge) {
    netBadge.textContent = i18n.t(offlinePwa.isOffline ? 'pwa.netOffline' : 'pwa.netOnline');
    netBadge.classList.toggle('status-offline-pill', offlinePwa.isOffline);
    netBadge.classList.toggle('status-online-pill', !offlinePwa.isOffline);
  }
  if (state.cachingInProgress) return;
  if (meta) {
    const kb = (meta.bytes / 1024).toFixed(0);
    if (statusEl) statusEl.textContent = i18n.t('pwa.cached', { kb, files: meta.fileCount });
    if (cacheBtn) cacheBtn.textContent = i18n.t('pwa.cachedBtn');
    if (mobCacheBtn) {
      mobCacheBtn.textContent = `${kb} KB ✓`;
      mobCacheBtn.classList.add('active');
    }
    if (clearBtn) clearBtn.disabled = false;
  } else {
    if (statusEl) statusEl.textContent = i18n.t('pwa.notCached');
    if (cacheBtn) cacheBtn.textContent = i18n.t('pwa.cacheBtn');
    if (mobCacheBtn) {
      mobCacheBtn.textContent = i18n.t('pwa.cacheBtn');
      mobCacheBtn.classList.remove('active');
    }
    if (clearBtn) clearBtn.disabled = true;
  }
}

async function cacheCurrentStore() {
  const manifest = state.activeManifest;
  if (!manifest || state.cachingInProgress) return null;
  state.cachingInProgress = true;
  const statusEl = document.getElementById('pwa-store-status');
  const cacheBtn = document.getElementById('btn-cache-store');
  if (cacheBtn) cacheBtn.disabled = true;
  try {
    const meta = await offlinePwa.cacheStorePack(
      manifest,
      resolveAssetUrl,
      ['low', 'mid'],
      (done, total) => {
        if (statusEl) statusEl.textContent = i18n.t('pwa.caching', { done, total });
      },
    );
    const kb = (meta.bytes / 1024).toFixed(0);
    const loc = i18n.localizeStoreMeta(manifest);
    showToast(i18n.t('pwa.cachedToast', { name: loc.storeName, kb }));
    return meta;
  } catch (err) {
    showToast(`Offline cache error: ${err.message}`);
    return null;
  } finally {
    state.cachingInProgress = false;
    if (cacheBtn) cacheBtn.disabled = false;
    syncOfflineUi();
  }
}

function openShareModal() {
  const manifest = state.activeManifest;
  if (!manifest) return;
  const link = buildCurrentDeepLink();
  const input = document.getElementById('share-deeplink-input');
  if (input) input.value = link;

  const loc = i18n.localizeStoreMeta(manifest);
  const canvas = document.getElementById('qr-poster-canvas');
  renderStorePosterCanvas(canvas, {
    url: link,
    storeName: loc.storeName,
    floorTag: loc.floorTag,
    pickupCode: i18n.t('panel.pickupTag', { code: loc.pickupCode }),
    hygieneLabel: `${loc.grade} · ${loc.score}`,
    subtitle: i18n.t('share.subtitle'),
    hint: i18n.t('share.posterHint'),
    isLight: themeManager.isLight,
  });
  document.getElementById('share-modal')?.classList.remove('hidden');
}

async function copyTextToClipboard(text) {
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

function setModalTab(tab) {
  state.studioTab = tab === 'worker' ? 'worker' : 'studio';
  document.querySelectorAll('#modal-tab-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.modalTab === state.studioTab);
  });
  document.getElementById('modal-tab-studio')?.classList.toggle('hidden', state.studioTab !== 'studio');
  document.getElementById('modal-tab-worker')?.classList.toggle('hidden', state.studioTab !== 'worker');
}

function collectStudioBlueprint() {
  const preset = BLUEPRINT_PRESETS[state.studioArchetype] || BLUEPRINT_PRESETS.urban_village_street;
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
    archetype: state.studioArchetype,
    primary_color: color,
    accent_color: preset.accent_color,
    floor_tag: floor || preset.floor_tag,
    pickup_window_code: pickup || preset.pickup_window_code,
    waypoints,
    audit_items: preset.audit_items,
  };
}

function syncStudioCommand() {
  const bp = collectStudioBlueprint();
  const cmdEl = document.getElementById('bp-onboard-cmd');
  if (cmdEl) cmdEl.value = buildOnboardCommand(bp, state.studioVideoName);
  const hexEl = document.getElementById('bp-color-hex');
  if (hexEl) hexEl.textContent = bp.primary_color;
}

function loadStudioPreset(archetype) {
  const key = BLUEPRINT_PRESETS[archetype] ? archetype : 'urban_village_street';
  state.studioArchetype = key;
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
  syncStudioCommand();
  const resEl = document.getElementById('bp-validate-result');
  if (resEl) {
    resEl.className = 'studio-validate-box muted tiny';
    resEl.textContent = '';
  }
}

async function validateStudioBlueprint() {
  const bp = collectStudioBlueprint();
  const res = await validateBlueprintWithGateway(bp, state.studioVideoName);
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
      ? i18n.t('studio.validOk', { src, low, sav })
      : i18n.t('studio.validWarn', { col: res.collisions_detected, low });
  } else {
    box.className = 'studio-validate-box invalid tiny';
    box.textContent = i18n.t('studio.validErr', { errs: (res.errors || []).join('; ') });
  }
  return res;
}

function renderWaypointList(manifest) {
  const list = document.getElementById('waypoint-list');
  if (!list) return;
  list.innerHTML = '';
  const route = manifest?.navigation_route;
  if (!route) return;
  document.getElementById('route-distance-pill').textContent = `${route.total_distance_m.toFixed(1)}m`;
  const checked = getCheckedSteps(manifest.scene_id);

  for (const wp of route.waypoints) {
    const wpLoc = i18n.localizeWaypoint(manifest.scene_id, wp);
    const isChecked = checked.has(wp.step_index);
    const div = document.createElement('div');
    div.className = `object-item ${state.activeWaypointStep === wp.step_index ? 'selected' : ''} ${isChecked ? 'wp-arrived' : ''}`;
    div.innerHTML = `
      <div class="wp-row">
        <button type="button" class="wp-check-btn ${isChecked ? 'checked' : ''}" title="${i18n.t('panel.markArrived')}" aria-pressed="${isChecked ? 'true' : 'false'}">✓</button>
        <div style="min-width:0;flex:1">
          <div class="obj-name">${wpLoc.label}</div>
          <div class="obj-meta">${wp.distance_from_start_m.toFixed(1)}m · ${wpLoc.instruction}</div>
        </div>
      </div>
    `;
    const checkBtn = div.querySelector('.wp-check-btn');
    if (checkBtn) {
      checkBtn.onclick = (e) => {
        e.stopPropagation();
        toggleStepArrived(manifest.scene_id, wp.step_index);
      };
    }
    div.onclick = () => focusWaypoint(wp, true);
    list.appendChild(div);
  }
  updateRiderProgressUi(manifest);
}

function renderAuditList(manifest) {
  const list = document.getElementById('audit-list');
  if (!list) return;
  list.innerHTML = '';
  const items = manifest?.kitchen_audit || [];
  document.getElementById('audit-count-pill').textContent = i18n.t('panel.auditVerified', { count: items.length });

  for (const item of items) {
    const aLoc = i18n.localizeAuditItem(manifest.scene_id, item);
    const div = document.createElement('div');
    div.className = `object-item ${state.activeAuditId === item.id ? 'selected' : ''}`;
    div.innerHTML = `
      <div class="obj-name">${aLoc.areaName}<span class="audit-score-tag">${item.score}/100</span></div>
      <div class="obj-meta">${aLoc.summary}</div>
    `;
    div.onclick = () => inspectAuditItem(item);
    list.appendChild(div);
  }
}

function renderSourceKeyframes(manifest) {
  const sec = document.getElementById('source-refs-section');
  const grid = document.getElementById('source-refs-grid');
  const mobRefs = document.getElementById('mobile-refs-row');
  const refs = manifest?.source_keyframes || [];
  if (refs.length === 0) {
    sec?.classList.add('hidden');
    if (grid) grid.innerHTML = '';
    if (mobRefs) mobRefs.innerHTML = '';
    return;
  }
  sec?.classList.remove('hidden');
  document.getElementById('source-bvid-pill').textContent = manifest.source_bvid || 'Bilibili';
  if (grid) grid.innerHTML = '';
  if (mobRefs) mobRefs.innerHTML = '';

  refs.forEach((kf, idx) => {
    const kLoc = i18n.localizeKeyframe(manifest.scene_id, kf);
    for (const container of [grid, mobRefs]) {
      if (!container) continue;
      const btn = document.createElement('button');
      btn.className = 'source-ref-btn';
      btn.innerHTML = `
        <img src="${resolveAssetUrl(kf.image_url)}" alt="${kLoc.label}" />
        <span>${kLoc.label}</span>
      `;
      btn.onclick = () => focusSourceKeyframe(idx);
      container.appendChild(btn);
    }
  });
}

function renderMobileItems(manifest) {
  const row = document.getElementById('mobile-items-list');
  if (!row || !manifest) return;
  row.innerHTML = '';
  if (state.activePersona === 'rider') {
    const checked = getCheckedSteps(manifest.scene_id);
    for (const wp of manifest.navigation_route?.waypoints || []) {
      const wpLoc = i18n.localizeWaypoint(manifest.scene_id, wp);
      const isDone = checked.has(wp.step_index);
      const btn = document.createElement('button');
      btn.className = `mobile-chip ${state.activeWaypointStep === wp.step_index ? 'active' : ''}`;
      btn.textContent = isDone ? `✓ ${wpLoc.label}` : wpLoc.label;
      btn.onclick = () => focusWaypoint(wp, true);
      row.appendChild(btn);
    }
  } else {
    for (const item of manifest.kitchen_audit || []) {
      const aLoc = i18n.localizeAuditItem(manifest.scene_id, item);
      const btn = document.createElement('button');
      btn.className = `mobile-chip ${state.activeAuditId === item.id ? 'active' : ''}`;
      btn.textContent = `${aLoc.areaName} · ${item.score}`;
      btn.onclick = () => inspectAuditItem(item);
      row.appendChild(btn);
    }
  }
}

function updateMobileSheet(manifest) {
  if (!manifest) return;
  renderMobileItems(manifest);
  document.querySelectorAll('#mobile-persona-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.persona === state.activePersona);
  });
  document.querySelectorAll('#mobile-lod-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.lod === state.activeLod);
  });
}

function focusSourceKeyframe(index = 0) {
  const manifest = state.activeManifest;
  const kf = manifest?.source_keyframes?.[index];
  if (!kf) return;
  stopWalkthrough();

  document.querySelectorAll('.source-ref-btn').forEach((b, i) => {
    const mod = i % manifest.source_keyframes.length;
    b.classList.toggle('active', mod === index);
  });
  if (kf.target_object_id) engine.highlightObject(kf.target_object_id);
  if (kf.camera_position && kf.camera_target) {
    engine.animateCameraTo(
      new THREE.Vector3(kf.camera_position.x, kf.camera_position.y, kf.camera_position.z),
      new THREE.Vector3(kf.camera_target.x, kf.camera_target.y, kf.camera_target.z),
      680,
    );
  }
  const kLoc = i18n.localizeKeyframe(manifest.scene_id, kf);
  document.getElementById('inspector-body').innerHTML = `
    <strong>${kLoc.label}</strong><br/>
    ${kLoc.note}<br/>
    <span class="muted tiny"><code>${manifest.source_bvid}</code> · ${manifest.upload_date}</span>
  `;
}

function renderPortalList(manifest) {
  const list = document.getElementById('portal-list');
  if (!list) return;
  list.innerHTML = '';
  const portals = manifest?.portals || [];
  document.getElementById('portal-shots-pill').textContent = i18n.t('panel.portalStations', {
    shots: manifest.detected_shots || portals.length,
    portals: portals.length,
  });
  document.getElementById('portal-source-note').textContent =
    `${manifest.upload_date || '2026'} · ${manifest.benchmark?.reconstruction_model || 'VGGT-1B'}`;

  portals.forEach((portal, idx) => {
    const div = document.createElement('div');
    div.className = `object-item ${state.activePortalIndex === idx ? 'selected' : ''}`;
    div.innerHTML = `
      <div class="portal-card">
        <img class="portal-thumb" src="${resolveAssetUrl(portal.source_frame_url)}" alt="${portal.label}" />
        <div style="min-width:0;flex:1">
          <div class="obj-name">${portal.label}<span class="audit-score-tag">${portal.hygiene_score}</span></div>
          <div class="obj-meta">${portal.instruction}</div>
        </div>
      </div>
    `;
    div.onclick = () => selectPortalStation(idx);
    list.appendChild(div);
  });
}

async function selectPortalStation(index = 0) {
  const manifest = state.activeManifest;
  if (!isRealPortalManifest(manifest)) return;
  const clamped = Math.max(0, Math.min(manifest.portals.length - 1, index));
  state.activePortalIndex = clamped;
  const portal = manifest.portals[clamped];

  renderPortalList(manifest);
  const metrics = await engine.loadPortalSlice(manifest, portal, state.activeLod, resolveAssetUrl);
  updateTelemetryCards(metrics, manifest);

  const lod = portal.lods[state.activeLod] || portal.lods.high;
  document.getElementById('inspector-body').innerHTML = `
    <strong>${portal.label} · ${portal.hygiene_score}/100</strong><br/>
    ${portal.summary}<br/>
    <code>${(lod.triangles || 0).toLocaleString()}</code> tris · ${(lod.size_bytes / 1024).toFixed(1)} KB
  `;
}

function updateTelemetryCards(metrics, manifest) {
  document.getElementById('m-triangles').textContent = metrics.totalTris.toLocaleString();
  document.getElementById('m-bytes').textContent = `${(metrics.totalBytes / 1024).toFixed(1)} KB`;
  document.getElementById('m-savings').textContent = `${metrics.savingsPct}%`;
  document.getElementById('m-load-ms').textContent = `${metrics.loadMs} ms`;
  document.getElementById('m-cache-hit').textContent = `${metrics.cacheHitPct}%`;
  document.getElementById('m-collisions').textContent = `${manifest.benchmark?.collisions_after_solver ?? 0}`;

  const mobTel = document.getElementById('mobile-telemetry-pill');
  if (mobTel) {
    mobTel.textContent = `${(metrics.totalTriangles ?? metrics.totalTris).toLocaleString()} · ${(metrics.totalBytes / 1024).toFixed(0)} KB`;
  }

  const keyPrefix = isRealPortalManifest(manifest) ? 'panel.policyPortal' : 'panel.policy';
  const suffix = state.activeLod.charAt(0).toUpperCase() + state.activeLod.slice(1);
  document.getElementById('lod-policy-note').textContent = i18n.t(`${keyPrefix}${suffix}`);
}

function focusWaypoint(wp, speak = false) {
  stopWalkthrough();
  state.activeWaypointStep = wp.step_index;
  engine.storeOverlay.setActiveWaypoint(wp.step_index);
  renderWaypointList(state.activeManifest);
  renderMobileItems(state.activeManifest);
  syncDeepLinkQuery();

  const eyePos = new THREE.Vector3(wp.position.x, 1.48, wp.position.z);
  const lookAt = new THREE.Vector3(wp.look_at.x, wp.look_at.y, wp.look_at.z);
  engine.animateCameraTo(eyePos, lookAt, 640);

  const route = state.activeManifest?.navigation_route;
  const totalSteps = route?.waypoints?.length || 1;
  const remainingM = Math.max(0, (route?.total_distance_m || 0) - wp.distance_from_start_m);
  updateWalkBanner({ stepIndex: wp.step_index, totalSteps, waypoint: wp, remainingM });

  const wpLoc = i18n.localizeWaypoint(state.activeManifest?.scene_id, wp);
  if (speak) speakInstruction(`${wpLoc.label}，${wpLoc.instruction}`);
  document.getElementById('inspector-body').innerHTML = `
    <strong>${wpLoc.label}</strong> (${wp.zone})<br/>
    ${wpLoc.instruction}<br/>
    ${i18n.t('panel.distanceFromEntry')}<code>${wp.distance_from_start_m.toFixed(1)}m</code>
  `;
}

function inspectAuditItem(item) {
  stopWalkthrough();
  updateWalkBanner(null);
  state.activeAuditId = item.id;
  engine.storeOverlay.setActiveAudit(item.id);
  renderAuditList(state.activeManifest);
  renderMobileItems(state.activeManifest);

  if (item.target_object_id) engine.highlightObject(item.target_object_id);
  engine.animateCameraTo(
    new THREE.Vector3(item.camera_position.x, item.camera_position.y, item.camera_position.z),
    new THREE.Vector3(item.position.x, item.position.y, item.position.z),
    680,
  );

  const aLoc = i18n.localizeAuditItem(state.activeManifest?.scene_id, item);
  const obj = state.activeManifest?.objects.find((o) => o.id === item.target_object_id);
  const lod = obj ? obj.lods[state.activeLod] || obj.lods.high : null;
  document.getElementById('inspector-body').innerHTML = `
    <strong>${aLoc.areaName} · ${item.score}/100</strong><br/>
    ${aLoc.summary}<br/>
    ${i18n.t('panel.verifiedAt')}<code>${item.inspected_at}</code>${lod ? ` · ${lod.triangles.toLocaleString()} tris` : ''}
  `;

  const dlBtn = document.getElementById('btn-download-glb');
  if (obj && lod) {
    dlBtn.disabled = false;
    dlBtn.onclick = () => {
      const a = document.createElement('a');
      a.href = resolveAssetUrl(lod.url);
      a.download = `${obj.id}_${state.activeLod}.glb`;
      a.click();
    };
  }
}

function selectAndFocusObject(obj) {
  stopWalkthrough();
  state.selectedObjectId = obj.id;
  engine.highlightObject(obj.id);
  const hit = resolveSpatialFocus({ objects: [obj] }, obj.name);
  if (hit) engine.animateCameraTo(hit.cameraPos, hit.target);

  const lod = obj.lods[state.activeLod] || obj.lods.high;
  const objName = i18n.localizeObjectName(state.activeManifest?.scene_id, obj);
  document.getElementById('inspector-body').innerHTML = `
    <strong>${objName}</strong><br/>
    ${obj.bbox.width.toFixed(2)}×${obj.bbox.height.toFixed(2)}×${obj.bbox.depth.toFixed(2)}m<br/>
    ${state.activeLod.toUpperCase()} LOD: ${lod.triangles.toLocaleString()} tris · ${(lod.size_bytes / 1024).toFixed(1)} KB
  `;

  const dlBtn = document.getElementById('btn-download-glb');
  dlBtn.disabled = false;
  dlBtn.onclick = () => {
    const a = document.createElement('a');
    a.href = resolveAssetUrl(lod.url);
    a.download = `${obj.id}_${state.activeLod}.glb`;
    a.click();
  };
}

function handlePinClick(kind, payload) {
  if (kind === 'waypoint') focusWaypoint(payload);
  else if (kind === 'audit') inspectAuditItem(payload);
}

function syncLeftPaneVisibility(manifest) {
  const realPortal = isRealPortalManifest(manifest);
  document.getElementById('persona-buttons').classList.toggle('hidden', realPortal);
  document.getElementById('portal-pane').classList.toggle('hidden', !realPortal);
  document.getElementById('rider-pane').classList.toggle('hidden', realPortal || state.activePersona !== 'rider');
  document.getElementById('consumer-pane').classList.toggle('hidden', realPortal || state.activePersona !== 'consumer');
}

async function setPersona(persona, autoSwitchLod = true) {
  stopWalkthrough();
  updateWalkBanner(null);
  state.activePersona = persona;

  document.querySelectorAll('#persona-buttons .seg-btn, #mobile-persona-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.persona === persona);
  });
  syncLeftPaneVisibility(state.activeManifest);

  const recommendedLod =
    state.activeManifest?.scene_type === 'real_video_architecture'
      ? state.activeLod
      : (persona === 'rider' ? 'mid' : 'high');

  if (autoSwitchLod && state.activeManifest && state.activeLod !== recommendedLod) {
    await renderManifest(state.activeManifest, recommendedLod);
  } else if (state.activeManifest && !isRealPortalManifest(state.activeManifest)) {
    engine.setStoreOverlays(state.activeManifest, persona, handlePinClick, {
      localizeWaypoint: (sid, wp) => i18n.localizeWaypoint(sid, wp),
      localizeAuditItem: (sid, it) => i18n.localizeAuditItem(sid, it),
    });
    renderMobileItems(state.activeManifest);
  }

  showToast(i18n.t(persona === 'rider' ? 'toast.riderMode' : 'toast.consumerMode'));
}

async function setSceneGroup(group) {
  state.sceneGroup = group;
  renderScenePills();
  const list = filteredCatalog();
  if (list.length > 0) await loadSceneById(list[0].scene_id);
}

async function renderManifest(manifest, lodTier = state.activeLod) {
  state.activeManifest = manifest;
  state.activeLod = lodTier;

  document.querySelectorAll('#lod-buttons .seg-btn, #mobile-lod-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.lod === lodTier);
  });
  document.querySelectorAll('#lighting-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.lighting === manifest.lighting);
  });

  renderStoreCard(manifest);
  syncLeftPaneVisibility(manifest);
  renderScenePills();

  if (isRealPortalManifest(manifest)) {
    await selectPortalStation(state.activePortalIndex || 0);
    return;
  }

  const metrics = await engine.loadSceneManifest(manifest, lodTier, resolveAssetUrl);
  updateTelemetryCards(metrics, manifest);
  renderWaypointList(manifest);
  renderAuditList(manifest);
  renderSourceKeyframes(manifest);
  updateMobileSheet(manifest);

  engine.setStoreOverlays(manifest, state.activePersona, handlePinClick, {
    localizeWaypoint: (sid, wp) => i18n.localizeWaypoint(sid, wp),
    localizeAuditItem: (sid, it) => i18n.localizeAuditItem(sid, it),
  });
  engine.setOverlaysVisible(state.pinsVisible);
  applyPanelState();
  syncOfflineUi();
  syncDeepLinkQuery();
}

async function loadSceneById(sceneId, lodOverride = null) {
  stopWalkthrough();
  updateWalkBanner(null);
  state.selectedObjectId = null;
  state.activeWaypointStep = null;
  state.activeAuditId = null;
  state.activePortalIndex = 0;
  document.getElementById('inspector-body').textContent = i18n.t('panel.inspectorDefault');
  document.getElementById('btn-download-glb').disabled = true;

  const entry = state.catalog.find((s) => s.scene_id === sceneId);
  if (entry) state.sceneGroup = isRealVideoScene(entry) ? 'real' : 'synthetic';

  let url = entry?.manifest_url ? `./${entry.manifest_url}` : `./scenes/${sceneId}/scene.json`;
  if (state.workerLive && state.workerUrl) {
    url = `${state.workerUrl.replace(/\/$/, '')}/api/v1/scenes/${sceneId}`;
  }
  const resp = await fetch(url);
  const manifest = await resp.json();
  let defaultLod = lodOverride;
  if (!defaultLod) {
    if (offlinePwa.isOffline && offlinePwa.getStoreMeta(sceneId)) {
      defaultLod = state.activeLod === 'mid' ? 'mid' : 'low';
    } else {
      defaultLod =
        manifest.scene_type === 'real_video_architecture'
          ? (state.activeLod || 'high')
          : (state.activePersona === 'rider' ? 'mid' : 'high');
    }
  }
  await renderManifest(manifest, defaultLod);
  if (!isRealPortalManifest(manifest)) engine.resetCamera(520);
}

async function probeWorker(url, silent = false) {
  const clean = url.trim().replace(/\/$/, '');
  const probeEl = document.getElementById('worker-probe-result');
  try {
    const resp = await fetch(`${clean}/health`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    state.workerUrl = clean;
    state.workerLive = true;
    state.workerDevice = data.hardware?.device_name || data.service || 'Colab GPU';
    localStorage.setItem('spatialforge_worker_url', clean);
    syncWorkerBadge();
    if (!silent && probeEl) probeEl.textContent = i18n.t('modal.connected', { device: state.workerDevice });
    return true;
  } catch (err) {
    state.workerLive = false;
    state.workerDevice = '';
    syncWorkerBadge();
    if (!silent && probeEl) probeEl.textContent = i18n.t('modal.unreachable', { msg: err.message });
    return false;
  }
}

async function bootstrapCatalog() {
  if (state.workerUrl) await probeWorker(state.workerUrl, true);
  try {
    const catalogUrl = state.workerLive
      ? `${state.workerUrl.replace(/\/$/, '')}/api/v1/scenes`
      : './scenes/catalog.json';
    const resp = await fetch(catalogUrl);
    const data = await resp.json();
    state.catalog = data.scenes || [];
  } catch {
    const resp = await fetch('./scenes/catalog.json');
    const data = await resp.json();
    state.catalog = data.scenes || [];
  }
  const hasReal = state.catalog.some((s) => isRealVideoScene(s));
  const deepScene = initialDeepLink.scene && state.catalog.find((s) => s.scene_id === initialDeepLink.scene);
  if (deepScene) {
    state.sceneGroup = isRealVideoScene(deepScene) ? 'real' : 'synthetic';
    renderScenePills();
    const initialLod = state.lodExplicitFromLink ? state.activeLod : null;
    await loadSceneById(deepScene.scene_id, initialLod);
    if (initialDeepLink.mode) {
      document.querySelectorAll('#persona-buttons .seg-btn, #mobile-persona-buttons .seg-btn').forEach((b) => {
        b.classList.toggle('active', b.dataset.persona === state.activePersona);
      });
      syncLeftPaneVisibility(state.activeManifest);
    }
    if (initialDeepLink.step && state.activeManifest?.navigation_route?.waypoints) {
      const wp = state.activeManifest.navigation_route.waypoints.find((w) => w.step_index === initialDeepLink.step);
      if (wp) focusWaypoint(wp, false);
    }
  } else {
    state.sceneGroup = hasReal ? 'real' : 'synthetic';
    renderScenePills();
    const initialList = filteredCatalog();
    if (initialList.length > 0) await loadSceneById(initialList[0].scene_id, state.lodExplicitFromLink ? state.activeLod : null);
  }
  if (offlinePwa.isOffline) showToast(i18n.t('pwa.offlineBanner'));
}

async function runLiveGeneration(prompt) {
  if (!prompt.trim()) return;
  if (!state.workerLive || !state.workerUrl) {
    showToast(i18n.t('toast.workerOffline'));
    setModalTab('worker');
    document.getElementById('worker-modal').classList.remove('hidden');
    return;
  }
  const wrap = document.getElementById('sse-progress-wrap');
  const badge = document.getElementById('sse-phase-badge');
  const msgEl = document.getElementById('sse-message');
  const fill = document.getElementById('sse-progress-fill');
  wrap.classList.remove('hidden');

  try {
    const resp = await fetch(`${state.workerUrl}/api/v1/generate`, {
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
          state.catalog.unshift({
            scene_id: ev.scene.scene_id,
            scene_type: 'synthetic_store',
            title: ev.scene.title,
            prompt: ev.scene.prompt,
            lighting: ev.scene.lighting,
          });
          await renderManifest(ev.scene, state.activeLod);
          showToast(i18n.t('toast.reconstructed', { title: ev.scene.title }));
        }
      }
    }
  } catch (err) {
    showToast(i18n.t('toast.streamError', { msg: err.message }));
  }
}

function refreshLocalizedViews() {
  i18n.applyDom(document);
  syncThemeButtonLabels(themeManager.isLight);
  syncPinsButtonLabels();
  syncVoiceButtons();
  syncOfflineUi();
  syncWorkerBadge();
  renderScenePills();
  if (state.activeManifest) {
    renderStoreCard(state.activeManifest);
    renderWaypointList(state.activeManifest);
    renderAuditList(state.activeManifest);
    renderSourceKeyframes(state.activeManifest);
    updateMobileSheet(state.activeManifest);
    if (!isRealPortalManifest(state.activeManifest)) {
      engine.setStoreOverlays(state.activeManifest, state.activePersona, handlePinClick, {
        localizeWaypoint: (sid, wp) => i18n.localizeWaypoint(sid, wp),
        localizeAuditItem: (sid, it) => i18n.localizeAuditItem(sid, it),
      });
    }
    const suffix = state.activeLod.charAt(0).toUpperCase() + state.activeLod.slice(1);
    const keyPrefix = isRealPortalManifest(state.activeManifest) ? 'panel.policyPortal' : 'panel.policy';
    document.getElementById('lod-policy-note').textContent = i18n.t(`${keyPrefix}${suffix}`);
    syncDeepLinkQuery();
  }
  document.getElementById('inspector-body').textContent = i18n.t('panel.inspectorDefault');
}

i18n.onChange(() => refreshLocalizedViews());

// --- Wire Controls ---
document.querySelectorAll('#scene-group-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => setSceneGroup(btn.dataset.group);
});

document.querySelectorAll('#persona-buttons .seg-btn, #mobile-persona-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => setPersona(btn.dataset.persona, true);
});

function toggleWalkthrough() {
  if (state.walking) {
    stopWalkthrough();
    return;
  }
  const route = state.activeManifest?.navigation_route;
  if (!route) return;
  state.walking = true;
  updateWalkButtonLabel();
  engine.sequencer.startRiderWalkthrough(
    route,
    (payload) => updateWalkBanner(payload),
    () => {
      state.walking = false;
      updateWalkButtonLabel();
      showToast(i18n.t('toast.arrived', { label: route.pickup_label }));
    },
    10000,
  );
}

document.getElementById('btn-start-walk').onclick = toggleWalkthrough;
document.getElementById('btn-mobile-walk').onclick = toggleWalkthrough;

document.querySelectorAll('#lod-buttons .seg-btn, #mobile-lod-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => {
    if (state.activeManifest) renderManifest(state.activeManifest, btn.dataset.lod);
  };
});

document.querySelectorAll('#lighting-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => {
    const preset = btn.dataset.lighting;
    engine.applyEnvironment(preset, themeManager.isLight);
    document.querySelectorAll('#lighting-buttons .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.lighting === preset);
    });
  };
});

document.getElementById('btn-theme-toggle').onclick = () => themeManager.toggleTheme();
document.getElementById('btn-mobile-theme').onclick = () => themeManager.toggleTheme();
document.getElementById('btn-lang-toggle').onclick = () => i18n.cycleLang();
document.getElementById('btn-mobile-lang').onclick = () => i18n.cycleLang();

function togglePins() {
  state.pinsVisible = !state.pinsVisible;
  engine.setOverlaysVisible(state.pinsVisible);
  syncPinsButtonLabels();
  showToast(i18n.t(state.pinsVisible ? 'toast.pinsOn' : 'toast.pinsOff'));
}
document.getElementById('btn-pins-toggle').onclick = togglePins;
document.getElementById('btn-mobile-pins').onclick = togglePins;

document.getElementById('btn-collapse-left').onclick = () => setLeftPanelOpen(false);
document.getElementById('btn-collapse-right').onclick = () => setRightPanelOpen(false);
document.getElementById('btn-reopen-left').onclick = () => setLeftPanelOpen(true);
document.getElementById('btn-reopen-right').onclick = () => setRightPanelOpen(true);

document.getElementById('btn-mobile-preview').onclick = () => {
  setDeviceMode(state.deviceMode === 'desktop' ? 'ios' : 'desktop');
};
document.querySelectorAll('#device-switch-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => setDeviceMode(btn.dataset.device);
});
document.getElementById('btn-mobile-sheet-toggle').onclick = () => {
  setMobileSheetExpanded(!state.mobileSheetExpanded);
};

document.getElementById('btn-hud-toggle').onclick = () => {
  const hidden = themeManager.toggleHud();
  engine.setOverlaysVisible(!hidden && state.pinsVisible);
  document.getElementById('btn-hud-restore').classList.toggle('hidden', !hidden);
};
document.getElementById('btn-hud-restore').onclick = () => {
  themeManager.setHudHidden(false);
  engine.setOverlaysVisible(state.pinsVisible);
  document.getElementById('btn-hud-restore').classList.add('hidden');
};

window.addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
  const k = e.key.toLowerCase();
  if (k === 'h') {
    const hidden = themeManager.toggleHud();
    engine.setOverlaysVisible(!hidden && state.pinsVisible);
    document.getElementById('btn-hud-restore').classList.toggle('hidden', !hidden);
  } else if (e.key === '[') {
    setLeftPanelOpen(!state.leftPanelOpen);
  } else if (e.key === ']') {
    setRightPanelOpen(!state.rightPanelOpen);
  }
});

document.getElementById('btn-reset-cam').onclick = () => {
  stopWalkthrough();
  updateWalkBanner(null);
  engine.resetCamera();
};
document.getElementById('btn-toggle-wireframe').onclick = () => engine.toggleWireframe();
document.getElementById('btn-toggle-tour').onclick = () => {
  stopWalkthrough();
  updateWalkBanner(null);
  const active = engine.sequencer.toggle();
  document.getElementById('btn-toggle-tour').classList.toggle('active', active);
};

document.getElementById('btn-focus').onclick = () => {
  const q = document.getElementById('command-input').value;
  if (!q.trim()) return;
  const lower = q.toLowerCase();
  const audits = state.activeManifest?.kitchen_audit || [];
  const auditMatch = audits.find(
    (a) =>
      a.area_name.toLowerCase().includes(lower) ||
      (lower.includes('kitchen') && a.area_name.includes('明厨')) ||
      (lower.includes('后厨') && a.area_name.includes('明厨')) ||
      (lower.includes('取餐') && a.area_name.includes('取餐')) ||
      (lower.includes('冷链') && a.area_name.includes('冷链')),
  );
  if (auditMatch && state.activePersona === 'consumer') {
    inspectAuditItem(auditMatch);
    const aLoc = i18n.localizeAuditItem(state.activeManifest?.scene_id, auditMatch);
    showToast(i18n.t('toast.auditLocated', { name: aLoc.areaName, score: auditMatch.score }));
    return;
  }
  const hit = resolveSpatialFocus(state.activeManifest, q);
  if (hit) {
    selectAndFocusObject(hit.object);
    showToast(i18n.t('toast.located', { name: i18n.localizeObjectName(state.activeManifest?.scene_id, hit.object) }));
  }
};

document.getElementById('btn-generate').onclick = () => {
  runLiveGeneration(document.getElementById('command-input').value);
};
document.getElementById('command-input').addEventListener('keydown', (e) => {
  if (e.key === 'Enter') document.getElementById('btn-focus').click();
});

document.getElementById('btn-worker-modal').onclick = () => {
  document.getElementById('worker-url-input').value = state.workerUrl;
  setModalTab('studio');
  document.getElementById('worker-modal').classList.remove('hidden');
};
document.getElementById('btn-close-modal').onclick = () => {
  document.getElementById('worker-modal').classList.add('hidden');
};
document.querySelectorAll('#modal-tab-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => setModalTab(btn.dataset.modalTab);
});
document.querySelectorAll('#studio-preset-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => loadStudioPreset(btn.dataset.archetype);
});
['bp-store-name', 'bp-signage', 'bp-floor', 'bp-pickup', 'bp-color', 'bp-waypoints'].forEach((id) => {
  document.getElementById(id)?.addEventListener('input', () => syncStudioCommand());
});
document.getElementById('btn-bp-pick-video')?.addEventListener('click', () => {
  document.getElementById('bp-video-file')?.click();
});
document.getElementById('bp-video-file')?.addEventListener('change', (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  state.studioVideoName = file.name;
  const nameEl = document.getElementById('bp-video-name');
  if (nameEl) nameEl.textContent = `${file.name} (${(file.size / (1024 * 1024)).toFixed(1)} MB)`;
  syncStudioCommand();
});
document.getElementById('btn-bp-validate')?.addEventListener('click', () => validateStudioBlueprint());
document.getElementById('btn-bp-export')?.addEventListener('click', () => {
  const bp = collectStudioBlueprint();
  const blob = new Blob([JSON.stringify(bp, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `blueprint_${bp.scene_id}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
  showToast(i18n.t('studio.exportedJson'));
});
document.getElementById('btn-bp-copy-cmd')?.addEventListener('click', async () => {
  const cmd = document.getElementById('bp-onboard-cmd')?.value || '';
  if (cmd) {
    await copyTextToClipboard(cmd);
    showToast(i18n.t('studio.copiedCmd'));
  }
});

// Share & Offline QR Poster Modal Controls
document.getElementById('btn-share-modal')?.addEventListener('click', openShareModal);
document.getElementById('btn-mobile-share')?.addEventListener('click', openShareModal);
document.getElementById('btn-close-share')?.addEventListener('click', () => {
  document.getElementById('share-modal')?.classList.add('hidden');
});
document.getElementById('btn-copy-deeplink')?.addEventListener('click', async () => {
  const val = document.getElementById('share-deeplink-input')?.value || buildCurrentDeepLink();
  await copyTextToClipboard(val);
  showToast(i18n.t('share.copiedToast'));
});
document.getElementById('btn-download-poster')?.addEventListener('click', () => {
  const canvas = document.getElementById('qr-poster-canvas');
  if (!canvas) return;
  const a = document.createElement('a');
  a.href = canvas.toDataURL('image/png');
  a.download = `spatialforge_${state.activeManifest?.scene_id || 'store'}_qr.png`;
  a.click();
  showToast(i18n.t('share.downloadedToast'));
});

// Offline Store Pack Controls
document.getElementById('btn-cache-store')?.addEventListener('click', () => cacheCurrentStore());
document.getElementById('btn-mobile-cache')?.addEventListener('click', () => cacheCurrentStore());
document.getElementById('btn-clear-store')?.addEventListener('click', async () => {
  if (!state.activeManifest?.scene_id) return;
  await offlinePwa.clearStorePack(state.activeManifest.scene_id);
  showToast(i18n.t('pwa.clearedToast'));
});

// Rider Field Navigation Controls (Recenter + Voice)
document.getElementById('btn-rider-recenter')?.addEventListener('click', recenterToCurrentLandmark);
document.getElementById('btn-mobile-recenter')?.addEventListener('click', recenterToCurrentLandmark);
const toggleVoice = () => {
  state.voiceEnabled = !state.voiceEnabled;
  if (!state.voiceEnabled && typeof window !== 'undefined' && 'speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
  syncVoiceButtons();
};
document.getElementById('btn-rider-voice')?.addEventListener('click', toggleVoice);
document.getElementById('btn-mobile-voice')?.addEventListener('click', toggleVoice);

document.getElementById('btn-connect-worker').onclick = async () => {
  if (await probeWorker(document.getElementById('worker-url-input').value)) {
    await bootstrapCatalog();
    document.getElementById('worker-modal').classList.add('hidden');
  }
};
document.getElementById('btn-disconnect-worker').onclick = async () => {
  state.workerUrl = '';
  state.workerLive = false;
  state.workerDevice = '';
  localStorage.removeItem('spatialforge_worker_url');
  syncWorkerBadge();
  await bootstrapCatalog();
  document.getElementById('worker-modal').classList.add('hidden');
};

window.__SPATIALFORGE__ = {
  engine,
  themeManager,
  i18n,
  offlinePwa,
  loadSceneById,
  setSceneGroup,
  focusKeyframe: focusSourceKeyframe,
  setCamera: (x, y, z, tx, ty, tz) => {
    engine.cameraAnim = null;
    engine.camera.position.set(x, y, z);
    engine.controls.target.set(tx, ty, tz);
    engine.controls.update();
  },
  selectPortal: selectPortalStation,
  setPersona,
  setLod: (tier) => state.activeManifest && renderManifest(state.activeManifest, tier),
  setLang: (lang) => i18n.setLang(lang),
  setLeftPanelOpen,
  setRightPanelOpen,
  setDeviceMode,
  setMobileSheetExpanded,
  openShareModal,
  openStudioModal: (tab = 'studio') => {
    setModalTab(tab);
    document.getElementById('worker-modal')?.classList.remove('hidden');
  },
  loadStudioPreset,
  validateStudioBlueprint,
  cacheCurrentStore,
  toggleStepArrived,
  recenterToCurrentLandmark,
  buildCurrentDeepLink,
  setWalkProgress: (u) => {
    const route = state.activeManifest?.navigation_route;
    if (!route) return null;
    stopWalkthrough();
    return engine.sequencer.setWalkthroughProgress(u, route, (payload) => updateWalkBanner(payload));
  },
  inspectAudit: (index = 0) => {
    const item = state.activeManifest?.kitchen_audit?.[index];
    if (item) inspectAuditItem(item);
    return item?.area_name || null;
  },
  setTourProgress: (u) => engine.sequencer.setProgress(u),
  setTheme: (isLight) => {
    themeManager.setLight(isLight);
    syncThemeButtonLabels(isLight);
    if (state.activeManifest) engine.applyEnvironment(state.activeManifest.lighting, isLight);
  },
  setPinsVisible: (visible) => {
    state.pinsVisible = Boolean(visible);
    engine.setOverlaysVisible(state.pinsVisible);
    syncPinsButtonLabels();
  },
  setHudHidden: (hidden) => {
    themeManager.setHudHidden(hidden);
    engine.setOverlaysVisible(!hidden && state.pinsVisible);
    document.getElementById('btn-hud-restore').classList.toggle('hidden', !hidden);
  },
};

loadStudioPreset('urban_village_street');
refreshLocalizedViews();
applyPanelState();
setDeviceMode(state.deviceMode);
offlinePwa.registerServiceWorker();
bootstrapCatalog();
