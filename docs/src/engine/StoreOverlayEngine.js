import * as THREE from 'three';

/**
 * SpatialForge Store 3D Overlay Engine
 *
 * Renders architectural 3D floor navigation routes (Catmull-Rom tubular ribbon + directional
 * waypoint rings + subtle heading arrows) and projects clickable 3D spatial anchor pins
 * (Rider Waypoints vs. Consumer Transparent Kitchen Audit Pins) onto screen space.
 */
export class StoreOverlayEngine {
  constructor(scene, camera, pinsContainerEl) {
    this.scene = scene;
    this.camera = camera;
    this.pinsContainer = pinsContainerEl;
    this.isLightTheme = false;
    this.visible = true;
    this.activePersona = 'rider';
    this.activeStepIndex = null;
    this.activeAuditId = null;

    this.routeGroup = new THREE.Group();
    this.stemsGroup = new THREE.Group();
    this.scene.add(this.routeGroup);
    this.scene.add(this.stemsGroup);

    this.projectedPins = []; // { id, kind, worldPos: THREE.Vector3, el: HTMLElement }
    this._projVec = new THREE.Vector3();
    this.panelMargins = { left: 305, right: 305, top: 78, bottom: 88 };
    this.viewportSize = { width: window.innerWidth, height: window.innerHeight };
  }

  setPanelMargins(leftPx, rightPx, topPx = 78, bottomPx = 88) {
    this.panelMargins = { left: leftPx, right: rightPx, top: topPx, bottom: bottomPx };
    this.updateScreenProjections();
  }

  setViewportSize(width, height) {
    this.viewportSize = { width: Math.max(1, width), height: Math.max(1, height) };
    this.updateScreenProjections();
  }

  _disposeGroup(group) {
    while (group.children.length > 0) {
      const child = group.children.pop();
      child.traverse((n) => {
        if (n.geometry) n.geometry.dispose();
        if (n.material) {
          if (Array.isArray(n.material)) n.material.forEach((m) => m.dispose());
          else n.material.dispose();
        }
      });
    }
  }

  clear() {
    this._disposeGroup(this.routeGroup);
    this._disposeGroup(this.stemsGroup);
    this.projectedPins = [];
    if (this.pinsContainer) this.pinsContainer.innerHTML = '';
  }

  setVisible(visible) {
    this.visible = visible;
    this.routeGroup.visible = visible && this.activePersona === 'rider';
    this.stemsGroup.visible = visible;
    if (this.pinsContainer) {
      this.pinsContainer.classList.toggle('hidden', !visible);
    }
  }

  syncTheme(isLightTheme) {
    this.isLightTheme = isLightTheme;
    const routeColor = isLightTheme ? 0x18181b : 0xf4f4f5;
    const accentColor = isLightTheme ? 0x0f766e : 0x34d399;
    this.routeGroup.traverse((n) => {
      if (n.isMesh && n.material) {
        n.material.color.setHex(n.userData.isDestination ? accentColor : routeColor);
      }
    });
    this.stemsGroup.traverse((n) => {
      if (n.isMesh && n.material) {
        n.material.color.setHex(n.userData.isAudit ? accentColor : routeColor);
      }
    });
  }

  setActiveWaypoint(stepIndex) {
    this.activeStepIndex = stepIndex;
    for (const pin of this.projectedPins) {
      if (pin.kind === 'waypoint') {
        pin.el.classList.toggle('pin-active', pin.stepIndex === stepIndex);
      }
    }
  }

  setActiveAudit(auditId) {
    this.activeAuditId = auditId;
    for (const pin of this.projectedPins) {
      if (pin.kind === 'audit') {
        pin.el.classList.toggle('pin-active', pin.id === auditId);
      }
    }
  }

