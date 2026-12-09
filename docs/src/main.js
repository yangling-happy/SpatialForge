import * as THREE from 'three';
import { RendererCore } from './engine/RendererCore.js?v=arch4';
import { resolveSpatialFocus } from './engine/SpatialFocus.js';
import { ThemeManager } from './ui/ThemeManager.js';

const state = {
  workerUrl: localStorage.getItem('spatialforge_worker_url') || '',
  workerLive: false,
  catalog: [],
  sceneGroup: 'real', // 'real' | 'synthetic'
  activeManifest: null,
  activePortalIndex: 0,
  activePersona: 'rider', // 'rider' | 'consumer'
  activeLod: 'high',
  pinsVisible: true,
  selectedObjectId: null,
  activeWaypointStep: null,
  activeAuditId: null,
  walking: false,
};

const themeManager = new ThemeManager((isLight) => {
  const btn = document.getElementById('btn-theme-toggle');
  if (btn) btn.textContent = isLight ? 'Dark' : 'Light';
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
    document.getElementById('fps-counter').textContent = `${fps} FPS`;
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
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add('hidden'), 4200);
}

function isRealPortalManifest(manifest) {
  return manifest?.scene_type === 'real_video_portal' && Array.isArray(manifest?.portals) && manifest.portals.length > 0;
}

function updateWalkBanner(payload) {
  const banner = document.getElementById('walk-banner');
  if (!payload) {
    banner.classList.add('hidden');
    return;
  }
  banner.classList.remove('hidden');
  document.getElementById('walk-step-pill').textContent = `STEP ${payload.stepIndex}/${payload.totalSteps}`;
  document.getElementById('walk-instruction').textContent = `${payload.waypoint.label} · ${payload.waypoint.instruction}`;
  document.getElementById('walk-remaining').textContent =
    payload.remainingM <= 0.1 ? 'Arrived' : `${payload.remainingM.toFixed(1)}m left`;
  state.activeWaypointStep = payload.stepIndex;
  engine.storeOverlay.setActiveWaypoint(payload.stepIndex);
  renderWaypointList(state.activeManifest);
}

function stopWalkthrough() {
  if (state.walking) {
    engine.sequencer.stop();
    state.walking = false;
  }
  updateWalkButtonLabel();
}

function updateWalkButtonLabel() {
  const btn = document.getElementById('btn-start-walk');
  if (!btn) return;
  const meta = state.activeManifest?.store_meta;
  const code = meta?.pickup_window_code || 'Pickup';
  const sec = meta?.avg_pickup_sec || 20;
  btn.textContent = state.walking
    ? 'Stop Rider Walkthrough'
    : `Walk Route to Pickup ${code} (~${sec}s)`;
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

function renderScenePills() {
  document.querySelectorAll('#scene-group-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.group === state.sceneGroup);
  });

  const wrap = document.getElementById('scene-pills');
  wrap.innerHTML = '';
  for (const item of filteredCatalog()) {
    const btn = document.createElement('button');
    btn.className = `pill ${state.activeManifest?.scene_id === item.scene_id ? 'active' : ''}`;
    btn.textContent = item.short_name || item.title.replace(/^\[实拍3D\]\s*/, '');
    btn.onclick = () => loadSceneById(item.scene_id);
    wrap.appendChild(btn);
  }
}

function renderSourceKeyframes(manifest) {
  const sec = document.getElementById('source-refs-section');
  const grid = document.getElementById('source-refs-grid');
  const refs = manifest?.source_keyframes || [];
  if (refs.length === 0) {
    sec.classList.add('hidden');
    grid.innerHTML = '';
    return;
  }
  sec.classList.remove('hidden');
  document.getElementById('source-bvid-pill').textContent = manifest.source_bvid || 'Bilibili';
  grid.innerHTML = '';

  refs.forEach((kf, idx) => {
    const btn = document.createElement('button');
    btn.className = 'source-ref-btn';
    btn.innerHTML = `
      <img src="${resolveAssetUrl(kf.image_url)}" alt="${kf.label}" />
      <span>${kf.label}</span>
    `;
    btn.onclick = () => focusSourceKeyframe(idx);
    grid.appendChild(btn);
  });
}

