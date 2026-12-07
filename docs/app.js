import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

/**
 * SpatialForge AAA WebGL2 PBR Engine (Unreal-style Post-FX + Adaptive 3-Tier LOD)
 *
 * Implements the exact KMP shared core contracts:
 * - AdaptiveLodPolicy (HIGH / MID / LOW tier selection & live bandwidth savings)
 * - LruBufferCache (byte-budgeted LRU cache with real hit/miss telemetry)
 * - SpatialFocusEngine (zero-latency bilingual NL camera fly-to)
 * - Resilient Worker Client (Colab A100 SSE streaming + Offline Pre-baked Fallback)
 */

class LruBufferCache {
  constructor(maxBytes = 96 * 1024 * 1024) {
    this.maxBytes = maxBytes;
    this.map = new Map();
    this.usedBytes = 0;
    this.hits = 0;
    this.misses = 0;
  }
  get(key) {
    if (!this.map.has(key)) {
      this.misses++;
      return null;
    }
    const buf = this.map.get(key);
    this.map.delete(key);
    this.map.set(key, buf);
    this.hits++;
    return buf;
  }
  put(key, buf) {
    if (buf.byteLength > this.maxBytes) return;
    if (this.map.has(key)) {
      this.usedBytes -= this.map.get(key).byteLength;
      this.map.delete(key);
    }
    while (this.usedBytes + buf.byteLength > this.maxBytes && this.map.size > 0) {
      const oldestKey = this.map.keys().next().value;
      this.usedBytes -= this.map.get(oldestKey).byteLength;
      this.map.delete(oldestKey);
    }
    this.map.set(key, buf);
    this.usedBytes += buf.byteLength;
  }
  hitRatePct() {
    const total = this.hits + this.misses;
    return total === 0 ? 0 : Math.round((this.hits / total) * 100);
  }
}

function focusObjectLocal(manifest, query) {
  if (!manifest || !manifest.objects.length) return null;
  const q = query.trim().toLowerCase();
  let best = manifest.objects[0];
  let bestScore = -1;

  for (const obj of manifest.objects) {
    let score = 0;
    const hay = [obj.id, obj.name, obj.category, obj.description, ...(obj.tags || [])]
      .join(' ')
      .toLowerCase();
    if (q && hay.includes(q)) score += 4.0;
    for (const tag of obj.tags || []) {
      const t = tag.toLowerCase();
      if (t && (q.includes(t) || t.includes(q))) score += 3.5;
    }
    for (const tok of q.split(/[\s,，。、的到看]+/).filter((x) => x.length >= 2)) {
      if (hay.includes(tok)) score += 1.5;
    }
    if (score > bestScore) {
      bestScore = score;
      best = obj;
    }
  }

  const p = best.transform.position;
  const centerY = p.y + best.bbox.height * 0.52;
  const radius = Math.max(best.bbox.width, best.bbox.height, best.bbox.depth);
  const dist = Math.max(0.75, radius * 2.15);
  return {
    object: best,
    score: Math.max(0, bestScore),
    target: new THREE.Vector3(p.x, centerY, p.z),
    cameraPos: new THREE.Vector3(p.x + dist * 0.55, centerY + dist * 0.32, p.z + dist * 0.92),
  };
}

/**
 * Procedural High-Contrast Studio HDRI Softbox Dome for crisp AAA PBR reflections.
 */
