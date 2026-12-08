import { RendererCore } from './engine/RendererCore.js';
import { resolveSpatialFocus } from './engine/SpatialFocus.js';
import { ThemeManager } from './ui/ThemeManager.js';

const state = {
  workerUrl: localStorage.getItem('spatialforge_worker_url') || '',
  workerLive: false,
  catalog: [],
  activeManifest: null,
  activeLod: 'high',
  selectedObjectId: null,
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

function renderScenePills() {
  const wrap = document.getElementById('scene-pills');
  wrap.innerHTML = '';
  for (const item of state.catalog) {
    const btn = document.createElement('button');
    btn.className = `pill ${state.activeManifest?.scene_id === item.scene_id ? 'active' : ''}`;
    btn.textContent = item.title;
    btn.onclick = () => loadSceneById(item.scene_id);
    wrap.appendChild(btn);
  }
}

function renderObjectList(manifest) {
  const list = document.getElementById('object-list');
  list.innerHTML = '';
  for (const obj of manifest.objects) {
    const lod = obj.lods[state.activeLod] || obj.lods.high;
    const div = document.createElement('div');
    div.className = `object-item ${state.selectedObjectId === obj.id ? 'selected' : ''}`;
    div.innerHTML = `
      <div class="obj-name">${obj.name}</div>
      <div class="obj-meta">${obj.category} · ${lod?.triangles?.toLocaleString() ?? 0} tris · ${((lod?.size_bytes ?? 0) / 1024).toFixed(1)} KB</div>
    `;
    div.onclick = () => selectAndFocusObject(obj);
    list.appendChild(div);
  }
}

function selectAndFocusObject(obj) {
  state.selectedObjectId = obj.id;
  if (state.activeManifest) renderObjectList(state.activeManifest);

  engine.highlightObject(obj.id);
  const hit = resolveSpatialFocus(
    { objects: [obj] },
    obj.name,
  );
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

async function renderManifest(manifest, lodTier = state.activeLod) {
  state.activeManifest = manifest;
  state.activeLod = lodTier;

  document.getElementById('object-count-pill').textContent = `${manifest.objects.length} assets`;
  document.getElementById('scene-prompt-preview').textContent = manifest.prompt;
  document.querySelectorAll('#lod-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.lod === lodTier);
  });
  document.querySelectorAll('#lighting-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.lighting === manifest.lighting);
  });

  const metrics = await engine.loadSceneManifest(manifest, lodTier, resolveAssetUrl);

  document.getElementById('m-triangles').textContent = metrics.totalTris.toLocaleString();
  document.getElementById('m-bytes').textContent = `${(metrics.totalBytes / 1024).toFixed(1)} KB`;
  document.getElementById('m-savings').textContent = `${metrics.savingsPct}%`;
  document.getElementById('m-load-ms').textContent = `${metrics.loadMs} ms`;
  document.getElementById('m-cache-hit').textContent = `${metrics.cacheHitPct}%`;
  document.getElementById('m-collisions').textContent = `${manifest.benchmark?.collisions_after_solver ?? 0}`;

  const policyNotes = {
    high: 'Desktop GPU · Full geometry & 1K–2K PBR textures.',
    mid: 'Mobile AR 60fps · Meshopt simplified + Draco + 512px WebP.',
    low: 'Cellular / Low RAM · Ultra-lightweight streaming + 256px WebP.',
  };
  document.getElementById('lod-policy-note').textContent = policyNotes[lodTier];

  renderObjectList(manifest);
  renderScenePills();
}

async function loadSceneById(sceneId) {
  state.selectedObjectId = null;
  document.getElementById('inspector-body').innerHTML =
    'Select any asset in the viewport or search below.';
  document.getElementById('btn-download-glb').disabled = true;
  engine.resetCamera(520);

  const entry = state.catalog.find((s) => s.scene_id === sceneId);
  let url = entry?.manifest_url ? `./${entry.manifest_url}` : `./scenes/${sceneId}/scene.json`;
  if (state.workerLive && state.workerUrl) {
    url = `${state.workerUrl.replace(/\/$/, '')}/api/v1/scenes/${sceneId}`;
  }
  const resp = await fetch(url);
  const manifest = await resp.json();
  await renderManifest(manifest, state.activeLod);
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
    badge.innerHTML = `<span class="dot"></span>${data.hardware?.device_name || 'Colab GPU Live'}`;
    if (!silent) {
      probeEl.textContent = `Connected · ${data.hardware?.device_name} (${data.hardware?.total_vram_gb} GB VRAM)`;
    }
    return true;
  } catch (err) {
    state.workerLive = false;
    badge.className = 'status-pill status-offline';
    badge.innerHTML = '<span class="dot"></span>Local Showcase';
    if (!silent) {
      probeEl.textContent = `Worker unreachable (${err.message}). Using pre-baked showcase.`;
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
  renderScenePills();
  if (state.catalog.length > 0) {
    await loadSceneById(state.catalog[0].scene_id);
  }
}

async function runLiveGeneration(prompt) {
  if (!prompt.trim()) return;
  if (!state.workerLive || !state.workerUrl) {
    showToast('Colab GPU Worker offline — connect your Colab Tunnel URL or use Spatial Focus.');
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
            title: ev.scene.title,
            prompt: ev.scene.prompt,
            lighting: ev.scene.lighting,
          });
          await renderManifest(ev.scene, state.activeLod);
          showToast(`Synthesized "${ev.scene.title}" on Colab A100.`);
        }
      }
    }
  } catch (err) {
    showToast(`Generation stream interrupted: ${err.message}`);
  }
}

// --- Wire Controls ---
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

document.getElementById('btn-hud-toggle').onclick = () => {
  const hidden = themeManager.toggleHud();
  document.getElementById('btn-hud-restore').classList.toggle('hidden', !hidden);
};
document.getElementById('btn-hud-restore').onclick = () => {
  themeManager.setHudHidden(false);
  document.getElementById('btn-hud-restore').classList.add('hidden');
};

window.addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT') return;
  if (e.key.toLowerCase() === 'h') {
    const hidden = themeManager.toggleHud();
    document.getElementById('btn-hud-restore').classList.toggle('hidden', !hidden);
  }
});

document.getElementById('btn-reset-cam').onclick = () => engine.resetCamera();
document.getElementById('btn-toggle-wireframe').onclick = () => engine.toggleWireframe();
document.getElementById('btn-toggle-tour').onclick = () => {
  const active = engine.sequencer.toggle();
  document.getElementById('btn-toggle-tour').classList.toggle('active', active);
};

document.getElementById('btn-focus').onclick = () => {
  const q = document.getElementById('command-input').value;
  const hit = resolveSpatialFocus(state.activeManifest, q);
  if (hit) {
    selectAndFocusObject(hit.object);
    showToast(`Focused · ${hit.object.name}`);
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

// Expose deterministic control handle for automated cinematic video capture
window.__SPATIALFORGE__ = {
  engine,
  themeManager,
  loadSceneById,
  setLod: (tier) => state.activeManifest && renderManifest(state.activeManifest, tier),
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
  setHudHidden: (hidden) => {
    themeManager.setHudHidden(hidden);
    document.getElementById('btn-hud-restore').classList.toggle('hidden', !hidden);
  },
};

bootstrapCatalog();