function focusSourceKeyframe(index = 0) {
  const manifest = state.activeManifest;
  const refs = manifest?.source_keyframes || [];
  const kf = refs[index];
  if (!kf) return;
  stopWalkthrough();

  document.querySelectorAll('#source-refs-grid .source-ref-btn').forEach((b, i) => {
    b.classList.toggle('active', i === index);
  });
  if (kf.target_object_id) {
    engine.highlightObject(kf.target_object_id);
  }
  if (kf.camera_position && kf.camera_target) {
    engine.animateCameraTo(
      new THREE.Vector3(kf.camera_position.x, kf.camera_position.y, kf.camera_position.z),
      new THREE.Vector3(kf.camera_target.x, kf.camera_target.y, kf.camera_target.z),
      680,
    );
  }
  document.getElementById('inspector-body').innerHTML = `
    <strong>${kf.label}</strong><br/>
    ${kf.vlm_note}<br/>
    <span class="muted tiny">Source: <code>${manifest.source_bvid}</code> (${manifest.upload_date}) · Colab Qwen2.5-VL + Hunyuan3D-2</span>
  `;
}

function renderStoreCard(manifest) {
  const meta = manifest.store_meta;
  if (!meta) return;
  document.getElementById('store-name-zh').textContent = meta.store_name_zh || meta.store_name;
  document.getElementById('store-hygiene-pill').innerHTML =
    `<span class="dot"></span>${meta.hygiene_grade} · ${meta.hygiene_score}`;
  document.getElementById('store-floor-tag').textContent = meta.floor_tag;
  document.getElementById('store-pickup-tag').textContent = `Pickup ${meta.pickup_window_code}`;
  document.getElementById('store-eta-tag').textContent = `~${meta.avg_pickup_sec}s`;
  updateWalkButtonLabel();
}

function renderWaypointList(manifest) {
  const list = document.getElementById('waypoint-list');
  list.innerHTML = '';
  const route = manifest?.navigation_route;
  if (!route) return;
  document.getElementById('route-distance-pill').textContent = `${route.total_distance_m.toFixed(1)}m`;

  for (const wp of route.waypoints) {
    const div = document.createElement('div');
    div.className = `object-item ${state.activeWaypointStep === wp.step_index ? 'selected' : ''}`;
    div.innerHTML = `
      <div class="obj-name">${wp.label}</div>
      <div class="obj-meta">${wp.distance_from_start_m.toFixed(1)}m · ${wp.instruction}</div>
    `;
    div.onclick = () => focusWaypoint(wp);
    list.appendChild(div);
  }
}

function renderAuditList(manifest) {
  const list = document.getElementById('audit-list');
  list.innerHTML = '';
  const items = manifest?.kitchen_audit || [];
  document.getElementById('audit-count-pill').textContent = `${items.length} verified`;

  for (const item of items) {
    const div = document.createElement('div');
    div.className = `object-item ${state.activeAuditId === item.id ? 'selected' : ''}`;
    div.innerHTML = `
      <div class="obj-name">${item.area_name}<span class="audit-score-tag">${item.score}/100</span></div>
      <div class="obj-meta">${item.summary}</div>
    `;
    div.onclick = () => inspectAuditItem(item);
    list.appendChild(div);
  }
}