  buildForManifest(manifest, persona, onPinClick, loc = {}) {
    this.clear();
    this.activePersona = persona;
    if (!manifest) return;
    const sid = manifest.scene_id;
    const getWpLabel = (wp) => (loc.localizeWaypoint ? loc.localizeWaypoint(sid, wp).label : wp.label);
    const getAuditName = (item) => (loc.localizeAuditItem ? loc.localizeAuditItem(sid, item).areaName : item.area_name);

    const routeColor = this.isLightTheme ? 0x18181b : 0xf4f4f5;
    const accentColor = this.isLightTheme ? 0x0f766e : 0x34d399;

    // 1. Build 3D floor navigation path for Rider Mode
    const route = manifest.navigation_route;
    if (route && Array.isArray(route.waypoints) && route.waypoints.length >= 2) {
      const pts = route.waypoints.map(
        (wp) => new THREE.Vector3(wp.position.x, Math.max(0.035, wp.position.y), wp.position.z),
      );
      const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal', 0.4);

      // Primary architectural path ribbon
      const tubeGeo = new THREE.TubeGeometry(curve, 64, 0.024, 10, false);
      const tubeMat = new THREE.MeshStandardMaterial({
        color: routeColor,
        roughness: 0.35,
        metalness: 0.25,
        transparent: true,
        opacity: 0.88,
      });
      const tubeMesh = new THREE.Mesh(tubeGeo, tubeMat);
      tubeMesh.renderOrder = 2;
      this.routeGroup.add(tubeMesh);

      // Subtle directional heading cones spaced along path
      const coneGeo = new THREE.ConeGeometry(0.055, 0.13, 12);
      coneGeo.rotateX(Math.PI / 2);
      const coneMat = new THREE.MeshStandardMaterial({
        color: routeColor,
        roughness: 0.3,
        metalness: 0.35,
      });
      const up = new THREE.Vector3(0, 1, 0);
      for (const u of [0.18, 0.42, 0.66, 0.86]) {
        const p = curve.getPointAt(u);
        const tangent = curve.getTangentAt(u).normalize();
        const cone = new THREE.Mesh(coneGeo, coneMat.clone());
        cone.position.set(p.x, p.y + 0.015, p.z);
        const lookTarget = p.clone().add(tangent);
        cone.lookAt(lookTarget);
        cone.up.copy(up);
        this.routeGroup.add(cone);
      }

      // Floor waypoint anchor rings
      route.waypoints.forEach((wp, idx) => {
        const isLast = idx === route.waypoints.length - 1;
        const ringGeo = new THREE.RingGeometry(isLast ? 0.11 : 0.075, isLast ? 0.155 : 0.11, 28);
        ringGeo.rotateX(-Math.PI / 2);
        const ringMat = new THREE.MeshBasicMaterial({
          color: isLast ? accentColor : routeColor,
          transparent: true,
          opacity: isLast ? 0.95 : 0.72,
          side: THREE.DoubleSide,
        });
        const ring = new THREE.Mesh(ringGeo, ringMat);
        ring.userData.isDestination = isLast;
        ring.position.set(wp.position.x, 0.025, wp.position.z);
        this.routeGroup.add(ring);
      });
    }

    // 2. Build 3D Pin Stems & Zero-Occlusion Compact Anchor Badges (expand smoothly on hover/active)
    if (persona === 'rider' && route?.waypoints?.length) {
      route.waypoints.forEach((wp, idx) => {
        const isLast = idx === route.waypoints.length - 1;
        const stemHeight = isLast ? 0.54 : 0.36;
        this._addStem(wp.position.x, 0.03, wp.position.z, stemHeight, isLast ? accentColor : routeColor, false);

        const cleanLabel = getWpLabel(wp).replace(/^[①-⑩]\s*/, '');
        const el = document.createElement('button');
        el.type = 'button';
        el.title = cleanLabel;
        el.className = `spatial-pin pin-compact ${isLast ? 'pin-destination' : ''}`;
        el.innerHTML = `<span class="pin-badge">${wp.step_index}</span><span class="pin-text">${cleanLabel}</span>`;
        el.onclick = (e) => {
          e.stopPropagation();
          if (onPinClick) onPinClick('waypoint', wp);
        };
        this.pinsContainer?.appendChild(el);

        this.projectedPins.push({
          id: wp.id,
          kind: 'waypoint',
          stepIndex: wp.step_index,
          worldPos: new THREE.Vector3(wp.position.x, stemHeight + 0.08, wp.position.z),
          el,
        });
      });
    } else if (persona === 'consumer' && Array.isArray(manifest.kitchen_audit)) {
      manifest.kitchen_audit.forEach((item, idx) => {
        const baseY = Math.max(0.1, item.position.y - 0.16);
        const stemHeight = 0.24;
        this._addStem(item.position.x, baseY, item.position.z, stemHeight, accentColor, true);

        const areaName = getAuditName(item);
        const el = document.createElement('button');
        el.type = 'button';
        el.title = `${areaName} · ${item.score}/100`;
        el.className = 'spatial-pin pin-audit pin-compact';
        el.innerHTML = `<span class="pin-dot"></span><span class="pin-audit-idx">A${idx + 1}</span><span class="pin-text">${areaName}</span><span class="pin-score">${item.score}</span>`;
        el.onclick = (e) => {
          e.stopPropagation();
          if (onPinClick) onPinClick('audit', item);
        };
        this.pinsContainer?.appendChild(el);

        this.projectedPins.push({
          id: item.id,
          kind: 'audit',
          worldPos: new THREE.Vector3(item.position.x, baseY + stemHeight + 0.06, item.position.z),
          el,
        });
      });
    }

    this.routeGroup.visible = this.visible && persona === 'rider';
    this.stemsGroup.visible = this.visible;
    this.updateScreenProjections();
  }