function buildCinematicEnvironment(renderer, accentA = 0x38bdf8, accentB = 0xf472b6, keyWarmth = 0xfff5e6) {
  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color(0x05070e);

  const addPanel = (color, intensity, w, h, pos, rot) => {
    const mat = new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(intensity) });
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
    mesh.position.set(...pos);
    mesh.rotation.set(...rot);
    envScene.add(mesh);
  };

  // Overhead cinema softbox
  addPanel(keyWarmth, 3.8, 10, 4, [0, 6.5, 0], [Math.PI / 2, 0, 0]);
  // Front-right key fill strip
  addPanel(keyWarmth, 2.8, 5, 4, [6, 3.5, 5], [0, -Math.PI * 0.72, 0]);
  // Cool rim strip left
  addPanel(accentA, 4.2, 6, 3, [-7, 2.8, -3], [0, Math.PI * 0.35, 0]);
  // Warm/neon rim strip right-back
  addPanel(accentB, 3.6, 5, 2.5, [6, 2.2, -6], [0, -Math.PI * 0.25, 0]);
  // Subtle bounce floor
  addPanel(0x1e293b, 0.8, 16, 16, [0, -3, 0], [-Math.PI / 2, 0, 0]);

  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();
  const envRT = pmrem.fromScene(envScene, 0.03);
  pmrem.dispose();
  return envRT.texture;
}

/**
 * Procedural 1024x1024 Brushed Dark Concrete / Slate PBR Maps (Albedo + Roughness + Bump).
 */
function createProceduralFloorPBR() {
  const size = 512;
  const colorCanvas = document.createElement('canvas');
  const roughCanvas = document.createElement('canvas');
  colorCanvas.width = roughCanvas.width = size;
  colorCanvas.height = roughCanvas.height = size;

  const cCtx = colorCanvas.getContext('2d');
  const rCtx = roughCanvas.getContext('2d');

  // Dark architectural concrete base
  cCtx.fillStyle = '#141821';
  cCtx.fillRect(0, 0, size, size);
  rCtx.fillStyle = '#666666';
  rCtx.fillRect(0, 0, size, size);

  // Micro surface grain & wet specular puddles
  for (let i = 0; i < 4200; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const r = 1 + Math.random() * 4.5;
    const shade = 16 + Math.floor(Math.random() * 22);
    cCtx.fillStyle = `rgba(${shade},${shade + 4},${shade + 10},0.22)`;
    cCtx.fillRect(x, y, r, r);

    const rShade = 45 + Math.floor(Math.random() * 145);
    rCtx.fillStyle = `rgba(${rShade},${rShade},${rShade},0.18)`;
    rCtx.beginPath();
    rCtx.arc(x, y, r * 2.2, 0, Math.PI * 2);
    rCtx.fill();
  }

  // Subtle architectural panel seams
  cCtx.strokeStyle = 'rgba(0,0,0,0.48)';
  cCtx.lineWidth = 2;
  rCtx.strokeStyle = 'rgba(220,220,220,0.6)';
  rCtx.lineWidth = 2;
  for (let step = 0; step <= size; step += 128) {
    cCtx.beginPath(); cCtx.moveTo(step, 0); cCtx.lineTo(step, size); cCtx.stroke();
    cCtx.beginPath(); cCtx.moveTo(0, step); cCtx.lineTo(size, step); cCtx.stroke();
    rCtx.beginPath(); rCtx.moveTo(step, 0); rCtx.lineTo(step, size); rCtx.stroke();
    rCtx.beginPath(); rCtx.moveTo(0, step); rCtx.lineTo(size, step); rCtx.stroke();
  }

  const map = new THREE.CanvasTexture(colorCanvas);
  const roughnessMap = new THREE.CanvasTexture(roughCanvas);
  for (const tex of [map, roughnessMap]) {
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(9, 9);
    tex.anisotropy = 8;
  }
  map.colorSpace = THREE.SRGBColorSpace;
  return { map, roughnessMap };
}

// --- Three.js AAA Renderer + Post-Processing Composer ---
const container = document.getElementById('viewport');
const renderer = new THREE.WebGLRenderer({
  antialias: true,
  powerPreference: 'high-performance',
});
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.14;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
container.appendChild(renderer.domElement);

const scene = new THREE.Scene();

const camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 0.05, 65);
camera.position.set(1.85, 1.38, 2.35);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.055;
controls.target.set(0, 0.72, 0);
controls.maxPolarAngle = Math.PI * 0.49;
controls.minDistance = 0.55;
controls.maxDistance = 8.0;

