import * as THREE from 'three';

/**
 * 3A Architectural Room Shell:
 * - Procedural 1024x1024 PBR poured concrete / stone floor (albedo + roughness + bump)
 * - Woven architectural gallery rug grounding the exhibition cluster
 * - Fluted acoustic timber/slate back wall slats, structural columns, baseboard, and soft indirect cove glow
 * - Adapts seamlessly between Studio Dark and Gallery Light themes
 */

function createArchitecturalConcreteTextures(isLight = false) {
  const size = 512;
  const cCanvas = document.createElement('canvas');
  const rCanvas = document.createElement('canvas');
  cCanvas.width = rCanvas.width = size;
  cCanvas.height = rCanvas.height = size;
  const cCtx = cCanvas.getContext('2d');
  const rCtx = rCanvas.getContext('2d');

  cCtx.fillStyle = isLight ? '#dcdad5' : '#1b1c1f';
  cCtx.fillRect(0, 0, size, size);
  rCtx.fillStyle = '#888888';
  rCtx.fillRect(0, 0, size, size);

  // Fine mineral grain & troweled micro-roughness variation
  for (let i = 0; i < 6500; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const rad = 0.8 + Math.random() * 4.5;
    const delta = Math.floor(Math.random() * 24) - 12;
    const base = isLight ? 214 : 28;
    const v = Math.max(0, Math.min(255, base + delta));
    cCtx.fillStyle = `rgba(${v},${v},${v - (isLight ? 4 : 0)},0.18)`;
    cCtx.fillRect(x, y, rad, rad);

    const rv = 90 + Math.floor(Math.random() * 120);
    rCtx.fillStyle = `rgba(${rv},${rv},${rv},0.16)`;
    rCtx.beginPath();
    rCtx.arc(x, y, rad * 1.8, 0, Math.PI * 2);
    rCtx.fill();
  }

  // Architectural expansion joints
  cCtx.strokeStyle = isLight ? 'rgba(130,126,120,0.32)' : 'rgba(0,0,0,0.45)';
  cCtx.lineWidth = 1.5;
  rCtx.strokeStyle = 'rgba(235,235,235,0.65)';
  rCtx.lineWidth = 2;
  for (let s = 0; s <= size; s += 128) {
    cCtx.beginPath(); cCtx.moveTo(s, 0); cCtx.lineTo(s, size); cCtx.stroke();
    cCtx.beginPath(); cCtx.moveTo(0, s); cCtx.lineTo(size, s); cCtx.stroke();
    rCtx.beginPath(); rCtx.moveTo(s, 0); rCtx.lineTo(s, size); rCtx.stroke();
    rCtx.beginPath(); rCtx.moveTo(0, s); rCtx.lineTo(size, s); rCtx.stroke();
  }

  const map = new THREE.CanvasTexture(cCanvas);
  const roughnessMap = new THREE.CanvasTexture(rCanvas);
  for (const t of [map, roughnessMap]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(8, 8);
    t.anisotropy = 8;
  }
  map.colorSpace = THREE.SRGBColorSpace;
  return { map, roughnessMap };
}

