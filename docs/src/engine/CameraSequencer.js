import * as THREE from 'three';

/**
 * Smooth Catmull-Rom cinematic camera sequencer + First-Person Rider Walkthrough engine.
 *
 * Supports:
 * 1) Orbit gallery touring for high-FPS showcase capture
 * 2) Realistic 1.52m eye-height first-person rider route walkthrough along `navigation_route`
 */
export class CameraSequencer {
  constructor(camera, controls) {
    this.camera = camera;
    this.controls = controls;
    this.active = false;
    this.mode = 'orbit'; // 'orbit' | 'walkthrough'
    this.startTime = 0;
    this.durationMs = 12000;

    this.keyframes = [
      { pos: new THREE.Vector3(2.45, 1.55, 2.75), target: new THREE.Vector3(0.0, 0.76, -0.15) },
      { pos: new THREE.Vector3(0.45, 1.32, 2.45), target: new THREE.Vector3(-0.05, 0.85, -0.1) },
      { pos: new THREE.Vector3(-2.15, 1.48, 2.2), target: new THREE.Vector3(0.0, 0.78, -0.15) },
      { pos: new THREE.Vector3(-1.35, 2.05, 2.85), target: new THREE.Vector3(0.15, 0.72, -0.25) },
      { pos: new THREE.Vector3(2.45, 1.55, 2.75), target: new THREE.Vector3(0.0, 0.76, -0.15) },
    ];
    this.posCurve = new THREE.CatmullRomCurve3(
      this.keyframes.map((k) => k.pos),
      true,
    );
    this.targetCurve = new THREE.CatmullRomCurve3(
      this.keyframes.map((k) => k.target),
      true,
    );

    this.walkRoute = null;
    this.walkPosCurve = null;
    this.walkLookCurve = null;
    this.onWalkUpdate = null;
    this.onWalkComplete = null;
  }

  start(durationMs = 14000) {
    this.mode = 'orbit';
    this.durationMs = durationMs;
    this.startTime = performance.now();
    this.active = true;
  }

  stop() {
    this.active = false;
  }

  toggle() {
    if (this.active && this.mode === 'orbit') {
      this.stop();
    } else {
      this.start();
    }
    return this.active && this.mode === 'orbit';
  }

  _prepareWalkCurves(route) {
    if (!route?.waypoints || route.waypoints.length < 2) return false;
    this.walkRoute = route;
    const eyeHeight = 1.48;
    const posPts = route.waypoints.map(
      (wp) => new THREE.Vector3(wp.position.x, eyeHeight, wp.position.z),
    );
    const lookPts = route.waypoints.map(
      (wp) => new THREE.Vector3(wp.look_at.x, wp.look_at.y, wp.look_at.z),
    );
    this.walkPosCurve = new THREE.CatmullRomCurve3(posPts, false, 'centripetal', 0.4);
    this.walkLookCurve = new THREE.CatmullRomCurve3(lookPts, false, 'centripetal', 0.4);
    return true;
  }

  startRiderWalkthrough(route, onWalkUpdate, onWalkComplete, durationMs = 10500) {
    if (!this._prepareWalkCurves(route)) return false;
    this.mode = 'walkthrough';
    this.durationMs = durationMs;
    this.startTime = performance.now();
    this.onWalkUpdate = onWalkUpdate;
    this.onWalkComplete = onWalkComplete;
    this.active = true;
    this.setWalkthroughProgress(0, route, onWalkUpdate);
    return true;
  }

  setWalkthroughProgress(u, route = this.walkRoute, onWalkUpdate = this.onWalkUpdate) {
    if (route && route !== this.walkRoute) {
      this._prepareWalkCurves(route);
    }
    if (!this.walkPosCurve || !this.walkLookCurve || !this.walkRoute) return null;
    const clamped = Math.max(0, Math.min(1, u));
    const eyePos = this.walkPosCurve.getPointAt(clamped);
    const lookTarget = this.walkLookCurve.getPointAt(clamped);

    // Subtle natural walking stride bob when in motion
    const bob = clamped > 0.02 && clamped < 0.98 ? Math.sin(clamped * Math.PI * 10) * 0.018 : 0;
    this.camera.position.set(eyePos.x, eyePos.y + bob, eyePos.z);
    this.controls.target.copy(lookTarget);
    this.controls.update();

    const wps = this.walkRoute.waypoints;
    const idx = Math.min(wps.length - 1, Math.floor(clamped * wps.length));
    const currentWp = wps[idx];
    const remainingM = Math.max(0, this.walkRoute.total_distance_m * (1 - clamped));

    const payload = {
      progress: clamped,
      waypoint: currentWp,
      stepIndex: currentWp.step_index,
      totalSteps: wps.length,
      remainingM: Math.round(remainingM * 10) / 10,
    };
    if (onWalkUpdate) onWalkUpdate(payload);
    return payload;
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
    if (this.mode === 'walkthrough') {
      const elapsed = now - this.startTime;
      const u = Math.min(1, elapsed / this.durationMs);
      this.setWalkthroughProgress(u, this.walkRoute, this.onWalkUpdate);
      if (u >= 1) {
        this.active = false;
        if (this.onWalkComplete) this.onWalkComplete();
      }
      return;
    }
    const u = ((now - this.startTime) / this.durationMs) % 1;
    this.setProgress(u);
  }
}
