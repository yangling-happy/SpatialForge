import * as THREE from 'three';

/**
 * SpatialForge Lightweight Architectural Ambient VFX & Local Lighting Rig (60–120 FPS).
 *
 * Adds subtle lifelike atmosphere and scene-calibrated local warm point lights without adding
 * geometry overhead or blowing out crisp architectural typography:
 *  - real_sz_baozi: rising warm bamboo-steamer vapor wisps + open-kitchen warm point light
 *  - real_sh_mall: moving descending escalator LED flow markers + B1 neon/showcase point lights
 *  - real_bj_hutong: gentle falling winter snowflakes + breathing crimson lantern & cafe warmth
 */
export class AmbientEffectsEngine {
  constructor(scene) {
    this.scene = scene;
    this.group = new THREE.Group();
    this.scene.add(this.group);

    this.mode = null;
    this.steamPoints = null;
    this.steamSeeds = null;
    this.snowPoints = null;
    this.snowSeeds = null;
    this.escalatorStrips = [];
    this.breathingLights = [];
  }

  _clear() {
    while (this.group.children.length > 0) {
      const child = this.group.children.pop();
      child.traverse((n) => {
        if (n.geometry) n.geometry.dispose();
        if (n.material) {
          if (n.material.map) n.material.map.dispose();
          n.material.dispose();
        }
      });
    }
    this.steamPoints = null;
    this.steamSeeds = null;
    this.snowPoints = null;
    this.snowSeeds = null;
    this.escalatorStrips = [];
    this.breathingLights = [];
    this.mode = null;
  }