// Post-processing: RenderPass -> UnrealBloomPass -> OutputPass
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const bloomPass = new UnrealBloomPass(
  new THREE.Vector2(window.innerWidth, window.innerHeight),
  0.34, // subtle cinematic bloom strength
  0.55, // radius
  0.76, // threshold (only highlights & emissive textures glow)
);
composer.addPass(bloomPass);
composer.addPass(new OutputPass());

// Dramatic 3-Point + Volumetric Studio Lighting
const hemiLight = new THREE.HemisphereLight(0xdbeafe, 0x0f172a, 0.35);
const keyLight = new THREE.SpotLight(0xfff5e6, 26, 16, Math.PI * 0.28, 0.65, 1.6);
keyLight.position.set(2.6, 4.4, 2.8);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(2048, 2048);
keyLight.shadow.bias = -0.0004;
keyLight.shadow.normalBias = 0.02;

const rimLightA = new THREE.SpotLight(0x22d3ee, 18, 12, Math.PI * 0.32, 0.8, 1.4);
rimLightA.position.set(-2.8, 2.4, -1.8);

const rimLightB = new THREE.PointLight(0xf472b6, 7.5, 9, 1.8);
rimLightB.position.set(2.6, 1.6, -1.5);

scene.add(hemiLight, keyLight, keyLight.target, rimLightA, rimLightA.target, rimLightB);

// AAA Wet-Concrete PBR Studio Floor
const floorMaps = createProceduralFloorPBR();
const floorMat = new THREE.MeshStandardMaterial({
  map: floorMaps.map,
  roughnessMap: floorMaps.roughnessMap,
  bumpMap: floorMaps.roughnessMap,
  bumpScale: 0.015,
  roughness: 0.52,
  metalness: 0.38,
});
const floor = new THREE.Mesh(new THREE.PlaneGeometry(28, 28), floorMat);
floor.rotation.x = -Math.PI / 2;
floor.receiveShadow = true;
scene.add(floor);

// Architectural Studio Back Wall + Vertical Accent Light Bars
const backdropGroup = new THREE.Group();
const backWallMat = new THREE.MeshStandardMaterial({
  color: 0x0b0f19,
  roughness: 0.78,
  metalness: 0.35,
  bumpMap: floorMaps.roughnessMap,
  bumpScale: 0.01,
});
const backWall = new THREE.Mesh(new THREE.BoxGeometry(10.0, 4.2, 0.16), backWallMat);
backWall.position.set(0, 2.1, -2.35);
backWall.receiveShadow = true;
backdropGroup.add(backWall);

const pillarMat = new THREE.MeshStandardMaterial({ color: 0x161c2a, roughness: 0.45, metalness: 0.75 });
const stripMatL = new THREE.MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x22d3ee, emissiveIntensity: 2.2 });
const stripMatR = new THREE.MeshStandardMaterial({ color: 0xf472b6, emissive: 0xf472b6, emissiveIntensity: 2.0 });

for (const sx of [-2.4, 2.4]) {
  const pillar = new THREE.Mesh(new THREE.BoxGeometry(0.28, 4.2, 0.32), pillarMat);
  pillar.position.set(sx, 2.1, -2.22);
  pillar.castShadow = true;
  pillar.receiveShadow = true;
  backdropGroup.add(pillar);

  const strip = new THREE.Mesh(new THREE.BoxGeometry(0.035, 3.2, 0.035), sx < 0 ? stripMatL : stripMatR);
  strip.position.set(sx + (sx < 0 ? 0.15 : -0.15), 1.9, -2.06);
  backdropGroup.add(strip);
}
scene.add(backdropGroup);

// Subtle Volumetric Overhead Spotlight Cone
const coneGeo = new THREE.ConeGeometry(2.3, 4.4, 48, 1, true);
const coneMat = new THREE.MeshBasicMaterial({
  color: 0x38bdf8,
  transparent: true,
  opacity: 0.032,
  side: THREE.DoubleSide,
  depthWrite: false,
  blending: THREE.AdditiveBlending,
});
const volumetricCone = new THREE.Mesh(coneGeo, coneMat);
volumetricCone.position.set(0, 2.25, -0.05);
scene.add(volumetricCone);

