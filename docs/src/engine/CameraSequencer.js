import * as THREE from 'three';

/**
 * Smooth Catmull-Rom cinematic camera sequencer for guided gallery tours
 * and deterministic high-FPS video capture.
 */
export class CameraSequencer {
  constructor(camera, controls) {
    this.camera = camera;
    this.controls = controls;
    this.active = false;
    this.startTime = 0;
    this.durationMs = 12000;
    this.keyframes = [
      { pos: new THREE.Vector3(2.45, 1.55, 2.75), target: new THREE.Vector3(0.0, 0.76, -0.15) },
      { pos: new THREE.Vector3(0.45, 1.32, 2.45), target: new THREE.Vector3(-0.05, 0.85, -0.10) },
      { pos: new THREE.Vector3(-2.15, 1.48, 2.20), target: new THREE.Vector3(0.0, 0.78, -0.15) },
      { pos: new THREE.Vector3(-1.35, 2.05, 2.85), target: new THREE.Vector3(0.15, 0.72, -0.25) },
      { pos: new THREE.Vector3(2.45, 1.55, 2.75), target: new THREE.Vector3(0.0, 0.76, -0.15) },
    ];
    this.posCurve = new THREE.CatmullRomCurve3(this.keyframes.map((k) => k.pos), true);
    this.targetCurve = new THREE.CatmullRomCurve3(this.keyframes.map((k) => k.target), true);
  }

  start(durationMs = 14000) {
    this.durationMs = durationMs;
    this.startTime = performance.now();
    this.active = true;
  }

  stop() {
    this.active = false;
  }

  toggle() {
    if (this.active) this.stop();
    else this.start();
    return this.active;
  }

  setProgress(u) {
    const wrapped = ((u % 1) + 1) % 1;
    const p = this.posCurve.getPointAt(wrapped);
    const t = this.targetCurve.getPointAt(wrapped);
    this.camera.position.copy(p);
    this.controls.target.copy(t);
    this.controls.update();
  }

  update(now) {
    if (!this.active) return;
    const u = ((now - this.startTime) / this.durationMs) % 1;
    this.setProgress(u);
  }
}