  _makeSoftParticleTexture(rgbStr) {
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const ctx = c.getContext('2d');
    const g = ctx.createRadialGradient(32, 32, 2, 32, 32, 30);
    g.addColorStop(0, `rgba(${rgbStr}, 0.92)`);
    g.addColorStop(0.42, `rgba(${rgbStr}, 0.36)`);
    g.addColorStop(1, `rgba(${rgbStr}, 0.0)`);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 64, 64);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  configureForManifest(manifest, isLightTheme = false) {
    this._clear();
    if (!manifest || manifest.scene_type !== 'real_video_architecture') return;

    const sid = manifest.scene_id;
    this.mode = sid;
    const lightMul = isLightTheme ? 0.55 : 1.0;

    if (sid === 'real_sz_baozi') {
      // Warm open-kitchen overhead interior spill + menu lightbox glow
      const kitchenLight = new THREE.PointLight(0xffdca8, 3.8 * lightMul, 6.2, 1.6);
      kitchenLight.position.set(2.55, 2.05, -1.45);
      this.group.add(kitchenLight);

      const steamerLight = new THREE.PointLight(0xffe7bd, 2.2 * lightMul, 4.4, 1.7);
      steamerLight.position.set(1.25, 1.85, -0.15);
      this.group.add(steamerLight);
      this.breathingLights.push({ light: steamerLight, base: 2.2 * lightMul, speed: 1.8, amp: 0.28 });

      // Gentle rising steam wisps above bamboo steamer tower (x=1.25, y=1.35..2.85, z=-0.25)
      const count = 42;
      const positions = new Float32Array(count * 3);
      const seeds = new Float32Array(count * 4);
      for (let i = 0; i < count; i++) {
        seeds[i * 4 + 0] = (Math.random() - 0.5) * 0.52;
        seeds[i * 4 + 1] = Math.random(); // phase 0..1
        seeds[i * 4 + 2] = (Math.random() - 0.5) * 0.38;
        seeds[i * 4 + 3] = 0.24 + Math.random() * 0.22; // speed
        positions[i * 3 + 0] = 1.25 + seeds[i * 4 + 0];
        positions[i * 3 + 1] = 1.42 + seeds[i * 4 + 1] * 1.35;
        positions[i * 3 + 2] = -0.25 + seeds[i * 4 + 2];
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
      const mat = new THREE.PointsMaterial({
        size: 0.34,
        map: this._makeSoftParticleTexture(isLightTheme ? '230,234,240' : '255,250,242'),
        transparent: true,
        opacity: isLightTheme ? 0.34 : 0.28,
        depthWrite: false,
        blending: THREE.NormalBlending,
      });
      this.steamPoints = new THREE.Points(geo, mat);
      this.steamSeeds = seeds;
      this.group.add(this.steamPoints);
    } else if (sid === 'real_sh_mall') {
      // Warm-cool B1 commercial mall lighting + pink anime showcase glow + escalator comb accent
      const leftShopLight = new THREE.PointLight(0xffe6bf, 3.2 * lightMul, 5.5, 1.5);
      leftShopLight.position.set(-2.95, 2.05, -1.55);
      this.group.add(leftShopLight);

      const animeShopLight = new THREE.PointLight(0xffa8e6, 3.4 * lightMul, 5.5, 1.5);
      animeShopLight.position.set(3.05, 2.0, -1.55);
      this.group.add(animeShopLight);

      const escLight = new THREE.PointLight(0xffd28a, 2.4 * lightMul, 5.2, 1.6);
      escLight.position.set(0.1, 2.45, 0.9);
      this.group.add(escLight);

      // Animated subtle glowing LED pulses gliding cleanly down both escalator lanes
      const markerGeo = new THREE.BoxGeometry(0.14, 0.025, 0.06);
      const markerMat = new THREE.MeshBasicMaterial({
        color: 0xfef08a,
        transparent: true,
        opacity: isLightTheme ? 0.65 : 0.85,
      });
      const lanes = [-0.66, 0.86]; // dual escalator banks centered around x=0.10
      for (const lx of lanes) {
        for (let k = 0; k < 5; k++) {
          const m = new THREE.Mesh(markerGeo, markerMat);
          this.group.add(m);
          this.escalatorStrips.push({ mesh: m, x: lx, phase: k / 5 });
        }
      }
    } else if (sid === 'real_bj_hutong') {
      // Warm glowing café interior + crimson colonnade lantern spill
      const cafeWarm = new THREE.PointLight(0xffb86c, 4.4 * lightMul, 6.4, 1.5);
      cafeWarm.position.set(2.75, 1.9, -1.35);
      this.group.add(cafeWarm);

      for (const lx of [-3.65, -2.35, -1.05]) {
        const lLight = new THREE.PointLight(0xff6b42, 2.0 * lightMul, 4.2, 1.7);
        lLight.position.set(lx, 2.05, -0.42);
        this.group.add(lLight);
        this.breathingLights.push({
          light: lLight,
          base: 2.0 * lightMul,
          speed: 1.5 + Math.abs(lx) * 0.25,
          amp: 0.24,
        });
      }

      // Gentle falling winter snowflakes over the hutong courtyard
      const count = 90;
      const positions = new Float32Array(count * 3);
      const seeds = new Float32Array(count * 4);
      for (let i = 0; i < count; i++) {
        seeds[i * 4 + 0] = (Math.random() - 0.5) * 9.8; // base x
        seeds[i * 4 + 1] = Math.random() * 5.2; // y
        seeds[i * 4 + 2] = (Math.random() - 0.5) * 6.8; // z
        seeds[i * 4 + 3] = 0.28 + Math.random() * 0.28; // fall speed
        positions[i * 3 + 0] = seeds[i * 4 + 0];
        positions[i * 3 + 1] = seeds[i * 4 + 1];
        positions[i * 3 + 2] = seeds[i * 4 + 2];
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
      const mat = new THREE.PointsMaterial({
        size: 0.14,
        map: this._makeSoftParticleTexture(isLightTheme ? '186,204,228' : '244,248,255'),
        transparent: true,
        opacity: isLightTheme ? 0.55 : 0.72,
        depthWrite: false,
      });
      this.snowPoints = new THREE.Points(geo, mat);
      this.snowSeeds = seeds;
      this.group.add(this.snowPoints);
    }
  }

  update(nowMs) {
    const t = nowMs * 0.001;

    if (this.steamPoints && this.steamSeeds) {
      const pos = this.steamPoints.geometry.attributes.position;
      const n = pos.count;
      for (let i = 0; i < n; i++) {
        const ox = this.steamSeeds[i * 4 + 0];
        const phase = this.steamSeeds[i * 4 + 1];
        const oz = this.steamSeeds[i * 4 + 2];
        const spd = this.steamSeeds[i * 4 + 3];
        const u = (phase + t * spd) % 1.0;
        const drift = Math.sin(t * 1.4 + i) * 0.08 * u;
        pos.setXYZ(i, 1.25 + ox * (0.7 + u * 0.9) + drift, 1.38 + u * 1.45, -0.25 + oz * (0.7 + u * 0.8));
      }
      pos.needsUpdate = true;
    }

    if (this.snowPoints && this.snowSeeds) {
      const pos = this.snowPoints.geometry.attributes.position;
      const n = pos.count;
      for (let i = 0; i < n; i++) {
        const bx = this.snowSeeds[i * 4 + 0];
        const by = this.snowSeeds[i * 4 + 1];
        const bz = this.snowSeeds[i * 4 + 2];
        const spd = this.snowSeeds[i * 4 + 3];
        const y = 5.4 - ((5.4 - by + t * spd) % 5.1);
        const sway = Math.sin(t * 0.9 + i * 0.7) * 0.22;
        pos.setXYZ(i, bx + sway, Math.max(0.25, y), bz + Math.cos(t * 0.7 + i) * 0.14);
      }
      pos.needsUpdate = true;
    }

    if (this.escalatorStrips.length > 0) {
      for (const item of this.escalatorStrips) {
        // Flow smoothly from top rear (-Z = -1.20, Y = 1.30) down to bottom plaza (+Z = +1.55, Y = 0.26)
        const u = (item.phase + t * 0.24) % 1.0;
        const z = -1.10 + u * 2.54;
        const y = 1.32 - u * 1.04;
        item.mesh.position.set(item.x, y, z);
      }
    }

    if (this.breathingLights.length > 0) {
      for (const entry of this.breathingLights) {
        entry.light.intensity = entry.base * (1.0 + Math.sin(t * entry.speed) * entry.amp);
      }
    }
  }
}