// Atmospheric Drifting Dust Particles
const dustCount = 160;
const dustPos = new Float32Array(dustCount * 3);
for (let i = 0; i < dustCount; i++) {
  dustPos[i * 3] = (Math.random() - 0.5) * 5.2;
  dustPos[i * 3 + 1] = 0.25 + Math.random() * 2.6;
  dustPos[i * 3 + 2] = (Math.random() - 0.5) * 4.4;
}
const dustGeo = new THREE.BufferGeometry();
dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
const dustMat = new THREE.PointsMaterial({
  color: 0xcbd5e1,
  size: 0.018,
  transparent: true,
  opacity: 0.42,
  depthWrite: false,
  blending: THREE.AdditiveBlending,
});
const dustField = new THREE.Points(dustGeo, dustMat);
scene.add(dustField);

const sceneGroup = new THREE.Group();
scene.add(sceneGroup);

let highlightBox = null;

// GLTF + Draco loader
const dracoLoader = new DRACOLoader();
dracoLoader.setDecoderPath('https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/draco/');
const gltfLoader = new GLTFLoader();
gltfLoader.setDRACOLoader(dracoLoader);

// --- Application State ---
const state = {
  workerUrl: localStorage.getItem('spatialforge_worker_url') || '',
  workerLive: false,
  catalog: [],
  activeManifest: null,
  activeLod: 'high',
  wireframe: false,
  autoSpin: false,
  selectedObjectId: null,
  objectNodes: new Map(),
  cache: new LruBufferCache(),
  cameraAnim: null,
};

// --- AAA Lighting Presets ---
const LIGHTING = {
  cyberpunk: {
    bg: 0x050811,
    fog: 0x050811,
    key: 0xe0f2fe,
    keyInt: 28,
    rimA: 0x06b6d4,
    rimB: 0xec4899,
    cone: 0x22d3ee,
    bloom: 0.38,
    exposure: 1.15,
  },
  studio: {
    bg: 0x0d1017,
    fog: 0x0d1017,
    key: 0xffffff,
    keyInt: 32,
    rimA: 0x93c5fd,
    rimB: 0xfde68a,
    cone: 0xe2e8f0,
    bloom: 0.22,
    exposure: 1.18,
  },
  zen_daylight: {
    bg: 0x120f0c,
    fog: 0x120f0c,
    key: 0xffedd5,
    keyInt: 34,
    rimA: 0xf59e0b,
    rimB: 0x6ee7b7,
    cone: 0xfdba74,
    bloom: 0.26,
    exposure: 1.22,
  },
  mars_orbit: {
    bg: 0x120706,
    fog: 0x120706,
    key: 0xffd8b8,
    keyInt: 30,
    rimA: 0xf97316,
    rimB: 0x38bdf8,
    cone: 0xfb923c,
    bloom: 0.34,
    exposure: 1.14,
  },
};

function applyLighting(presetName) {
  const cfg = LIGHTING[presetName] || LIGHTING.cyberpunk;
  scene.background = new THREE.Color(cfg.bg);
  scene.fog = new THREE.FogExp2(cfg.fog, 0.085);
  scene.environment = buildCinematicEnvironment(renderer, cfg.rimA, cfg.rimB, cfg.key);
  scene.environmentIntensity = 1.25;

  keyLight.color.setHex(cfg.key);
  keyLight.intensity = cfg.keyInt;
  rimLightA.color.setHex(cfg.rimA);
  rimLightB.color.setHex(cfg.rimB);
  stripMatL.color.setHex(cfg.rimA);
  stripMatL.emissive.setHex(cfg.rimA);
  stripMatR.color.setHex(cfg.rimB);
  stripMatR.emissive.setHex(cfg.rimB);
  coneMat.color.setHex(cfg.cone);
  bloomPass.strength = cfg.bloom;
  renderer.toneMappingExposure = cfg.exposure;

  document.querySelectorAll('#lighting-buttons .seg-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.lighting === presetName);
  });
}

