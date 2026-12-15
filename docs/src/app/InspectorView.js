/**
 * Left/Right Inspector, Store Card, Source Keyframes & Mobile Sheet View Renderer.
 */

import * as THREE from 'three';
import { resolveSpatialFocus } from '../engine/SpatialFocus.js';
import { isRealPortalManifest } from './DeepLink.js';

export class InspectorView {
  constructor({ store, engine, i18n, resolveAssetUrl }) {
    this.store = store;
    this.engine = engine;
    this.i18n = i18n;
    this.resolveAssetUrl = resolveAssetUrl;
    this.handlers = {
      onSelectScene: () => {},
      onFocusWaypoint: () => {},
      onToggleStepArrived: () => {},
      onStopWalkthrough: () => {},
      onUpdateWalkBanner: () => {},
      onUpdateWalkButtonLabel: () => {},
      onUpdateRiderProgress: () => {},
    };
  }

  bindHandlers(handlers) {
    Object.assign(this.handlers, handlers);
  }

  showToast(msg) {
    const el = document.getElementById('focus-toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.remove('hidden');
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => el.classList.add('hidden'), 3600);
  }

  syncThemeButtonLabels(isLight) {
    const label = this.i18n.t(isLight ? 'nav.themeDark' : 'nav.themeLight');
    const deskBtn = document.getElementById('btn-theme-toggle');
    const mobBtn = document.getElementById('btn-mobile-theme');
    if (deskBtn) deskBtn.textContent = label;
    if (mobBtn) mobBtn.textContent = label;
  }

  syncPinsButtonLabels() {
    const pinsVisible = this.store.state.pinsVisible;
    const label = this.i18n.t(pinsVisible ? 'nav.pinsClean' : 'nav.pinsShow');
    ['btn-pins-toggle', 'btn-mobile-pins'].forEach((id) => {
      const btn = document.getElementById(id);
      if (!btn) return;
      btn.classList.toggle('active', pinsVisible);
      btn.textContent = label;
    });
  }

  syncWorkerBadge() {
    const { workerLive, workerDevice } = this.store.state;
    const badge = document.getElementById('worker-badge');
    const textEl = document.getElementById('worker-badge-text');
    if (!badge || !textEl) return;
    badge.className = `status-pill ${workerLive ? 'status-live' : 'status-offline'}`;
    textEl.textContent = workerLive ? (workerDevice || 'Colab GPU') : this.i18n.t('nav.statusLocal');
  }

  applyPanelState() {
    const { leftPanelOpen, rightPanelOpen } = this.store.state;
    document.getElementById('panel-left')?.classList.toggle('collapsed', !leftPanelOpen);
    document.getElementById('panel-right')?.classList.toggle('collapsed', !rightPanelOpen);
    document.getElementById('btn-reopen-left')?.classList.toggle('hidden', leftPanelOpen);
    document.getElementById('btn-reopen-right')?.classList.toggle('hidden', rightPanelOpen);

    this.engine.storeOverlay.setPanelMargins(
      leftPanelOpen ? 302 : 24,
      rightPanelOpen ? 302 : 24,
      78,
      88,
    );
  }

  setDeviceMode(mode) {
    const next = this.store.setDeviceMode(mode);
    document.body.dataset.device = next;

    const isPreview = next !== 'desktop';
    document.getElementById('mobile-preview-bar')?.classList.toggle('hidden', !isPreview);
    document.getElementById('btn-mobile-preview')?.classList.toggle('active', isPreview);
    document.querySelectorAll('#device-switch-buttons .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.device === next);
    });