  _addStem(x, yBase, z, height, colorHex, isAudit) {
    const geo = new THREE.CylinderGeometry(0.006, 0.006, height, 8);
    const mat = new THREE.MeshBasicMaterial({
      color: colorHex,
      transparent: true,
      opacity: 0.55,
    });
    const stem = new THREE.Mesh(geo, mat);
    stem.userData.isAudit = isAudit;
    stem.position.set(x, yBase + height / 2, z);
    this.stemsGroup.add(stem);

    const dotGeo = new THREE.SphereGeometry(0.022, 12, 12);
    const dotMat = new THREE.MeshBasicMaterial({ color: colorHex });
    const dot = new THREE.Mesh(dotGeo, dotMat);
    dot.userData.isAudit = isAudit;
    dot.position.set(x, yBase + height, z);
    this.stemsGroup.add(dot);
  }

  updateScreenProjections() {
    if (!this.visible || this.projectedPins.length === 0) return;
    const width = this.pinsContainer?.clientWidth || this.viewportSize.width || window.innerWidth;
    const height = this.pinsContainer?.clientHeight || this.viewportSize.height || window.innerHeight;
    const isNarrow = width <= 960;
    const leftM = isNarrow ? 22 : this.panelMargins.left;
    const rightM = isNarrow ? 22 : this.panelMargins.right;
    const topM = isNarrow ? 74 : this.panelMargins.top;
    const bottomM = isNarrow ? 150 : this.panelMargins.bottom;

    for (const pin of this.projectedPins) {
      this._projVec.copy(pin.worldPos).project(this.camera);
      if (this._projVec.z > 1 || this._projVec.z < -1) {
        pin.el.style.opacity = '0';
        pin.el.style.pointerEvents = 'none';
        continue;
      }
      const sx = (this._projVec.x * 0.5 + 0.5) * width;
      const sy = (-this._projVec.y * 0.5 + 0.5) * height;
      const inBounds = sx > leftM && sx < width - rightM && sy > topM && sy < height - bottomM;
      pin.el.style.transform = `translate3d(${sx.toFixed(1)}px, ${sy.toFixed(1)}px, 0) translate(-50%, -100%)`;
      pin.el.style.opacity = inBounds ? '1' : '0';
      pin.el.style.pointerEvents = inBounds ? 'auto' : 'none';
    }
  }
}
