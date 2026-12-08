import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { EnvironmentRig } from './EnvironmentRig.js';
import { SceneArchitecture } from './SceneArchitecture.js';
import { CameraSequencer } from './CameraSequencer.js';
import { LruBufferCache } from './LruCache.js';
import { MaterialEnhancer } from './MaterialEnhancer.js';
import { StoreOverlayEngine } from './StoreOverlayEngine.js';

/**
 * SpatialForge 3A WebGL2 PBR Renderer Core
 *
 * Uses AgX filmic tone mapping, real 32-bit CC0 HDRI light probes, architectural room shell,
 * restrained specular bloom, Draco + WebP .glb loading, and Catmull-Rom cinematic camera touring.
 */
export class RendererCore {
  constructor(containerEl, onObjectPick, onFpsUpdate) {
    this.container = containerEl;
    this.onObjectPick = onObjectPick;
    this.onFpsUpdate = onFpsUpdate;
    this.cache = new LruBufferCache();
    this.objectNodes = new Map();
    this.wireframe = false;
    this.isLightTheme = false;
    this.cameraAnim = null;
    this.highlightBox = null;

    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      preserveDrawingBuffer: true,
      powerPreference: 'high-performance',
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(window.innerWidth, window.innerHeight);
    this.renderer.toneMapping = THREE.AgXToneMapping ?? THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();

    this.camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 0.05, 70);
    this.defaultCamPos = new THREE.Vector3(2.85, 1.72, 3.85);
    this.defaultTarget = new THREE.Vector3(0.0, 0.68, -0.22);
    this.camera.position.copy(this.defaultCamPos);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.055;
    this.controls.target.copy(this.defaultTarget);
    this.controls.maxPolarAngle = Math.PI * 0.49;
    this.controls.minDistance = 0.55;
    this.controls.maxDistance = 8.5;

    this.composer = new EffectComposer(this.renderer);
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.bloomPass = new UnrealBloomPass(
      new THREE.Vector2(window.innerWidth, window.innerHeight),
      0.12, // restrained photorealistic specular bloom
      0.42,
      1.06, // high threshold so only real HDR glints softly bloom
    );
    this.composer.addPass(this.bloomPass);
    this.composer.addPass(new OutputPass());

    this.envRig = new EnvironmentRig(this.renderer, this.scene, this.bloomPass);
    this.architecture = new SceneArchitecture(this.scene);
    this.sequencer = new CameraSequencer(this.camera, this.controls);
    this.materialEnhancer = new MaterialEnhancer();
    this.storeOverlay = new StoreOverlayEngine(
      this.scene,
      this.camera,
      document.getElementById('spatial-pins-layer'),
    );

    this.sceneGroup = new THREE.Group();
    this.scene.add(this.sceneGroup);

    const dracoLoader = new DRACOLoader();
    dracoLoader.setDecoderPath('https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/draco/');
    this.gltfLoader = new GLTFLoader();
    this.gltfLoader.setDRACOLoader(dracoLoader);