    const manifest = this.store.state.activeManifest;
    if (manifest && !isRealPortalManifest(manifest)) {
      this.updateMobileSheet(manifest);
    }
    requestAnimationFrame(() => this.engine.resizeToContainer());
    setTimeout(() => this.engine.resizeToContainer(), 300);
  }

  setMobileSheetExpanded(expanded) {
    const next = Boolean(expanded);
    this.store.set({ mobileSheetExpanded: next });
    document.getElementById('mobile-sheet')?.classList.toggle('expanded', next);
    document.getElementById('btn-mobile-sheet-toggle')?.setAttribute('aria-expanded', next ? 'true' : 'false');
    const hint = document.getElementById('mobile-sheet-hint');
    if (hint) hint.textContent = this.i18n.t(next ? 'mobile.detailsClose' : 'mobile.detailsOpen');
  }

  syncLeftPaneVisibility(manifest) {
    const realPortal = isRealPortalManifest(manifest);
    const persona = this.store.state.activePersona;
    document.getElementById('persona-buttons')?.classList.toggle('hidden', realPortal);
    document.getElementById('portal-pane')?.classList.toggle('hidden', !realPortal);
    document.getElementById('rider-pane')?.classList.toggle('hidden', realPortal || persona !== 'rider');
    document.getElementById('consumer-pane')?.classList.toggle('hidden', realPortal || persona !== 'consumer');
  }

  renderScenePills() {
    const { sceneGroup, activeManifest } = this.store.state;
    document.querySelectorAll('#scene-group-buttons .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.group === sceneGroup);
    });
    const list = this.store.filteredCatalog();
    const targets = [
      document.getElementById('scene-pills'),
      document.getElementById('mobile-scene-pills'),
    ];
    for (const wrap of targets) {
      if (!wrap) continue;
      wrap.innerHTML = '';
      for (const item of list) {
        const btn = document.createElement('button');
        btn.className = `pill ${activeManifest?.scene_id === item.scene_id ? 'active' : ''}`;
        btn.textContent = this.i18n.localizeCatalogName(item);
        btn.onclick = () => this.handlers.onSelectScene(item.scene_id);
        wrap.appendChild(btn);
      }
    }
  }

  renderStoreCard(manifest) {
    if (!manifest?.store_meta) return;
    const loc = this.i18n.localizeStoreMeta(manifest);
    document.getElementById('store-name-zh').textContent = loc.storeName;
    document.getElementById('store-hygiene-pill').innerHTML =
      `<span class="dot"></span>${this.i18n.t('panel.gradeScore', { grade: loc.grade, score: loc.score })}`;
    document.getElementById('store-floor-tag').textContent = loc.floorTag;
    document.getElementById('store-pickup-tag').textContent = this.i18n.t('panel.pickupTag', { code: loc.pickupCode });
    document.getElementById('store-eta-tag').textContent = `~${loc.avgSec}s`;

    const mobName = document.getElementById('m-store-name');
    const mobSub = document.getElementById('m-store-sub');
    const mobHyg = document.getElementById('m-hygiene-pill');
    if (mobName) mobName.textContent = loc.storeName;
    if (mobSub) mobSub.textContent = `${loc.floorTag} · ${loc.pickupCode}`;
    if (mobHyg) mobHyg.innerHTML = `<span class="dot"></span>${loc.grade} · ${loc.score}`;

    this.handlers.onUpdateWalkButtonLabel();
  }

  renderWaypointList(manifest) {
    const list = document.getElementById('waypoint-list');
    if (!list) return;
    list.innerHTML = '';
    const route = manifest?.navigation_route;
    if (!route) return;
    document.getElementById('route-distance-pill').textContent = `${route.total_distance_m.toFixed(1)}m`;
    const checked = this.store.getCheckedSteps(manifest.scene_id);
    const activeStep = this.store.state.activeWaypointStep;

    for (const wp of route.waypoints) {
      const wpLoc = this.i18n.localizeWaypoint(manifest.scene_id, wp);
      const isChecked = checked.has(wp.step_index);
      const div = document.createElement('div');
      div.className = `object-item ${activeStep === wp.step_index ? 'selected' : ''} ${isChecked ? 'wp-arrived' : ''}`;
      div.innerHTML = `
        <div class="wp-row">
          <button type="button" class="wp-check-btn ${isChecked ? 'checked' : ''}" title="${this.i18n.t('panel.markArrived')}" aria-pressed="${isChecked ? 'true' : 'false'}">✓</button>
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
          this.handlers.onToggleStepArrived(manifest.scene_id, wp.step_index);
        };
      }
      div.onclick = () => this.handlers.onFocusWaypoint(wp, true);
      list.appendChild(div);
    }
    this.handlers.onUpdateRiderProgress(manifest);
  }

  renderAuditList(manifest) {
    const list = document.getElementById('audit-list');
    if (!list) return;
    list.innerHTML = '';
    const items = manifest?.kitchen_audit || [];
    document.getElementById('audit-count-pill').textContent = this.i18n.t('panel.auditVerified', { count: items.length });

    for (const item of items) {
      const aLoc = this.i18n.localizeAuditItem(manifest.scene_id, item);
      const div = document.createElement('div');
      div.className = `object-item ${this.store.state.activeAuditId === item.id ? 'selected' : ''}`;
      div.innerHTML = `
        <div class="obj-name">${aLoc.areaName}<span class="audit-score-tag">${item.score}/100</span></div>
        <div class="obj-meta">${aLoc.summary}</div>
      `;
      div.onclick = () => this.inspectAuditItem(item);
      list.appendChild(div);
    }
  }

  renderSourceKeyframes(manifest) {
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
      const kLoc = this.i18n.localizeKeyframe(manifest.scene_id, kf);
      for (const container of [grid, mobRefs]) {
        if (!container) continue;
        const btn = document.createElement('button');
        btn.className = 'source-ref-btn';
        btn.innerHTML = `
          <img src="${this.resolveAssetUrl(kf.image_url)}" alt="${kLoc.label}" />
          <span>${kLoc.label}</span>
        `;
        btn.onclick = () => this.focusSourceKeyframe(idx);
        container.appendChild(btn);
      }
    });
  }

  renderMobileItems(manifest) {
    const row = document.getElementById('mobile-items-list');
    if (!row || !manifest) return;
    row.innerHTML = '';
    const { activePersona, activeWaypointStep, activeAuditId } = this.store.state;
    if (activePersona === 'rider') {
      const checked = this.store.getCheckedSteps(manifest.scene_id);
      for (const wp of manifest.navigation_route?.waypoints || []) {
        const wpLoc = this.i18n.localizeWaypoint(manifest.scene_id, wp);
        const isDone = checked.has(wp.step_index);
        const btn = document.createElement('button');
        btn.className = `mobile-chip ${activeWaypointStep === wp.step_index ? 'active' : ''}`;
        btn.textContent = isDone ? `✓ ${wpLoc.label}` : wpLoc.label;
        btn.onclick = () => this.handlers.onFocusWaypoint(wp, true);
        row.appendChild(btn);
      }
    } else {
      for (const item of manifest.kitchen_audit || []) {
        const aLoc = this.i18n.localizeAuditItem(manifest.scene_id, item);
        const btn = document.createElement('button');
        btn.className = `mobile-chip ${activeAuditId === item.id ? 'active' : ''}`;
        btn.textContent = `${aLoc.areaName} · ${item.score}`;
        btn.onclick = () => this.inspectAuditItem(item);
        row.appendChild(btn);
      }
    }
  }

  updateMobileSheet(manifest) {
    if (!manifest) return;
    this.renderMobileItems(manifest);
    const { activePersona, activeLod } = this.store.state;
    document.querySelectorAll('#mobile-persona-buttons .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.persona === activePersona);
    });
    document.querySelectorAll('#mobile-lod-buttons .seg-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.lod === activeLod);
    });
  }

  focusSourceKeyframe(index = 0) {
    const manifest = this.store.state.activeManifest;
    const kf = manifest?.source_keyframes?.[index];
    if (!kf) return;
    this.handlers.onStopWalkthrough();

    document.querySelectorAll('.source-ref-btn').forEach((b, i) => {
      const mod = i % manifest.source_keyframes.length;
      b.classList.toggle('active', mod === index);
    });
    if (kf.target_object_id) this.engine.highlightObject(kf.target_object_id);
    if (kf.camera_position && kf.camera_target) {
      this.engine.animateCameraTo(
        new THREE.Vector3(kf.camera_position.x, kf.camera_position.y, kf.camera_position.z),
        new THREE.Vector3(kf.camera_target.x, kf.camera_target.y, kf.camera_target.z),
        680,
      );
    }
    const kLoc = this.i18n.localizeKeyframe(manifest.scene_id, kf);
    document.getElementById('inspector-body').innerHTML = `
      <strong>${kLoc.label}</strong><br/>
      ${kLoc.note}<br/>
      <span class="muted tiny"><code>${manifest.source_bvid}</code> · ${manifest.upload_date}</span>
    `;
  }

  renderPortalList(manifest) {
    const list = document.getElementById('portal-list');
    if (!list) return;
    list.innerHTML = '';
    const portals = manifest?.portals || [];
    document.getElementById('portal-shots-pill').textContent = this.i18n.t('panel.portalStations', {
      shots: manifest.detected_shots || portals.length,
      portals: portals.length,
    });
    document.getElementById('portal-source-note').textContent =
      `${manifest.upload_date || '2026'} · ${manifest.benchmark?.reconstruction_model || 'VGGT-1B'}`;

    portals.forEach((portal, idx) => {
      const div = document.createElement('div');
      div.className = `object-item ${this.store.state.activePortalIndex === idx ? 'selected' : ''}`;
      div.innerHTML = `
        <div class="portal-card">
          <img class="portal-thumb" src="${this.resolveAssetUrl(portal.source_frame_url)}" alt="${portal.label}" />
          <div style="min-width:0;flex:1">
            <div class="obj-name">${portal.label}<span class="audit-score-tag">${portal.hygiene_score}</span></div>
            <div class="obj-meta">${portal.instruction}</div>
          </div>
        </div>
      `;
      div.onclick = () => this.selectPortalStation(idx);
      list.appendChild(div);
    });
  }

  async selectPortalStation(index = 0) {
    const manifest = this.store.state.activeManifest;
    if (!isRealPortalManifest(manifest)) return;
    const clamped = Math.max(0, Math.min(manifest.portals.length - 1, index));
    this.store.set({ activePortalIndex: clamped });
    const portal = manifest.portals[clamped];

    this.renderPortalList(manifest);
    const activeLod = this.store.state.activeLod;
    const metrics = await this.engine.loadPortalSlice(manifest, portal, activeLod, this.resolveAssetUrl);
    this.updateTelemetryCards(metrics, manifest);

    const lod = portal.lods[activeLod] || portal.lods.high;
    document.getElementById('inspector-body').innerHTML = `
      <strong>${portal.label} · ${portal.hygiene_score}/100</strong><br/>
      ${portal.summary}<br/>
      <code>${(lod.triangles || 0).toLocaleString()}</code> tris · ${(lod.size_bytes / 1024).toFixed(1)} KB
    `;
  }

  updateTelemetryCards(metrics, manifest) {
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

    const activeLod = this.store.state.activeLod;
    const keyPrefix = isRealPortalManifest(manifest) ? 'panel.policyPortal' : 'panel.policy';
    const suffix = activeLod.charAt(0).toUpperCase() + activeLod.slice(1);
    document.getElementById('lod-policy-note').textContent = this.i18n.t(`${keyPrefix}${suffix}`);
  }

  inspectAuditItem(item) {
    this.handlers.onStopWalkthrough();
    this.handlers.onUpdateWalkBanner(null);
    const manifest = this.store.state.activeManifest;
    const activeLod = this.store.state.activeLod;
    this.store.set({ activeAuditId: item.id });
    this.engine.storeOverlay.setActiveAudit(item.id);
    this.renderAuditList(manifest);
    this.renderMobileItems(manifest);

    if (item.target_object_id) this.engine.highlightObject(item.target_object_id);
    this.engine.animateCameraTo(
      new THREE.Vector3(item.camera_position.x, item.camera_position.y, item.camera_position.z),
      new THREE.Vector3(item.position.x, item.position.y, item.position.z),
      680,
    );

    const aLoc = this.i18n.localizeAuditItem(manifest?.scene_id, item);
    const obj = manifest?.objects.find((o) => o.id === item.target_object_id);
    const lod = obj ? obj.lods[activeLod] || obj.lods.high : null;
    document.getElementById('inspector-body').innerHTML = `
      <strong>${aLoc.areaName} · ${item.score}/100</strong><br/>
      ${aLoc.summary}<br/>
      ${this.i18n.t('panel.verifiedAt')}<code>${item.inspected_at}</code>${lod ? ` · ${lod.triangles.toLocaleString()} tris` : ''}
    `;

    this._bindDownloadButton(obj, lod, activeLod);
  }

  selectAndFocusObject(obj) {
    this.handlers.onStopWalkthrough();
    const manifest = this.store.state.activeManifest;
    const activeLod = this.store.state.activeLod;
    this.store.set({ selectedObjectId: obj.id });
    this.engine.highlightObject(obj.id);
    const hit = resolveSpatialFocus({ objects: [obj] }, obj.name);
    if (hit) this.engine.animateCameraTo(hit.cameraPos, hit.target);

    const lod = obj.lods[activeLod] || obj.lods.high;
    const objName = this.i18n.localizeObjectName(manifest?.scene_id, obj);
    document.getElementById('inspector-body').innerHTML = `
      <strong>${objName}</strong><br/>
      ${obj.bbox.width.toFixed(2)}×${obj.bbox.height.toFixed(2)}×${obj.bbox.depth.toFixed(2)}m<br/>
      ${activeLod.toUpperCase()} LOD: ${lod.triangles.toLocaleString()} tris · ${(lod.size_bytes / 1024).toFixed(1)} KB
    `;

    this._bindDownloadButton(obj, lod, activeLod);
  }

  _bindDownloadButton(obj, lod, activeLod) {
    const dlBtn = document.getElementById('btn-download-glb');
    if (dlBtn && obj && lod) {
      dlBtn.disabled = false;
      dlBtn.onclick = () => {
        const a = document.createElement('a');
        a.href = this.resolveAssetUrl(lod.url);
        a.download = `${obj.id}_${activeLod}.glb`;
        a.click();
      };
    }
  }
}