function createWovenRugTexture() {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#272624';
  ctx.fillRect(0, 0, size, size);

  for (let y = 0; y < size; y += 3) {
    for (let x = 0; x < size; x += 6) {
      const shift = (y % 6 === 0) ? 0 : 3;
      const v = 34 + Math.floor(Math.random() * 18);
      ctx.fillStyle = `rgb(${v + 2},${v},${v - 2})`;
      ctx.fillRect(x + shift, y, 4, 2);
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(14, 10);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export class SceneArchitecture {
  constructor(scene) {
    this.scene = scene;
    this.group = new THREE.Group();
    this.scene.add(this.group);

    this.darkFloorTex = createArchitecturalConcreteTextures(false);
    this.lightFloorTex = createArchitecturalConcreteTextures(true);
    this.rugTex = createWovenRugTexture();

    this._buildRoom();
  }

  _buildRoom() {
    // 1. Poured concrete gallery floor
    this.floorMat = new THREE.MeshStandardMaterial({
      map: this.darkFloorTex.map,
      roughnessMap: this.darkFloorTex.roughnessMap,
      bumpMap: this.darkFloorTex.roughnessMap,
      bumpScale: 0.012,
      roughness: 0.62,
      metalness: 0.14,
    });
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(26, 26), this.floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    this.group.add(floor);

    // 2. Woven architectural exhibition rug grounding the furniture zone
    this.rugMat = new THREE.MeshStandardMaterial({
      map: this.rugTex,
      bumpMap: this.rugTex,
      bumpScale: 0.008,
      roughness: 0.92,
      metalness: 0.0,
    });
    const rug = new THREE.Mesh(new THREE.BoxGeometry(4.2, 0.010, 3.1), this.rugMat);
    rug.position.set(0, 0.005, -0.18);
    rug.receiveShadow = true;
    this.group.add(rug);

    // 3. Architectural Back Wall + Baseboard + Crown Cove
    this.wallMat = new THREE.MeshStandardMaterial({
      color: 0x16171a,
      roughness: 0.84,
      metalness: 0.06,
      bumpMap: this.darkFloorTex.roughnessMap,
      bumpScale: 0.006,
    });
    const backWall = new THREE.Mesh(new THREE.BoxGeometry(10.8, 4.4, 0.22), this.wallMat);
    backWall.position.set(0, 2.2, -2.55);
    backWall.receiveShadow = true;
    this.group.add(backWall);

    // Recessed architectural baseboard
    this.trimMat = new THREE.MeshStandardMaterial({
      color: 0x0e0f12,
      roughness: 0.45,
      metalness: 0.55,
    });
    const baseboard = new THREE.Mesh(new THREE.BoxGeometry(10.6, 0.14, 0.04), this.trimMat);
    baseboard.position.set(0, 0.07, -2.43);
    baseboard.receiveShadow = true;
    this.group.add(baseboard);

    // 4. Fluted Vertical Timber/Architectural Slat Paneling behind focal zone
    this.slatMat = new THREE.MeshStandardMaterial({
      color: 0x2c221b,
      roughness: 0.58,
      metalness: 0.08,
    });
    const slatCount = 34;
    const totalSpan = 4.6;
    for (let i = 0; i < slatCount; i++) {
      const x = -totalSpan * 0.5 + (i / (slatCount - 1)) * totalSpan;
      const slat = new THREE.Mesh(new THREE.BoxGeometry(0.055, 3.6, 0.055), this.slatMat);
      slat.position.set(x, 1.92, -2.41);
      slat.castShadow = true;
      slat.receiveShadow = true;
      this.group.add(slat);
    }

    // 5. Structural flanking architectural pilasters (adds real depth & shadow framing)
    for (const sx of [-2.85, 2.85]) {
      const col = new THREE.Mesh(new THREE.BoxGeometry(0.42, 4.4, 0.48), this.wallMat);
      col.position.set(sx, 2.2, -2.32);
      col.castShadow = true;
      col.receiveShadow = true;
      this.group.add(col);
    }

    // 6. Subtle architectural warm cove diffuser strip tucked above slat panel (non-neon!)
    this.coveMat = new THREE.MeshStandardMaterial({
      color: 0xfff3df,
      emissive: 0xffdfba,
      emissiveIntensity: 0.85,
      roughness: 0.3,
    });
    const coveStrip = new THREE.Mesh(new THREE.BoxGeometry(4.62, 0.024, 0.04), this.coveMat);
    coveStrip.position.set(0, 3.74, -2.40);
    this.group.add(coveStrip);

    const overheadBeam = new THREE.Mesh(new THREE.BoxGeometry(10.8, 0.32, 0.52), this.wallMat);
    overheadBeam.position.set(0, 3.92, -2.30);
    overheadBeam.castShadow = true;
    this.group.add(overheadBeam);

    // 7. Gallery Overhead Track Rail + 4 Matte Black Spotlight Housings
    const railMat = new THREE.MeshStandardMaterial({
      color: 0x111114,
      roughness: 0.38,
      metalness: 0.85,
    });
    const trackRail = new THREE.Mesh(new THREE.BoxGeometry(4.4, 0.04, 0.06), railMat);
    trackRail.position.set(0, 3.65, 0.55);
    this.group.add(trackRail);

    for (const lx of [-1.45, -0.5, 0.5, 1.45]) {
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.14, 16), railMat);
      stem.position.set(lx, 3.57, 0.55);
      const housing = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.068, 0.17, 24), railMat);
      housing.position.set(lx, 3.45, 0.52);
      housing.rotation.x = Math.PI * 0.22;
      this.group.add(stem, housing);
    }

    // 8. Minimalist Framed Architectural Relief Panels on Flanking Walls
    this.frameMat = new THREE.MeshStandardMaterial({
      color: 0x121215,
      roughness: 0.42,
      metalness: 0.65,
    });
    this.canvasMat = new THREE.MeshStandardMaterial({
      color: 0x222328,
      roughness: 0.88,
      metalness: 0.05,
    });
    for (const fx of [-3.95, 3.95]) {
      const frame = new THREE.Mesh(new THREE.BoxGeometry(1.18, 1.52, 0.05), this.frameMat);
      frame.position.set(fx, 1.95, -2.42);
      frame.castShadow = true;
      const art = new THREE.Mesh(new THREE.BoxGeometry(1.06, 1.40, 0.02), this.canvasMat);
      art.position.set(fx, 1.95, -2.39);
      this.group.add(frame, art);
    }
  }

  setVisible(visible) {
    this.group.visible = visible;
  }

  applyTheme(isLightTheme, lightingPreset) {
    const tex = isLightTheme ? this.lightFloorTex : this.darkFloorTex;
    this.floorMat.map = tex.map;
    this.floorMat.roughnessMap = tex.roughnessMap;
    this.floorMat.bumpMap = tex.roughnessMap;
    this.floorMat.needsUpdate = true;

    if (isLightTheme) {
      this.wallMat.color.setHex(0xe8e6e1);
      this.trimMat.color.setHex(0xc8c5be);
      this.slatMat.color.setHex(lightingPreset === 'mars_orbit' ? 0x52525b : 0x8b6b52);
      this.rugMat.color.setHex(0xd6d3cd);
      this.coveMat.emissiveIntensity = 0.35;
    } else {
      this.wallMat.color.setHex(lightingPreset === 'mars_orbit' ? 0x141518 : 0x17171a);
      this.trimMat.color.setHex(0x0c0d10);
      this.slatMat.color.setHex(
        lightingPreset === 'zen_daylight'
          ? 0x38281d
          : lightingPreset === 'mars_orbit'
            ? 0x22252b
            : 0x27272a,
      );
      this.rugMat.color.setHex(0x9a9690);
      this.coveMat.emissiveIntensity = 0.72;
    }
  }
}