function resolveAssetUrl(url) {
  if (url.startsWith('http://') || url.startsWith('https://')) return url;
  if (state.workerLive && state.workerUrl && url.startsWith('/assets')) {
    return `${state.workerUrl.replace(/\/$/, '')}${url}`;
  }
  return `./${url.replace(/^\//, '')}`;
}

async function fetchGlbWithCache(url) {
  const fullUrl = resolveAssetUrl(url);
  const cached = state.cache.get(fullUrl);
  if (cached) return cached;

  const resp = await fetch(fullUrl);
  if (!resp.ok) throw new Error(`HTTP ${resp.status} for ${fullUrl}`);
  const buf = await resp.arrayBuffer();
  state.cache.put(fullUrl, buf);
  return buf;
}

function parseGlbBuffer(arrayBuffer) {
  return new Promise((resolve, reject) => {
    gltfLoader.parse(arrayBuffer.slice(0), '', resolve, reject);
  });
}

function clearSceneGroup() {
  while (sceneGroup.children.length > 0) {
    const child = sceneGroup.children.pop();
    child.traverse((n) => {
      if (n.geometry) n.geometry.dispose();
    });
  }
  state.objectNodes.clear();
  if (highlightBox) {
    scene.remove(highlightBox);
    highlightBox = null;
  }
}

