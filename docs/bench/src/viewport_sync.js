/**
 * Reuses SpatialForge's Three.js RendererCore to keep a live 3D viewport synchronized
 * with the exact camera pose, FOV, and LOD tier of any benchmark task or replay step.
 */
import * as THREE from 'three';
import { RendererCore } from '../../src/engine/RendererCore.js';

export class SyncedViewport3D {
  constructor(containerEl) {
    this.container = containerEl;
    this.rendererCore = null;
    this.activeSceneId = null;
    this.activeLod = null;
    this.lastPose = null;
    this.loadingPromise = null;
  }

  ensureInit() {
    if (this.rendererCore) return;
    // Provide a dummy hidden pin container if none exists so RendererCore initializes cleanly
    if (!document.getElementById('spatial-pins-layer')) {
      const pins = document.createElement('div');
      pins.id = 'spatial-pins-layer';
      pins.style.display = 'none';
      document.body.appendChild(pins);
    }
    this.rendererCore = new RendererCore(this.container, null, null);
    this.rendererCore.setOverlaysVisible(false);
  }

  setLightTheme(isLight) {
    if (!this.rendererCore) return;
    if (this.rendererCore.activeManifest) {
      this.rendererCore.applyEnvironment(this.rendererCore.activeManifest.lighting, isLight);
    } else {
      this.rendererCore.isLightTheme = isLight;
    }
  }

  async syncToView(viewRecord) {
    if (!viewRecord || !viewRecord.camera) return;
    this.ensureInit();
    const seq = (this._syncSeq = (this._syncSeq || 0) + 1);
    this.lastPose = viewRecord.camera;
    const { scene_id: sceneId, lod_tier: lodTier } = viewRecord;

    if (this.activeSceneId !== sceneId || this.activeLod !== lodTier) {
      const resp = await fetch(`../scenes/${sceneId}/scene.json`);
      if (!resp.ok) throw new Error(`Failed loading scene manifest ${sceneId}`);
      const manifest = await resp.json();
      if (seq !== this._syncSeq) return;
      await this.rendererCore.loadSceneManifest(manifest, lodTier, (url) => `../${url}`);
      if (seq !== this._syncSeq) return;
      if (this.rendererCore.ambientEffects?.group) {
        this.rendererCore.ambientEffects.group.visible = false;
      }
      this.rendererCore.setOverlaysVisible(false);
      this.activeSceneId = sceneId;
      this.activeLod = lodTier;
    }

    if (seq === this._syncSeq) {
      this.applyCameraPose(viewRecord.camera);
    }
  }

  applyCameraPose(pose = this.lastPose) {
    if (!this.rendererCore || !pose) return;
    this.rendererCore.resizeToContainer();
    const cam = this.rendererCore.camera;
    cam.fov = pose.fov_deg || 42;
    const w = Math.max(1, this.container.clientWidth || 640);
    const h = Math.max(1, this.container.clientHeight || 400);
    cam.aspect = w / h;
    cam.updateProjectionMatrix();

    const pos = new THREE.Vector3(pose.position.x, pose.position.y, pose.position.z);
    const target = new THREE.Vector3(pose.look_at.x, pose.look_at.y, pose.look_at.z);
    this.rendererCore.animateCameraTo(pos, target, 320);
  }

  resize() {
    if (this.rendererCore) {
      this.rendererCore.resizeToContainer();
    }
  }
}
