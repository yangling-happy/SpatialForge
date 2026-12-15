/**
 * Reactive Application State & Lightweight Event Bus (Node-testable, zero DOM).
 */

import { VALID_DEVICES, filterCatalogByGroup, parseDeepLinkSearch } from './DeepLink.js';

const STORAGE_KEYS = {
  workerUrl: 'spatialforge_worker_url',
  leftOpen: 'spatialforge_left_open',
  rightOpen: 'spatialforge_right_open',
  checkedSteps: 'spatialforge_checked_steps_v1',
};

function createMemoryStorage() {
  const map = new Map();
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k),
  };
}

function defaultStorage() {
  if (typeof window !== 'undefined' && typeof localStorage !== 'undefined') return localStorage;
  return createMemoryStorage();
}

export class AppStore {
  constructor({ search = '', storage = defaultStorage() } = {}) {
    this.storage = storage;
    this.initialDeepLink = parseDeepLinkSearch(search);
    this.listeners = new Map();

    this.state = {
      workerUrl: this._readStorage(STORAGE_KEYS.workerUrl) || '',
      workerLive: false,
      workerDevice: '',
      catalog: [],
      sceneGroup: 'real',
      activeManifest: null,
      activePortalIndex: 0,
      activePersona: this.initialDeepLink.mode || 'rider',
      activeLod: this.initialDeepLink.lod || 'high',
      lodExplicitFromLink: Boolean(this.initialDeepLink.lod),
      pinsVisible: true,
      leftPanelOpen: this._readStorage(STORAGE_KEYS.leftOpen) !== '0',
      rightPanelOpen: this._readStorage(STORAGE_KEYS.rightOpen) !== '0',
      deviceMode: this.initialDeepLink.device || 'desktop',
      mobileSheetExpanded: false,
      selectedObjectId: null,
      activeWaypointStep: null,
      activeAuditId: null,
      walking: false,
      voiceEnabled: false,
      checkedStepsMap: this._loadCheckedStepsMap(),
      cachingInProgress: false,
      studioArchetype: 'urban_village_street',
      studioVideoName: 'path/to/store.mp4',
      studioTab: 'studio',
    };
  }

  _readStorage(key) {
    try {
      return this.storage.getItem(key);
    } catch {
      return null;
    }
  }

  _writeStorage(key, value) {
    try {
      if (value === null || value === undefined) this.storage.removeItem(key);
      else this.storage.setItem(key, String(value));
    } catch {
      // Ignore storage quota / privacy-mode errors
    }
  }

  _loadCheckedStepsMap() {
    try {
      const raw = this._readStorage(STORAGE_KEYS.checkedSteps);
      const parsed = JSON.parse(raw || '{}');
      return parsed && typeof parsed === 'object' ? parsed : {};
    } catch {
      return {};
    }
  }

  _saveCheckedStepsMap() {
    this._writeStorage(STORAGE_KEYS.checkedSteps, JSON.stringify(this.state.checkedStepsMap));
  }

  on(event, fn) {
    if (!this.listeners.has(event)) this.listeners.set(event, new Set());
    this.listeners.get(event).add(fn);
    return () => this.listeners.get(event)?.delete(fn);
  }

  emit(event, payload) {
    const fns = this.listeners.get(event);
    if (fns) {
      for (const fn of fns) fn(payload, this.state);
    }
  }

  get(key) {
    return this.state[key];
  }

  set(patch) {
    const changed = [];
    for (const [k, v] of Object.entries(patch)) {
      if (this.state[k] !== v) {
        this.state[k] = v;
        changed.push(k);
      }
    }
    if (changed.length > 0) {
      for (const k of changed) this.emit(`change:${k}`, this.state[k]);
      this.emit('change', { changed, state: this.state });
    }
    return this.state;
  }

  filteredCatalog() {
    return filterCatalogByGroup(this.state.catalog, this.state.sceneGroup);
  }

  setPanelOpen(side, open) {
    const next = Boolean(open);
    if (side === 'left') {
      this.set({ leftPanelOpen: next });
      this._writeStorage(STORAGE_KEYS.leftOpen, next ? '1' : '0');
    } else if (side === 'right') {
      this.set({ rightPanelOpen: next });
      this._writeStorage(STORAGE_KEYS.rightOpen, next ? '1' : '0');
    }
    return next;
  }

  setDeviceMode(mode) {
    const next = VALID_DEVICES.has(mode) ? mode : 'desktop';
    this.set({ deviceMode: next });
    return next;
  }

  setWorkerConnection({ url = '', live = false, device = '' }) {
    this.set({ workerUrl: url, workerLive: live, workerDevice: device });
    if (live && url) this._writeStorage(STORAGE_KEYS.workerUrl, url);
    else if (!url) this._writeStorage(STORAGE_KEYS.workerUrl, null);
  }

  getCheckedSteps(sceneId) {
    const arr = this.state.checkedStepsMap[sceneId];
    return new Set(Array.isArray(arr) ? arr : []);
  }

  toggleCheckedStep(sceneId, stepIndex) {
    if (!sceneId) return { checked: false, steps: new Set() };
    const set = this.getCheckedSteps(sceneId);
    const added = !set.has(stepIndex);
    if (added) set.add(stepIndex);
    else set.delete(stepIndex);
    this.state.checkedStepsMap[sceneId] = Array.from(set).sort((a, b) => a - b);
    this._saveCheckedStepsMap();
    this.emit('change:checkedStepsMap', { sceneId, stepIndex, added, steps: set });
    return { added, steps: set };
  }

  computeRiderProgress(manifest) {
    const route = manifest?.navigation_route;
    const wps = route?.waypoints || [];
    if (!wps.length) return { doneCount: 0, total: 0, pct: 0, remainingSec: 0, complete: false };
    const checked = this.getCheckedSteps(manifest.scene_id);
    const doneCount = wps.filter((w) => checked.has(w.step_index)).length;
    const total = wps.length;
    const pct = Math.round((doneCount / total) * 100);
    const totalSec = route.estimated_walk_sec || manifest.store_meta?.avg_pickup_sec || 25;
    const remainingSec = Math.max(0, Math.round(totalSec * (1 - doneCount / total)));
    return { doneCount, total, pct, remainingSec, complete: doneCount >= total };
  }

  resetSceneSelection() {
    this.set({
      selectedObjectId: null,
      activeWaypointStep: null,
      activeAuditId: null,
      activePortalIndex: 0,
    });
  }
}