async function renderManifest(manifest, lodTier = state.activeLod) {
  state.activeManifest = manifest;
  state.activeLod = lodTier;
  applyLighting(manifest.lighting);

  document.getElementById('object-count-pill').textContent = `${manifest.objects.length} objs`;
  document.getElementById('scene-prompt-preview').textContent = manifest.prompt;
  document.querySelectorAll('#lod-buttons .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.lod === lodTier);
  });

  const t0 = performance.now();
  clearSceneGroup();

  let totalTris = 0;
  let totalBytes = 0;
  let highBytes = 0;

  await Promise.all(
    manifest.objects.map(async (obj) => {
      const lod = obj.lods[lodTier] || obj.lods.mid || obj.lods.low || obj.lods.high;
      if (!lod) return;

      totalTris += lod.triangles;
      totalBytes += lod.size_bytes;
      highBytes += obj.lods.high ? obj.lods.high.size_bytes : lod.size_bytes;

      const buf = await fetchGlbWithCache(lod.url);
      const gltf = await parseGlbBuffer(buf);
      const root = gltf.scene;
      root.userData.objectMeta = obj;

      const { position, rotation_deg, scale } = obj.transform;
      root.position.set(position.x, position.y, position.z);
      root.rotation.set(
        THREE.MathUtils.degToRad(rotation_deg.x),
        THREE.MathUtils.degToRad(rotation_deg.y),
        THREE.MathUtils.degToRad(rotation_deg.z),
      );
      root.scale.set(scale.x, scale.y, scale.z);

      root.traverse((n) => {
        if (n.isMesh) {
          n.castShadow = true;
          n.receiveShadow = true;
          n.userData.objectId = obj.id;
          if (n.material) {
            n.material.wireframe = state.wireframe;
            if ('envMapIntensity' in n.material) {
              n.material.envMapIntensity = 1.35;
            }
          }
        }
      });

      sceneGroup.add(root);
      state.objectNodes.set(obj.id, root);
    }),
  );

  const loadMs = Math.round(performance.now() - t0);
  const savings = highBytes > 0 ? Math.max(0, Math.round((1 - totalBytes / highBytes) * 1000) / 10) : 0;

  document.getElementById('m-triangles').textContent = totalTris.toLocaleString();
  document.getElementById('m-bytes').textContent = `${(totalBytes / 1024).toFixed(1)} KB`;
  document.getElementById('m-savings').textContent = `${savings}%`;
  document.getElementById('m-load-ms').textContent = `${loadMs} ms`;
  document.getElementById('m-cache-hit').textContent = `${state.cache.hitRatePct()}%`;
  document.getElementById('m-collisions').textContent = `${manifest.benchmark?.collisions_after_solver ?? 0}`;

  const policyNotes = {
    high: 'PC / Desktop AAA PBR budget — full geometry + 2K textures.',
    mid: 'Mobile AR 60fps budget — Meshopt simplified + 1K textures + Draco.',
    low: 'Cellular / Thermal budget — ultra-lightweight mesh + 512px textures.',
  };
  document.getElementById('lod-policy-note').textContent = policyNotes[lodTier];

  renderObjectList(manifest);
  renderScenePills();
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

  const node = state.objectNodes.get(obj.id);
  if (highlightBox) {
    scene.remove(highlightBox);
    highlightBox = null;
  }
  if (node) {
    highlightBox = new THREE.BoxHelper(node, 0x22d3ee);
    scene.add(highlightBox);
  }

  const p = obj.transform.position;
  const centerY = p.y + obj.bbox.height * 0.52;
  const radius = Math.max(obj.bbox.width, obj.bbox.height, obj.bbox.depth);
  const dist = Math.max(0.75, radius * 2.15);
  animateCameraTo(
    new THREE.Vector3(p.x + dist * 0.55, centerY + dist * 0.32, p.z + dist * 0.92),
    new THREE.Vector3(p.x, centerY, p.z),
  );

  const lod = obj.lods[state.activeLod] || obj.lods.high;
  document.getElementById('inspector-body').innerHTML = `
    <strong>${obj.name}</strong><br/>
    Support: <code>${obj.support_surface}</code> · Size: ${obj.bbox.width.toFixed(2)}×${obj.bbox.height.toFixed(2)}×${obj.bbox.depth.toFixed(2)}m<br/>
    LOD (${state.activeLod.toUpperCase()}): ${lod.triangles.toLocaleString()} tris · ${(lod.size_bytes / 1024).toFixed(1)} KB${lod.draco_compressed ? ' · Draco' : ''}<br/>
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

function animateCameraTo(targetPos, targetLookAt, durationMs = 680) {
  state.cameraAnim = {
    startPos: camera.position.clone(),
    endPos: targetPos.clone(),
    startTarget: controls.target.clone(),
    endTarget: targetLookAt.clone(),
    startTime: performance.now(),
    durationMs,
  };
}

function showToast(msg) {
  const el = document.getElementById('focus-toast');
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add('hidden'), 4200);
}

async function loadSceneById(sceneId) {
  state.selectedObjectId = null;
  document.getElementById('inspector-body').innerHTML =
    'Click any 3D object or use the Spatial Focus bar below.';
  document.getElementById('btn-download-glb').disabled = true;
  animateCameraTo(new THREE.Vector3(1.85, 1.38, 2.35), new THREE.Vector3(0, 0.72, 0), 520);

  const entry = state.catalog.find((s) => s.scene_id === sceneId);
  let url = entry?.manifest_url ? `./${entry.manifest_url}` : `./scenes/${sceneId}/scene.json`;
  if (state.workerLive && state.workerUrl) {
    url = `${state.workerUrl.replace(/\/$/, '')}/api/v1/scenes/${sceneId}`;
  }
  const resp = await fetch(url);
  const manifest = await resp.json();
  await renderManifest(manifest, state.activeLod);
}

async function bootstrapCatalog() {
  if (state.workerUrl) {
    await probeWorker(state.workerUrl, true);
  }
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
    badge.className = 'badge badge-live';
    badge.textContent = `● ${data.hardware?.device_name || 'Colab GPU LIVE'}`;
    if (!silent) probeEl.textContent = `Connected! GPU: ${data.hardware?.device_name} (${data.hardware?.total_vram_gb} GB VRAM)`;
    return true;
  } catch (err) {
    state.workerLive = false;
    badge.className = 'badge badge-offline';
    badge.textContent = '● Offline Showcase';
    if (!silent) probeEl.textContent = `Worker unreachable (${err.message}). Staying on Offline Pre-baked Showcase.`;
    return false;
  }
}

async function runLiveGeneration(prompt) {
  if (!prompt.trim()) return;
  if (!state.workerLive || !state.workerUrl) {
    showToast('Colab A100 Worker is offline — click "Connect Colab A100" or use Spatial Focus on pre-baked scenes!');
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
          showToast(`Generated "${ev.scene.title}" on Colab A100!`);
        }
      }
    }
  } catch (err) {
    showToast(`Generation stream interrupted: ${err.message}`);
  }
}

// --- Raycasting click selection ---
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
renderer.domElement.addEventListener('pointerdown', (e) => {
  pointer._downX = e.clientX;
  pointer._downY = e.clientY;
});
renderer.domElement.addEventListener('pointerup', (e) => {
  if (Math.hypot(e.clientX - pointer._downX, e.clientY - pointer._downY) > 6) return;
  pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
  pointer.y = -(e.clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(sceneGroup.children, true);
  if (hits.length > 0 && state.activeManifest) {
    const oid = hits[0].object.userData.objectId;
    const meta = state.activeManifest.objects.find((o) => o.id === oid);
    if (meta) selectAndFocusObject(meta);
  }
});

// --- UI Event Wiring ---
document.querySelectorAll('#lod-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => {
    if (state.activeManifest) renderManifest(state.activeManifest, btn.dataset.lod);
  };
});

document.querySelectorAll('#lighting-buttons .seg-btn').forEach((btn) => {
  btn.onclick = () => applyLighting(btn.dataset.lighting);
});

document.getElementById('btn-reset-cam').onclick = () => {
  animateCameraTo(new THREE.Vector3(1.85, 1.38, 2.35), new THREE.Vector3(0, 0.72, 0));
};

document.getElementById('btn-toggle-wireframe').onclick = () => {
  state.wireframe = !state.wireframe;
  sceneGroup.traverse((n) => {
    if (n.isMesh && n.material) n.material.wireframe = state.wireframe;
  });
};

document.getElementById('btn-toggle-rotate').onclick = () => {
  state.autoSpin = !state.autoSpin;
  controls.autoRotate = state.autoSpin;
  controls.autoRotateSpeed = 1.1;
};

document.getElementById('btn-focus').onclick = () => {
  const q = document.getElementById('command-input').value;
  const hit = focusObjectLocal(state.activeManifest, q);
  if (hit) {
    selectAndFocusObject(hit.object);
    showToast(`Spatial Focus -> ${hit.object.name} (score ${hit.score.toFixed(1)})`);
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

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  composer.setSize(window.innerWidth, window.innerHeight);
});

// --- Render Loop + Subtle Atmospheric Motion + FPS Telemetry ---
let frames = 0;
let lastFpsTime = performance.now();

function animate(now) {
  requestAnimationFrame(animate);

  if (state.cameraAnim) {
    const t = Math.min(1, (now - state.cameraAnim.startTime) / state.cameraAnim.durationMs);
    const ease = 1 - Math.pow(1 - t, 3);
    camera.position.lerpVectors(state.cameraAnim.startPos, state.cameraAnim.endPos, ease);
    controls.target.lerpVectors(state.cameraAnim.startTarget, state.cameraAnim.endTarget, ease);
    if (t >= 1) state.cameraAnim = null;
  }

  // Gentle atmospheric dust drift
  dustField.rotation.y = now * 0.00004;

  controls.update();
  composer.render();

  frames++;
  if (now - lastFpsTime >= 600) {
    const fps = Math.round((frames * 1000) / (now - lastFpsTime));
    document.getElementById('fps-counter').textContent = `${fps} FPS`;
    frames = 0;
    lastFpsTime = now;
  }
}

bootstrapCatalog();
requestAnimationFrame(animate);