function renderPortalList(manifest) {
  const list = document.getElementById('portal-list');
  list.innerHTML = '';
  const portals = manifest?.portals || [];
  document.getElementById('portal-shots-pill').textContent = `${manifest.detected_shots || portals.length} shots → ${portals.length} 3D`;
  const recModel = manifest.benchmark?.reconstruction_model || 'Meta VGGT-1B';
  const recGpu = manifest.benchmark?.gpu || 'Colab GPU';
  document.getElementById('portal-source-note').textContent =
    `Bilibili ${manifest.upload_date || '2026'} · ${recModel} (${recGpu}) · 点击站点传送`;

  portals.forEach((portal, idx) => {
    const div = document.createElement('div');
    div.className = `object-item ${state.activePortalIndex === idx ? 'selected' : ''}`;
    const landmarksHtml = (portal.vlm_landmarks || [])
      .slice(0, 3)
      .map((l) => `<span class="landmark-chip">${l}</span>`)
      .join('');
    div.innerHTML = `
      <div class="portal-card">
        <img class="portal-thumb" src="${resolveAssetUrl(portal.source_frame_url)}" alt="${portal.label}" />
        <div style="min-width:0;flex:1">
          <div class="obj-name">${portal.label}<span class="audit-score-tag">${portal.hygiene_score}</span></div>
          <div class="obj-meta">${portal.instruction}</div>
          <div class="landmark-chips">${landmarksHtml}</div>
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

  // Update floating navigation banner with real portal step guidance
  const banner = document.getElementById('walk-banner');
  banner.classList.remove('hidden');
  document.getElementById('walk-step-pill').textContent = `PORTAL ${portal.step_index}/${manifest.portals.length}`;
  document.getElementById('walk-instruction').textContent = `${portal.label} · ${portal.instruction}`;
  const isVggt = Boolean(portal.camera_trajectory && portal.camera_trajectory.length >= 2);
  document.getElementById('walk-remaining').textContent = isVggt
    ? `${portal.num_input_frames || 8}f VGGT · ${portal.depth_inference_ms || 0}ms`
    : `${portal.depth_inference_ms || 120}ms Depth`;

  const lod = portal.lods[state.activeLod] || portal.lods.high;
  const geomLine = isVggt
    ? `VGGT-1B fused <code>${(lod.triangles || 0).toLocaleString()}</code> tris (${portal.fused_views || 3}/${portal.num_input_frames || 8} views, culled ${(portal.culled_flying_triangles || 0).toLocaleString()}) · ${(lod.size_bytes / 1024).toFixed(0)} KB`
    : `Culled <code>${(portal.culled_flying_triangles || 0).toLocaleString()}</code> flying tris · ${(lod.size_bytes / 1024).toFixed(1)} KB`;
  const depthCaption = isVggt ? 'VGGT-1B 多视角深度' : 'Depth-Anything-V2';
  document.getElementById('inspector-body').innerHTML = `
    <strong>${portal.label} · ${portal.hygiene_score}/100</strong><br/>
    ${portal.summary}<br/>
    ${geomLine}
    <div class="portal-preview-pair">
      <figure>
        <img src="${resolveAssetUrl(portal.source_frame_url)}" alt="Real RGB Frame" />
        <figcaption>实拍原帧 (脱敏)</figcaption>
      </figure>
      <figure>
        <img src="${resolveAssetUrl(portal.depth_map_url)}" alt="${depthCaption}" />
        <figcaption>${depthCaption}</figcaption>
      </figure>
    </div>
  `;

  const dlBtn = document.getElementById('btn-download-glb');
  dlBtn.disabled = false;
  dlBtn.onclick = () => {
    const a = document.createElement('a');
    a.href = resolveAssetUrl(lod.url);
    a.download = `${manifest.scene_id}_${portal.id}_${state.activeLod}.glb`;
    a.click();
  };
}

function updateTelemetryCards(metrics, manifest) {
  document.getElementById('m-triangles').textContent = metrics.totalTris.toLocaleString();
  document.getElementById('m-bytes').textContent = `${(metrics.totalBytes / 1024).toFixed(1)} KB`;
  document.getElementById('m-savings').textContent = `${metrics.savingsPct}%`;
  document.getElementById('m-load-ms').textContent = `${metrics.loadMs} ms`;
  document.getElementById('m-cache-hit').textContent = `${metrics.cacheHitPct}%`;
  document.getElementById('m-collisions').textContent = `${manifest.benchmark?.collisions_after_solver ?? 0}`;

  const policyNotes = {
    high: isRealPortalManifest(manifest)
      ? 'Colab VGGT-1B Multi-View Mesh Fusion · 3-view textured 3D & camera path.'
      : 'Consumer Open-Kitchen Mode · Full 1K–2K PBR inspection detail.',
    mid: isRealPortalManifest(manifest)
      ? 'Rider 4G/5G Balanced · 96px grid + 512px texture VGGT-1B fusion.'
      : 'Rider 4G/5G Balanced · Meshopt + Draco + 512px WebP.',
    low: isRealPortalManifest(manifest)
      ? 'Rider B1/B2 Weak Signal · Ultra-fast lightweight VGGT-1B mesh.'
      : 'Rider B1/B2 Weak Signal · Ultra-fast cellular streaming.',
  };
  document.getElementById('lod-policy-note').textContent = policyNotes[state.activeLod];
}

function focusWaypoint(wp) {
  stopWalkthrough();
  state.activeWaypointStep = wp.step_index;
  engine.storeOverlay.setActiveWaypoint(wp.step_index);
  renderWaypointList(state.activeManifest);

  const eyePos = new THREE.Vector3(wp.position.x, 1.48, wp.position.z);
  const lookAt = new THREE.Vector3(wp.look_at.x, wp.look_at.y, wp.look_at.z);
  engine.animateCameraTo(eyePos, lookAt, 640);

  const route = state.activeManifest?.navigation_route;
  const totalSteps = route?.waypoints?.length || 1;
  const remainingM = Math.max(0, (route?.total_distance_m || 0) - wp.distance_from_start_m);
  updateWalkBanner({
    stepIndex: wp.step_index,
    totalSteps,
    waypoint: wp,
    remainingM,
  });

  document.getElementById('inspector-body').innerHTML = `
    <strong>${wp.label}</strong> (${wp.zone})<br/>
    ${wp.instruction}<br/>
    Distance from entry: <code>${wp.distance_from_start_m.toFixed(1)}m</code>
  `;
}

function inspectAuditItem(item) {
  stopWalkthrough();
  updateWalkBanner(null);
  state.activeAuditId = item.id;
  engine.storeOverlay.setActiveAudit(item.id);
  renderAuditList(state.activeManifest);

  if (item.target_object_id) {
    engine.highlightObject(item.target_object_id);
  }
  const camPos = new THREE.Vector3(
    item.camera_position.x,
    item.camera_position.y,
    item.camera_position.z,
  );
  const target = new THREE.Vector3(item.position.x, item.position.y, item.position.z);
  engine.animateCameraTo(camPos, target, 680);

  const obj = state.activeManifest?.objects.find((o) => o.id === item.target_object_id);
  const lod = obj ? obj.lods[state.activeLod] || obj.lods.high : null;
  document.getElementById('inspector-body').innerHTML = `
    <strong>${item.area_name} · ${item.score}/100</strong><br/>
    ${item.summary}<br/>
    Verified: <code>${item.inspected_at}</code>${lod ? ` · ${lod.triangles.toLocaleString()} tris` : ''}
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
  if (hit) {
    engine.animateCameraTo(hit.cameraPos, hit.target);
  }

  const lod = obj.lods[state.activeLod] || obj.lods.high;
  document.getElementById('inspector-body').innerHTML = `
    <strong>${obj.name}</strong><br/>
    Support: <code>${obj.support_surface}</code> · ${obj.bbox.width.toFixed(2)}×${obj.bbox.height.toFixed(2)}×${obj.bbox.depth.toFixed(2)}m<br/>
    ${state.activeLod.toUpperCase()} LOD: ${lod.triangles.toLocaleString()} tris · ${(lod.size_bytes / 1024).toFixed(1)} KB${lod.draco_compressed ? ' · Draco' : ''}<br/>
    SHA-256: <code>${lod.sha256.slice(0, 14)}…</code>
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

  document.querySelectorAll('#persona-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.persona === persona);
  });
  syncLeftPaneVisibility(state.activeManifest);

  const recommendedLod = persona === 'rider' ? 'mid' : 'high';
  if (autoSwitchLod && state.activeManifest && state.activeLod !== recommendedLod) {
    await renderManifest(state.activeManifest, recommendedLod);
  } else if (state.activeManifest && !isRealPortalManifest(state.activeManifest)) {
    engine.setStoreOverlays(state.activeManifest, persona, handlePinClick);
  }

  if (persona === 'rider') {
    showToast('Rider Mode · 3D Floor Route active · Mid/Low LOD saves cellular data in B1/B2 malls.');
  } else {
    showToast('Consumer Mode · High LOD active · Inspect verified transparent kitchen zones.');
  }
}

async function setSceneGroup(group) {
  state.sceneGroup = group;
  renderScenePills();
  const list = filteredCatalog();
  if (list.length > 0) {
    await loadSceneById(list[0].scene_id);
  }
}

async function renderManifest(manifest, lodTier = state.activeLod) {
  state.activeManifest = manifest;
  state.activeLod = lodTier;

  document.querySelectorAll('#lod-buttons .seg-btn').forEach((b) => {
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
  engine.setStoreOverlays(manifest, state.activePersona, handlePinClick);
  engine.setOverlaysVisible(state.pinsVisible);
}

async function loadSceneById(sceneId) {
  stopWalkthrough();
  updateWalkBanner(null);
  state.selectedObjectId = null;
  state.activeWaypointStep = null;
  state.activeAuditId = null;
  state.activePortalIndex = 0;
  document.getElementById('inspector-body').innerHTML =
    'Click a 3D pin, source video frame, or architectural landmark to inspect geometry & hygiene details.';
  document.getElementById('btn-download-glb').disabled = true;

  const entry = state.catalog.find((s) => s.scene_id === sceneId);
  if (entry) {
    state.sceneGroup = isRealVideoScene(entry) ? 'real' : 'synthetic';
  }
  let url = entry?.manifest_url ? `./${entry.manifest_url}` : `./scenes/${sceneId}/scene.json`;
  if (state.workerLive && state.workerUrl) {
    url = `${state.workerUrl.replace(/\/$/, '')}/api/v1/scenes/${sceneId}`;
  }
  const resp = await fetch(`${url}${url.includes('?') ? '&' : '?'}v=arch5`);
  const manifest = await resp.json();
  const defaultLod =
    manifest.scene_type === 'real_video_architecture'
      ? (state.activeLod || 'high')
      : (state.activePersona === 'rider' ? 'mid' : 'high');
  await renderManifest(manifest, defaultLod);
  if (!isRealPortalManifest(manifest)) {
    engine.resetCamera(520);
  }
}

async function probeWorker(url, silent = false) {
  const clean = url.trim().replace(/\/$/, '');
  const badge = document.getElementById('worker-badge');
  const probeEl = document.getElementById('worker-probe-result');
  try {
    const resp = await fetch(`${clean}/health`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    state.workerUrl = clean;
    state.workerLive = true;
    localStorage.setItem('spatialforge_worker_url', clean);
    badge.className = 'status-pill status-live';
    badge.innerHTML = `<span class="dot"></span>${data.hardware?.device_name || data.service || 'Colab GPU Live'}`;
    if (!silent) {
      probeEl.textContent = `Connected · ${data.hardware?.device_name || 'Edge Gateway'} Ready`;
    }
    return true;
  } catch (err) {
    state.workerLive = false;
    badge.className = 'status-pill status-offline';
    badge.innerHTML = '<span class="dot"></span>Edge Local';
    if (!silent) {
      probeEl.textContent = `Worker unreachable (${err.message}). Using baked offline stores.`;
    }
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
  // Default to Real-Video Abstracted 3D Architecture if present, otherwise synthetic stores
  const hasReal = state.catalog.some((s) => isRealVideoScene(s));
  state.sceneGroup = hasReal ? 'real' : 'synthetic';
  renderScenePills();
  const initialList = filteredCatalog();
  if (initialList.length > 0) {
    await loadSceneById(initialList[0].scene_id);
  }
}

async function runLiveGeneration(prompt) {
  if (!prompt.trim()) return;
  if (!state.workerLive || !state.workerUrl) {
    showToast('Colab GPU Worker offline — open Capture to connect Colab GPU or use Locate.');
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
          showToast(`Reconstructed "${ev.scene.title}" on Colab GPU.`);
        }
      }
    }
  } catch (err) {
    showToast(`Generation stream interrupted: ${err.message}`);
  }
}

// --- Wire Controls ---
document.querySelectorAll('#scene-group-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => setSceneGroup(btn.dataset.group);
});

document.querySelectorAll('#persona-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => setPersona(btn.dataset.persona, true);
});

document.getElementById('btn-start-walk').onclick = () => {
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
      showToast(`Arrived at ${route.pickup_label}`);
    },
    10000,
  );
};

document.querySelectorAll('#lod-buttons .seg-btn').forEach((btn) => {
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
document.getElementById('btn-theme-toggle').textContent = themeManager.isLight ? 'Dark' : 'Light';

document.getElementById('btn-pins-toggle').onclick = () => {
  state.pinsVisible = !state.pinsVisible;
  engine.setOverlaysVisible(state.pinsVisible);
  const btn = document.getElementById('btn-pins-toggle');
  if (btn) {
    btn.classList.toggle('active', state.pinsVisible);
    btn.textContent = state.pinsVisible ? '纯净建筑' : '显示标注';
  }
  showToast(state.pinsVisible ? '3D 动线与核验锚点已开启' : '纯净 3D 建筑沙盘视野');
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
  if (e.target.tagName === 'INPUT') return;
  if (e.key.toLowerCase() === 'h') {
    const hidden = themeManager.toggleHud();
    engine.setOverlaysVisible(!hidden);
    document.getElementById('btn-hud-restore').classList.toggle('hidden', !hidden);
  }
});

document.getElementById('btn-reset-cam').onclick = () => {
  stopWalkthrough();
  if (isRealPortalManifest(state.activeManifest)) {
    const portal = state.activeManifest.portals[state.activePortalIndex] || state.activeManifest.portals[0];
    const cp = portal.camera_position;
    const ct = portal.camera_target;
    engine.animateCameraTo(new THREE.Vector3(cp.x, cp.y, cp.z), new THREE.Vector3(ct.x, ct.y, ct.z), 480);
    return;
  }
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

  if (isRealPortalManifest(state.activeManifest)) {
    const idx = state.activeManifest.portals.findIndex(
      (p) =>
        p.label.toLowerCase().includes(lower) ||
        p.summary.toLowerCase().includes(lower) ||
        (p.vlm_landmarks || []).some((l) => l.toLowerCase().includes(lower)) ||
        (lower.includes('后厨') && p.zone === 'kitchen') ||
        (lower.includes('明厨') && p.zone === 'kitchen') ||
        (lower.includes('取餐') && p.zone === 'pickup'),
    );
    if (idx >= 0) {
      selectPortalStation(idx);
      showToast(`Teleported to ${state.activeManifest.portals[idx].label}`);
      return;
    }
  }

  const audits = state.activeManifest?.kitchen_audit || [];
  const auditMatch = audits.find(
    (a) =>
      a.area_name.toLowerCase().includes(lower) ||
      (lower.includes('后厨') && a.area_name.includes('明厨')) ||
      (lower.includes('kitchen') && a.area_name.includes('明厨')) ||
      (lower.includes('取餐') && a.area_name.includes('取餐')) ||
      (lower.includes('冷链') && a.area_name.includes('冷链')),
  );
  if (auditMatch && state.activePersona === 'consumer') {
    inspectAuditItem(auditMatch);
    showToast(`Kitchen Audit · ${auditMatch.area_name} (${auditMatch.score}/100)`);
    return;
  }
  const hit = resolveSpatialFocus(state.activeManifest, q);
  if (hit) {
    selectAndFocusObject(hit.object);
    showToast(`Located · ${hit.object.name}`);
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
  document.getElementById('worker-modal').classList.remove('hidden');
};
document.getElementById('btn-close-modal').onclick = () => {
  document.getElementById('worker-modal').classList.add('hidden');
};
document.getElementById('btn-connect-worker').onclick = async () => {
  const ok = await probeWorker(document.getElementById('worker-url-input').value);
  if (ok) {
    await bootstrapCatalog();
    document.getElementById('worker-modal').classList.add('hidden');
  }
};
document.getElementById('btn-disconnect-worker').onclick = async () => {
  state.workerUrl = '';
  state.workerLive = false;
  localStorage.removeItem('spatialforge_worker_url');
  await bootstrapCatalog();
  document.getElementById('worker-modal').classList.add('hidden');
};

// Expose deterministic control handle for automated visual audit & product GIF/video capture
window.__SPATIALFORGE__ = {
  engine,
  themeManager,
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
  orbitPortal: (dx = 0.85, dy = 0.15, dz = 2.65) => {
    const portal = state.activeManifest?.portals?.[state.activePortalIndex];
    const ct = portal?.camera_target || { x: 0.0, y: 1.18, z: -0.35 };
    engine.cameraAnim = null;
    engine.camera.position.set(dx, 1.42 + dy, dz);
    engine.controls.target.set(ct.x, ct.y, ct.z);
    engine.controls.update();
  },
  setPersona,
  setLod: (tier) => state.activeManifest && renderManifest(state.activeManifest, tier),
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
  openCaptureModal: (open) => {
    document.getElementById('worker-modal').classList.toggle('hidden', !open);
  },
  focus: (q) => {
    const hit = resolveSpatialFocus(state.activeManifest, q);
    if (hit) selectAndFocusObject(hit.object);
    return hit?.object?.name || null;
  },
  setTourProgress: (u) => engine.sequencer.setProgress(u),
  setTheme: (isLight) => {
    themeManager.setLight(isLight);
    document.getElementById('btn-theme-toggle').textContent = isLight ? 'Dark' : 'Light';
    if (state.activeManifest) engine.applyEnvironment(state.activeManifest.lighting, isLight);
  },
  setPinsVisible: (visible) => {
    state.pinsVisible = Boolean(visible);
    engine.setOverlaysVisible(state.pinsVisible);
    const btn = document.getElementById('btn-pins-toggle');
    if (btn) {
      btn.classList.toggle('active', state.pinsVisible);
      btn.textContent = state.pinsVisible ? '纯净建筑' : '显示标注';
    }
  },
  setHudHidden: (hidden) => {
    themeManager.setHudHidden(hidden);
    engine.setOverlaysVisible(!hidden && state.pinsVisible);
    document.getElementById('btn-hud-restore').classList.toggle('hidden', !hidden);
  },
};

bootstrapCatalog();
