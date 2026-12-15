/**
 * Scene Lifecycle, Persona Switching, Catalog Bootstrap & Search Coordinator.
 */

import { resolveSpatialFocus } from '../engine/SpatialFocus.js';
import { isRealPortalManifest, isRealVideoScene } from './DeepLink.js';

export class SceneCoordinator {
  constructor({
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
  }) {
    this.store = store;
    this.engine = engine;
    this.i18n = i18n;
    this.themeManager = themeManager;
    this.offlinePwa = offlinePwa;
    this.inspector = inspector;
    this.rider = rider;
    this.studio = studio;
    this.resolveAssetUrl = resolveAssetUrl;
    this.syncDeepLinkQuery = syncDeepLinkQuery;
    this.overlayLocalizers = {
      localizeWaypoint: (sid, wp) => this.i18n.localizeWaypoint(sid, wp),
      localizeAuditItem: (sid, it) => this.i18n.localizeAuditItem(sid, it),
    };
  }

  handlePinClick = (kind, payload) => {
    if (kind === 'waypoint') this.rider.focusWaypoint(payload);
    else if (kind === 'audit') this.inspector.inspectAuditItem(payload);
  };

  async renderManifest(manifest, lodTier = this.store.state.activeLod) {
    const state = this.store.state;
    this.store.set({ activeManifest: manifest, activeLod: lodTier });

    document.querySelectorAll('#lod-buttons .seg-btn, #mobile-lod-buttons .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.lod === lodTier);
    });
    document.querySelectorAll('#lighting-buttons .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.lighting === manifest.lighting);
    });

    this.inspector.renderStoreCard(manifest);
    this.inspector.syncLeftPaneVisibility(manifest);
    this.inspector.renderScenePills();

    if (isRealPortalManifest(manifest)) {
      await this.inspector.selectPortalStation(state.activePortalIndex || 0);
      return;
    }

    const metrics = await this.engine.loadSceneManifest(manifest, lodTier, this.resolveAssetUrl);
    this.inspector.updateTelemetryCards(metrics, manifest);
    this.inspector.renderWaypointList(manifest);
    this.inspector.renderAuditList(manifest);
    this.inspector.renderSourceKeyframes(manifest);
    this.inspector.updateMobileSheet(manifest);

    this.engine.setStoreOverlays(manifest, state.activePersona, this.handlePinClick, this.overlayLocalizers);
    this.engine.setOverlaysVisible(state.pinsVisible);
    this.inspector.applyPanelState();
    this.studio.syncOfflineUi();
    this.syncDeepLinkQuery();
  }

  async loadSceneById(sceneId, lodOverride = null) {
    const state = this.store.state;
    this.rider.stopWalkthrough();
    this.rider.updateWalkBanner(null);
    this.store.resetSceneSelection();
    document.getElementById('inspector-body').textContent = this.i18n.t('panel.inspectorDefault');
    document.getElementById('btn-download-glb').disabled = true;

    const entry = state.catalog.find((s) => s.scene_id === sceneId);
    if (entry) this.store.set({ sceneGroup: isRealVideoScene(entry) ? 'real' : 'synthetic' });

    let url = entry?.manifest_url ? `./${entry.manifest_url}` : `./scenes/${sceneId}/scene.json`;
    if (state.workerLive && state.workerUrl) {
      url = `${state.workerUrl.replace(/\/$/, '')}/api/v1/scenes/${sceneId}`;
    }
    const manifest = await (await fetch(url)).json();

    let defaultLod = lodOverride;
    if (!defaultLod) {
      if (this.offlinePwa.isOffline && this.offlinePwa.getStoreMeta(sceneId)) {
        defaultLod = state.activeLod === 'mid' ? 'mid' : 'low';
      } else {
        defaultLod = manifest.scene_type === 'real_video_architecture'
          ? (state.activeLod || 'high')
          : (state.activePersona === 'rider' ? 'mid' : 'high');
      }
    }
    await this.renderManifest(manifest, defaultLod);
    if (!isRealPortalManifest(manifest)) this.engine.resetCamera(520);
  }

  async setPersona(persona, autoSwitchLod = true) {
    const state = this.store.state;
    this.rider.stopWalkthrough();
    this.rider.updateWalkBanner(null);
    this.store.set({ activePersona: persona });

    document.querySelectorAll('#persona-buttons .seg-btn, #mobile-persona-buttons .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.persona === persona);
    });
    this.inspector.syncLeftPaneVisibility(state.activeManifest);

    const recommendedLod = state.activeManifest?.scene_type === 'real_video_architecture'
      ? state.activeLod
      : (persona === 'rider' ? 'mid' : 'high');

    if (autoSwitchLod && state.activeManifest && state.activeLod !== recommendedLod) {
      await this.renderManifest(state.activeManifest, recommendedLod);
    } else if (state.activeManifest && !isRealPortalManifest(state.activeManifest)) {
      this.engine.setStoreOverlays(state.activeManifest, persona, this.handlePinClick, this.overlayLocalizers);
      this.inspector.renderMobileItems(state.activeManifest);
    }
    this.inspector.showToast(this.i18n.t(persona === 'rider' ? 'toast.riderMode' : 'toast.consumerMode'));
  }

  async setSceneGroup(group) {
    this.store.set({ sceneGroup: group });
    this.inspector.renderScenePills();
    const list = this.store.filteredCatalog();
    if (list.length > 0) await this.loadSceneById(list[0].scene_id);
  }

  async bootstrapCatalog() {
    const state = this.store.state;
    if (state.workerUrl) await this.studio.probeWorker(state.workerUrl, true);
    try {
      const catalogUrl = state.workerLive
        ? `${state.workerUrl.replace(/\/$/, '')}/api/v1/scenes`
        : './scenes/catalog.json';
      const data = await (await fetch(catalogUrl)).json();
      this.store.set({ catalog: data.scenes || [] });
    } catch {
      const data = await (await fetch('./scenes/catalog.json')).json();
      this.store.set({ catalog: data.scenes || [] });
    }

    const deep = this.store.initialDeepLink;
    const deepScene = deep.scene && state.catalog.find((s) => s.scene_id === deep.scene);
    if (deepScene) {
      this.store.set({ sceneGroup: isRealVideoScene(deepScene) ? 'real' : 'synthetic' });
      this.inspector.renderScenePills();
      await this.loadSceneById(deepScene.scene_id, state.lodExplicitFromLink ? state.activeLod : null);
      if (deep.mode) {
        document.querySelectorAll('#persona-buttons .seg-btn, #mobile-persona-buttons .seg-btn').forEach((b) => {
          b.classList.toggle('active', b.dataset.persona === state.activePersona);
        });
        this.inspector.syncLeftPaneVisibility(state.activeManifest);
      }
      if (deep.step && state.activeManifest?.navigation_route?.waypoints) {
        const wp = state.activeManifest.navigation_route.waypoints.find((w) => w.step_index === deep.step);
        if (wp) this.rider.focusWaypoint(wp, false);
      }
    } else {
      this.store.set({ sceneGroup: state.catalog.some((s) => isRealVideoScene(s)) ? 'real' : 'synthetic' });
      this.inspector.renderScenePills();
      const initialList = this.store.filteredCatalog();
      if (initialList.length > 0) {
        await this.loadSceneById(initialList[0].scene_id, state.lodExplicitFromLink ? state.activeLod : null);
      }
    }
    if (this.offlinePwa.isOffline) this.inspector.showToast(this.i18n.t('pwa.offlineBanner'));
  }

  refreshLocalizedViews() {
    const state = this.store.state;
    this.i18n.applyDom(document);
    this.inspector.syncThemeButtonLabels(this.themeManager.isLight);
    this.inspector.syncPinsButtonLabels();
    this.rider.syncVoiceButtons();
    this.studio.syncOfflineUi();
    this.inspector.syncWorkerBadge();
    this.inspector.renderScenePills();
    if (state.activeManifest) {
      this.inspector.renderStoreCard(state.activeManifest);
      this.inspector.renderWaypointList(state.activeManifest);
      this.inspector.renderAuditList(state.activeManifest);
      this.inspector.renderSourceKeyframes(state.activeManifest);
      this.inspector.updateMobileSheet(state.activeManifest);
      if (!isRealPortalManifest(state.activeManifest)) {
        this.engine.setStoreOverlays(state.activeManifest, state.activePersona, this.handlePinClick, this.overlayLocalizers);
      }
      const suffix = state.activeLod.charAt(0).toUpperCase() + state.activeLod.slice(1);
      const keyPrefix = isRealPortalManifest(state.activeManifest) ? 'panel.policyPortal' : 'panel.policy';
      document.getElementById('lod-policy-note').textContent = this.i18n.t(`${keyPrefix}${suffix}`);
      this.syncDeepLinkQuery();
    }
    document.getElementById('inspector-body').textContent = this.i18n.t('panel.inspectorDefault');
  }

  locateByQuery(query) {
    const q = (query || '').trim();
    if (!q) return;
    const state = this.store.state;
    const lower = q.toLowerCase();
    const audits = state.activeManifest?.kitchen_audit || [];
    const auditMatch = audits.find(
      (a) => a.area_name.toLowerCase().includes(lower)
        || (lower.includes('kitchen') && a.area_name.includes('明厨'))
        || (lower.includes('后厨') && a.area_name.includes('明厨'))
        || (lower.includes('取餐') && a.area_name.includes('取餐'))
        || (lower.includes('冷链') && a.area_name.includes('冷链')),
    );
    if (auditMatch && state.activePersona === 'consumer') {
      this.inspector.inspectAuditItem(auditMatch);
      const aLoc = this.i18n.localizeAuditItem(state.activeManifest?.scene_id, auditMatch);
      this.inspector.showToast(this.i18n.t('toast.auditLocated', { name: aLoc.areaName, score: auditMatch.score }));
      return;
    }
    const hit = resolveSpatialFocus(state.activeManifest, q);
    if (hit) {
      this.inspector.selectAndFocusObject(hit.object);
      this.inspector.showToast(
        this.i18n.t('toast.located', { name: this.i18n.localizeObjectName(state.activeManifest?.scene_id, hit.object) }),
      );
    }
  }
}
