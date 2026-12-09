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
import { AmbientEffectsEngine } from './AmbientEffectsEngine.js';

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

    const w = this.container.clientWidth || window.innerWidth;
    const h = this.container.clientHeight || window.innerHeight;
    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      preserveDrawingBuffer: true,
      powerPreference: 'high-performance',
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(w, h);
    this.renderer.toneMapping = THREE.AgXToneMapping ?? THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();

    this.camera = new THREE.PerspectiveCamera(38, w / Math.max(1, h), 0.05, 70);
    this.defaultCamPos = new THREE.Vector3(2.85, 1.72, 3.85);
    this.defaultTarget = new THREE.Vector3(0.0, 0.68, -0.22);
    this.camera.position.copy(this.defaultCamPos);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.055;
    this.controls.target.copy(this.defaultTarget);
    this.controls.maxPolarAngle = Math.PI * 0.49;
    this.controls.minDistance = 0.55;
    this.controls.maxDistance = 26.0;

    this.composer = new EffectComposer(this.renderer);
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.bloomPass = new UnrealBloomPass(
      new THREE.Vector2(w, h),
      0.14, // soft cinema bloom for warm lanterns, lightboxes & B1 signage glow
      0.46,
      0.94, // subtle controlled threshold so crisp white signage never blows out
    );
    this.composer.addPass(this.bloomPass);
    this.composer.addPass(new OutputPass());

    this.envRig = new EnvironmentRig(this.renderer, this.scene, this.bloomPass);
    this.architecture = new SceneArchitecture(this.scene);
    this.sequencer = new CameraSequencer(this.camera, this.controls);
    this.materialEnhancer = new MaterialEnhancer();
    this.ambientEffects = new AmbientEffectsEngine(this.scene);
    this.activeManifest = null;
    this.storeOverlay = new StoreOverlayEngine(
      this.scene,
      this.camera,
      document.getElementById('spatial-pins-layer'),
    );

    this.sceneGroup = new THREE.Group();
    this.scene.add(this.sceneGroup);
    this.portalGrid = new THREE.GridHelper(18, 36, 0x3b4252, 0x20242c);
    this.portalGrid.position.y = -0.015;
    this.portalGrid.visible = false;
    this.scene.add(this.portalGrid);

    // Sleek matte shadow-catching architectural diorama ground stage for outdoor real-video 3D buildings
    this.dioramaFloorMat = new THREE.MeshStandardMaterial({
      color: 0x101216,
      roughness: 0.92,
      metalness: 0.04,
    });
    this.dioramaFloor = new THREE.Mesh(new THREE.PlaneGeometry(54, 54), this.dioramaFloorMat);
    this.dioramaFloor.rotation.x = -Math.PI / 2;
    this.dioramaFloor.position.y = -0.025;
    this.dioramaFloor.receiveShadow = true;
    this.dioramaFloor.visible = false;
    this.scene.add(this.dioramaFloor);

    const dracoLoader = new DRACOLoader();
    dracoLoader.setDecoderPath('https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/draco/');
    this.gltfLoader = new GLTFLoader();
    this.gltfLoader.setDRACOLoader(dracoLoader);

    this._bindEvents();
    this._startLoop();
  }

  resizeToContainer() {
    const w = Math.max(1, this.container.clientWidth || window.innerWidth);
    const h = Math.max(1, this.container.clientHeight || window.innerHeight);
    const aspect = w / h;
    this.camera.fov = aspect < 0.85 ? 56 : 38;
    this.camera.aspect = aspect;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
    this.composer.setSize(w, h);
    this.storeOverlay.setViewportSize(w, h);
  }

  _bindEvents() {
    window.addEventListener('resize', () => this.resizeToContainer());
    if (typeof ResizeObserver !== 'undefined') {
      new ResizeObserver(() => this.resizeToContainer()).observe(this.container);
    }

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
      const rect = this.renderer.domElement.getBoundingClientRect();
      if (rect.width < 1 || rect.height < 1) return;
      pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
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
    if (this.dioramaFloorMat) {
      this.dioramaFloorMat.color.setHex(isLightTheme ? 0xe7eaf0 : 0x101216);
    }
    if (this.dioramaFloor?.visible) {
      const gridColor = isLightTheme ? 0xcfd5df : 0x252a34;
      const gm = this.portalGrid.material;
      if (Array.isArray(gm)) gm.forEach((m) => m.color.setHex(gridColor));
      else if (gm) gm.color.setHex(gridColor);
    }
    await this.envRig.applyPreset(presetName, isLightTheme);
    if (this.dioramaFloor?.visible) {
      this.scene.background = new THREE.Color(isLightTheme ? 0xeef1f5 : 0x0d0f13);
      this.scene.fog = new THREE.FogExp2(isLightTheme ? 0xeef1f5 : 0x0d0f13, 0.022);
      if (this.activeManifest) {
        this.ambientEffects.configureForManifest(this.activeManifest, isLightTheme);
      }
    }
    if (this.highlightBox) {
      this.highlightBox.material.color.setHex(isLightTheme ? 0x18181b : 0xf4f4f5);
    }
  }

  setStoreOverlays(manifest, persona, onPinClick, loc = {}) {
    this.storeOverlay.buildForManifest(manifest, persona, onPinClick, loc);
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
    this.activeManifest = manifest;
    const isOutdoorArch = manifest.scene_type === 'real_video_architecture';
    this.architecture.setVisible(!isOutdoorArch);
    this.dioramaFloor.visible = isOutdoorArch;
    this.portalGrid.visible = isOutdoorArch;
    this.envRig.setOutdoorMode(isOutdoorArch);
    if (isOutdoorArch) {
      const gm = this.portalGrid.material;
      const gColor = this.isLightTheme ? 0xcfd5df : 0x252a34;
      if (Array.isArray(gm)) {
        gm.forEach((m) => {
          m.color.setHex(gColor);
          m.opacity = this.isLightTheme ? 0.55 : 0.42;
          m.transparent = true;
        });
      } else if (gm) {
        gm.color.setHex(gColor);
        gm.opacity = this.isLightTheme ? 0.55 : 0.42;
        gm.transparent = true;
      }
      // Hero 3/4 architectural diorama overview camera showing gables, side walls & interior depth
      this.controls.maxDistance = 26.0;
      this.defaultCamPos.set(3.85, 6.75, 16.45);
      this.defaultTarget.set(0.0, 1.55, -0.35);
    } else {
      this.controls.maxDistance = 9.5;
      this.defaultCamPos.set(2.85, 2.25, 4.35);
      this.defaultTarget.set(0.0, 0.85, -0.35);
    }

    this.controls.minAzimuthAngle = -Infinity;
    this.controls.maxAzimuthAngle = Infinity;
    this.controls.minPolarAngle = 0.14;
    this.controls.maxPolarAngle = Math.PI / 2 - 0.03;
    this.bloomPass.strength = isOutdoorArch ? (this.isLightTheme ? 0.06 : 0.14) : 0.12;
    await this.applyEnvironment(manifest.lighting, this.isLightTheme);
    this.ambientEffects.configureForManifest(manifest, this.isLightTheme);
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

        const verSuffix = lod.sha256 ? `?v=${lod.sha256.slice(0, 8)}` : '';
        const buf = await this._fetchGlb(resolveUrlFn(lod.url) + verSuffix);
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

        // Preserve exact baked signage textures & Colab Hunyuan3D-2 UV textures/PBR maps on architectural buildings
        if (!isOutdoorArch) {
          this.materialEnhancer.enhanceFurnitureNode(root, obj, manifest.lighting);
        }

        root.traverse((n) => {
          if (n.isMesh) {
            const isGlass = Boolean(n.material?.transparent && n.material?.opacity < 0.92);
            n.castShadow = !isGlass;
            n.receiveShadow = true;
            n.userData.objectId = obj.id;
            if (n.material) {
              n.material.wireframe = this.wireframe;
              if (isGlass) {
                n.material.depthWrite = false;
                n.material.opacity = Math.min(n.material.opacity, 0.06);
                n.material.roughness = Math.max(n.material.roughness ?? 0.06, 0.06);
                n.material.envMapIntensity = 0.14;
              }
              if (n.geometry?.attributes?.color) {
                n.material.vertexColors = true;
              }
              if (n.material.map) {
                n.material.map.anisotropy = 8;
              }
              if (n.material.normalMap) {
                n.material.normalMap.anisotropy = 8;
              }
              if (n.material.roughnessMap) {
                n.material.roughnessMap.anisotropy = 8;
              }
              if ('envMapIntensity' in n.material && !isGlass && !n.material.envMapIntensity) {
                n.material.envMapIntensity = isOutdoorArch ? 1.02 : 1.15;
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

  _createSurfelSplatMaterial(lodTier) {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const baseScale = lodTier === 'low' ? 44.0 : lodTier === 'mid' ? 31.0 : 22.0;
    return new THREE.ShaderMaterial({
      uniforms: {
        uPointScale: { value: baseScale * dpr },
      },
      vertexShader: `
        attribute vec4 color;
        varying vec3 vColor;
        uniform float uPointScale;
        void main() {
          vColor = color.rgb;
          vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
          float dist = max(-mvPosition.z, 0.35);
          gl_PointSize = clamp(uPointScale / dist, 2.6, 20.0);
          gl_Position = projectionMatrix * mvPosition;
        }
      `,
      fragmentShader: `
        varying vec3 vColor;
        void main() {
          vec2 c = gl_PointCoord - vec2(0.5);
          float r2 = dot(c, c);
          if (r2 > 0.25) discard;
          // Convert sRGB uint8 vertex color into linear space for AgX OutputPass
          vec3 lin = pow(max(vColor, vec3(0.0)), vec3(2.2));
          gl_FragColor = vec4(lin, 1.0);
        }
      `,
      depthTest: true,
      depthWrite: true,
    });
  }

  _buildCameraTrajectoryGroup(trajPoints) {
    if (!Array.isArray(trajPoints) || trajPoints.length < 2) return null;
    const grp = new THREE.Group();
    const pts = trajPoints.map((p) => new THREE.Vector3(p[0], p[1], p[2]));
    const curve = new THREE.CatmullRomCurve3(pts);
    const geo = new THREE.BufferGeometry().setFromPoints(curve.getPoints(32));
    const lineMat = new THREE.LineBasicMaterial({
      color: this.isLightTheme ? 0x2563eb : 0x60a5fa,
      transparent: true,
      opacity: 0.65,
    });
    grp.add(new THREE.Line(geo, lineMat));

    const nodeGeo = new THREE.SphereGeometry(0.018, 8, 8);
    const nodeMat = new THREE.MeshBasicMaterial({
      color: this.isLightTheme ? 0x1d4ed8 : 0x93c5fd,
      transparent: true,
      opacity: 0.78,
    });
    pts.forEach((v) => {
      const m = new THREE.Mesh(nodeGeo, nodeMat);
      m.position.copy(v);
      grp.add(m);
    });
    return grp;
  }

  async loadPortalSlice(manifest, portal, lodTier, resolveUrlFn) {
    // Hide synthetic studio room walls so the real multi-view VGGT-1B 3D reconstruction sits cleanly on the reference grid
    this.architecture.setVisible(false);
    this.portalGrid.visible = true;
    const gridMat = this.portalGrid.material;
    const gridColor = this.isLightTheme ? 0xd0d5dd : 0x2a2f3a;
    if (Array.isArray(gridMat)) {
      gridMat.forEach((m) => {
        m.color.setHex(gridColor);
        m.opacity = this.isLightTheme ? 0.55 : 0.45;
        m.transparent = true;
      });
    } else if (gridMat) {
      gridMat.color.setHex(gridColor);
      gridMat.opacity = this.isLightTheme ? 0.55 : 0.45;
      gridMat.transparent = true;
    }

    this.storeOverlay.clear();
    await this.applyEnvironment(manifest.lighting, this.isLightTheme);
    this.scene.background = new THREE.Color(this.isLightTheme ? 0xf3f4f6 : 0x0b0d11);
    this.bloomPass.strength = 0.0; // Preserve 100% faithful real-camera RGB colors

    const t0 = performance.now();
    this.clearScene();

    const lod = portal.lods[lodTier] || portal.lods.high || portal.lods.mid || portal.lods.low;
    const highBytes = portal.lods.high ? portal.lods.high.size_bytes : lod.size_bytes;
    const verSuffix = lod.sha256 ? `?v=${lod.sha256.slice(0, 8)}` : '';
    const buf = await this._fetchGlb(resolveUrlFn(lod.url) + verSuffix);
    const gltf = await this._parseGlb(buf);
    const root = gltf.scene;

    let isPointSplat = false;
    root.traverse((n) => {
      if (n.isPoints) {
        isPointSplat = true;
        n.userData.objectId = portal.id;
        n.material = this._createSurfelSplatMaterial(lodTier);
      } else if (n.isMesh) {
        n.userData.objectId = portal.id;
        const tex = n.material?.map || null;
        if (tex) {
          tex.colorSpace = THREE.SRGBColorSpace;
          n.material = new THREE.MeshBasicMaterial({
            map: tex,
            side: THREE.DoubleSide,
            wireframe: this.wireframe,
          });
        } else if (n.material) {
          n.material.side = THREE.DoubleSide;
          n.material.wireframe = this.wireframe;
        }
      }
    });

    this.sceneGroup.add(root);
    this.objectNodes.set(portal.id, root);

    // Visualize reconstructed multi-view camera path from VGGT-1B if present
    if (portal.camera_trajectory && portal.camera_trajectory.length >= 2) {
      const trajGroup = this._buildCameraTrajectoryGroup(portal.camera_trajectory);
      if (trajGroup) this.sceneGroup.add(trajGroup);
    }

    // Full 360-degree free orbit for multi-view VGGT-1B 3D clouds!
    this.controls.minAzimuthAngle = -Infinity;
    this.controls.maxAzimuthAngle = Infinity;
    this.controls.minPolarAngle = 0.15;
    this.controls.maxPolarAngle = Math.PI - 0.25;

    // Frame camera smoothly from VGGT-1B calibrated anchor camera & target
    const box = new THREE.Box3().setFromObject(root);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const cp = portal.camera_position;
    const ct = portal.camera_target;
    if (cp && ct) {
      const targetV = new THREE.Vector3(ct.x, ct.y, ct.z);
      const rawPos = new THREE.Vector3(cp.x, cp.y, cp.z);
      const ray = rawPos.clone().sub(targetV);
      if (ray.length() < 0.8) ray.set(0.35, 0.15, 2.8);
      const clampedDist = Math.min(4.2, Math.max(2.0, ray.length()));
      ray.normalize().multiplyScalar(clampedDist);
      const framedPos = targetV.clone().add(ray);
      this.animateCameraTo(framedPos, targetV, 520);
    } else {
      const dist = Math.max(size.y * 0.9, size.x * 0.72, 3.2);
      const yaw = (portal.step_index % 2 === 1 ? 1 : -1) * 0.35;
      this.animateCameraTo(
        new THREE.Vector3(
          center.x + Math.sin(yaw) * dist,
          center.y + 0.22 * size.y,
          center.z + Math.cos(yaw) * dist,
        ),
        center,
        520,
      );
    }

    const loadMs = Math.round(performance.now() - t0);
    const savingsPct =
      highBytes > 0 ? Math.max(0, Math.round((1 - lod.size_bytes / highBytes) * 1000) / 10) : 0;

    return {
      totalTris: lod.triangles,
      totalBytes: lod.size_bytes,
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
      this.ambientEffects.update(now);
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