    this._bindEvents();
    this._startLoop();
  }

  _bindEvents() {
    window.addEventListener('resize', () => {
      this.camera.aspect = window.innerWidth / window.innerHeight;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(window.innerWidth, window.innerHeight);
      this.composer.setSize(window.innerWidth, window.innerHeight);
    });

    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    let downX = 0;
    let downY = 0;

    this.renderer.domElement.addEventListener('pointerdown', (e) => {
      downX = e.clientX;
      downY = e.clientY;
      this.sequencer.stop();
    });

    this.renderer.domElement.addEventListener('pointerup', (e) => {
      if (Math.hypot(e.clientX - downX, e.clientY - downY) > 6) return;
      pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
      pointer.y = -(e.clientY / window.innerHeight) * 2 + 1;
      raycaster.setFromCamera(pointer, this.camera);
      const hits = raycaster.intersectObjects(this.sceneGroup.children, true);
      if (hits.length > 0 && this.onObjectPick) {
        const oid = hits[0].object.userData.objectId;
        if (oid) this.onObjectPick(oid);
      }
    });
  }

  async applyEnvironment(presetName, isLightTheme = this.isLightTheme) {
    this.isLightTheme = isLightTheme;
    this.architecture.applyTheme(isLightTheme, presetName);
    this.storeOverlay.syncTheme(isLightTheme);
    await this.envRig.applyPreset(presetName, isLightTheme);
    if (this.highlightBox) {
      this.highlightBox.material.color.setHex(isLightTheme ? 0x18181b : 0xf4f4f5);
    }
  }

  setStoreOverlays(manifest, persona, onPinClick) {
    this.storeOverlay.buildForManifest(manifest, persona, onPinClick);
  }

  setOverlaysVisible(visible) {
    this.storeOverlay.setVisible(visible);
  }

  clearScene() {
    while (this.sceneGroup.children.length > 0) {
      const child = this.sceneGroup.children.pop();
      child.traverse((n) => {
        if (n.geometry) n.geometry.dispose();
      });
    }
    this.objectNodes.clear();
    this.clearSelectionHighlight();
  }

  clearSelectionHighlight() {
    if (this.highlightBox) {
      this.scene.remove(this.highlightBox);
      this.highlightBox = null;
    }
  }

  highlightObject(objectId) {
    this.clearSelectionHighlight();
    const node = this.objectNodes.get(objectId);
    if (!node) return;
    this.highlightBox = new THREE.BoxHelper(node, this.isLightTheme ? 0x18181b : 0xe4e4e7);
    this.highlightBox.material.opacity = 0.72;
    this.highlightBox.material.transparent = true;
    this.scene.add(this.highlightBox);
  }

  animateCameraTo(targetPos, targetLookAt, durationMs = 680) {
    this.sequencer.stop();
    this.cameraAnim = {
      startPos: this.camera.position.clone(),
      endPos: targetPos.clone(),
      startTarget: this.controls.target.clone(),
      endTarget: targetLookAt.clone(),
      startTime: performance.now(),
      durationMs,
    };
  }

  resetCamera(durationMs = 560) {
    this.animateCameraTo(this.defaultCamPos, this.defaultTarget, durationMs);
  }

  toggleWireframe() {
    this.wireframe = !this.wireframe;
    this.sceneGroup.traverse((n) => {
      if (n.isMesh && n.material) n.material.wireframe = this.wireframe;
    });
    return this.wireframe;
  }

  async _fetchGlb(fullUrl) {
    const cached = this.cache.get(fullUrl);
    if (cached) return cached;
    const resp = await fetch(fullUrl);
    if (!resp.ok) throw new Error(`HTTP ${resp.status} for ${fullUrl}`);
    const buf = await resp.arrayBuffer();
    this.cache.put(fullUrl, buf);
    return buf;
  }

  _parseGlb(arrayBuffer) {
    return new Promise((resolve, reject) => {
      this.gltfLoader.parse(arrayBuffer.slice(0), '', resolve, reject);
    });
  }

  async loadSceneManifest(manifest, lodTier, resolveUrlFn) {
    await this.applyEnvironment(manifest.lighting, this.isLightTheme);
    const t0 = performance.now();
    this.clearScene();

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

        const buf = await this._fetchGlb(resolveUrlFn(lod.url));
        const gltf = await this._parseGlb(buf);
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

        this.materialEnhancer.enhanceFurnitureNode(root, obj, manifest.lighting);

        root.traverse((n) => {
          if (n.isMesh) {
            n.castShadow = true;
            n.receiveShadow = true;
            n.userData.objectId = obj.id;
            if (n.material) {
              n.material.wireframe = this.wireframe;
              if ('envMapIntensity' in n.material && !n.material.envMapIntensity) {
                n.material.envMapIntensity = 1.15;
              }
            }
          }
        });

        this.sceneGroup.add(root);
        this.objectNodes.set(obj.id, root);
      }),
    );

    const loadMs = Math.round(performance.now() - t0);
    const savingsPct =
      highBytes > 0 ? Math.max(0, Math.round((1 - totalBytes / highBytes) * 1000) / 10) : 0;

    return {
      totalTris,
      totalBytes,
      savingsPct,
      loadMs,
      cacheHitPct: this.cache.hitRatePct(),
    };
  }

  _startLoop() {
    let frames = 0;
    let lastFpsTime = performance.now();

    const tick = (now) => {
      requestAnimationFrame(tick);

      if (this.cameraAnim) {
        const t = Math.min(1, (now - this.cameraAnim.startTime) / this.cameraAnim.durationMs);
        const ease = 1 - Math.pow(1 - t, 3);
        this.camera.position.lerpVectors(this.cameraAnim.startPos, this.cameraAnim.endPos, ease);
        this.controls.target.lerpVectors(
          this.cameraAnim.startTarget,
          this.cameraAnim.endTarget,
          ease,
        );
        if (t >= 1) this.cameraAnim = null;
      }

      this.sequencer.update(now);
      this.controls.update();
      this.storeOverlay.updateScreenProjections();
      this.composer.render();

      frames++;
      if (now - lastFpsTime >= 600) {
        const fps = Math.round((frames * 1000) / (now - lastFpsTime));
        if (this.onFpsUpdate) this.onFpsUpdate(fps);
        frames = 0;
        lastFpsTime = now;
      }
    };
    requestAnimationFrame(tick);
  }
}
