import * as THREE from 'three';

/**
 * Procedural 3A PBR Material Enhancer for Architectural Furniture.
 *
 * Generates rich 512x512 Albedo + Roughness + Bump maps (American Walnut wood grain,
 * Brushed Gunmetal Carbon Steel, Honed Nero Marble) and applies box-projected UVs
 * so tables, risers, crates, and plinths match the realism of 2K hero .glb assets.
 */

function makeWalnutTextures() {
  const size = 512;
  const c = document.createElement('canvas');
  const r = document.createElement('canvas');
  c.width = r.width = size;
  c.height = r.height = size;
  const ctx = c.getContext('2d');
  const rtx = r.getContext('2d');

  ctx.fillStyle = '#332014';
  ctx.fillRect(0, 0, size, size);
  rtx.fillStyle = '#5c5c5c';
  rtx.fillRect(0, 0, size, size);

  // Flowing organic walnut grain streaks
  for (let y = 0; y < size; y++) {
    const wave = Math.sin(y * 0.055) * 14 + Math.sin(y * 0.19) * 5;
    const tone = Math.sin((y + wave) * 0.24) * 16 + (Math.random() - 0.5) * 8;
    const red = Math.max(22, Math.min(95, Math.round(54 + tone)));
    const grn = Math.max(14, Math.min(64, Math.round(34 + tone * 0.65)));
    const blu = Math.max(10, Math.min(44, Math.round(22 + tone * 0.45)));
    ctx.fillStyle = `rgb(${red},${grn},${blu})`;
    ctx.fillRect(0, y, size, 1.5);

    const rv = Math.max(52, Math.min(135, Math.round(88 - tone * 1.4)));
    rtx.fillStyle = `rgb(${rv},${rv},${rv})`;
    rtx.fillRect(0, y, size, 1.5);
  }
  // Fine dark wood pores
  for (let i = 0; i < 1600; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const len = 8 + Math.random() * 28;
    ctx.fillStyle = 'rgba(18, 10, 6, 0.35)';
    ctx.fillRect(x, y, len, 1);
  }

  const map = new THREE.CanvasTexture(c);
  const roughnessMap = new THREE.CanvasTexture(r);
  for (const t of [map, roughnessMap]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(2, 2);
    t.anisotropy = 8;
  }
  map.colorSpace = THREE.SRGBColorSpace;
  return { map, roughnessMap };
}

function makeBrushedGunmetalTextures() {
  const size = 512;
  const c = document.createElement('canvas');
  const r = document.createElement('canvas');
  c.width = r.width = size;
  c.height = r.height = size;
  const ctx = c.getContext('2d');
  const rtx = r.getContext('2d');

  ctx.fillStyle = '#1b1e24';
  ctx.fillRect(0, 0, size, size);
  rtx.fillStyle = '#525252';
  rtx.fillRect(0, 0, size, size);

  // Fine horizontal anisotropic brushed metal streaks
  for (let y = 0; y < size; y++) {
    const v = 24 + Math.floor(Math.random() * 14);
    ctx.fillStyle = `rgb(${v},${v + 2},${v + 6})`;
    ctx.fillRect(0, y, size, 1);

    const rv = 64 + Math.floor(Math.random() * 48);
    rtx.fillStyle = `rgb(${rv},${rv},${rv})`;
    rtx.fillRect(0, y, size, 1);
  }
  // Subtle micro-scratches & industrial wear
  for (let i = 0; i < 420; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const len = 10 + Math.random() * 55;
    ctx.fillStyle = 'rgba(130, 142, 160, 0.08)';
    ctx.fillRect(x, y, len, 1);
  }

  const map = new THREE.CanvasTexture(c);
  const roughnessMap = new THREE.CanvasTexture(r);
  for (const t of [map, roughnessMap]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(3, 3);
    t.anisotropy = 8;
  }
  map.colorSpace = THREE.SRGBColorSpace;
  return { map, roughnessMap };
}

function makeHonedMarbleTextures() {
  const size = 512;
  const c = document.createElement('canvas');
  const r = document.createElement('canvas');
  c.width = r.width = size;
  c.height = r.height = size;
  const ctx = c.getContext('2d');
  const rtx = r.getContext('2d');

  ctx.fillStyle = '#1c1d21';
  ctx.fillRect(0, 0, size, size);
  rtx.fillStyle = '#484848';
  rtx.fillRect(0, 0, size, size);

  // Mineral clouding
  for (let i = 0; i < 2200; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const rad = 2 + Math.random() * 14;
    const v = 22 + Math.floor(Math.random() * 18);
    ctx.fillStyle = `rgba(${v},${v},${v + 3},0.12)`;
    ctx.beginPath();
    ctx.arc(x, y, rad, 0, Math.PI * 2);
    ctx.fill();
  }
  // Delicate natural stone veins
  ctx.strokeStyle = 'rgba(210, 212, 220, 0.16)';
  rtx.strokeStyle = 'rgba(115, 115, 115, 0.4)';
  for (let v = 0; v < 9; v++) {
    ctx.lineWidth = 0.6 + Math.random() * 1.4;
    ctx.beginPath();
    let x = Math.random() * size;
    let y = 0;
    ctx.moveTo(x, y);
    for (let step = 0; step < 18; step++) {
      x += (Math.random() - 0.42) * 38;
      y += size / 18;
      ctx.lineTo(x, y);
    }
    ctx.stroke();
  }

  const map = new THREE.CanvasTexture(c);
  const roughnessMap = new THREE.CanvasTexture(r);
  for (const t of [map, roughnessMap]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(2, 2);
    t.anisotropy = 8;
  }
  map.colorSpace = THREE.SRGBColorSpace;
  return { map, roughnessMap };
}

function makeBrushedStainlessTextures() {
  const size = 512;
  const c = document.createElement('canvas');
  const r = document.createElement('canvas');
  c.width = r.width = size;
  c.height = r.height = size;
  const ctx = c.getContext('2d');
  const rtx = r.getContext('2d');

  ctx.fillStyle = '#c5cbd2';
  ctx.fillRect(0, 0, size, size);
  rtx.fillStyle = '#4a4a4a';
  rtx.fillRect(0, 0, size, size);

  // Commercial 304 stainless steel horizontal hairline finish
  for (let y = 0; y < size; y++) {
    const v = 186 + Math.floor(Math.random() * 24);
    ctx.fillStyle = `rgb(${v},${v + 2},${v + 5})`;
    ctx.fillRect(0, y, size, 1);

    const rv = 52 + Math.floor(Math.random() * 34);
    rtx.fillStyle = `rgb(${rv},${rv},${rv})`;
    rtx.fillRect(0, y, size, 1);
  }
  for (let i = 0; i < 320; i++) {
    const x = Math.random() * size;
    const y = Math.random() * size;
    const len = 18 + Math.random() * 70;
    ctx.fillStyle = 'rgba(255, 255, 255, 0.14)';
    ctx.fillRect(x, y, len, 1);
  }

  const map = new THREE.CanvasTexture(c);
  const roughnessMap = new THREE.CanvasTexture(r);
  for (const t of [map, roughnessMap]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(3, 3);
    t.anisotropy = 8;
  }
  map.colorSpace = THREE.SRGBColorSpace;
  return { map, roughnessMap };
}

function ensureBoxUVs(geometry) {
  if (!geometry.attributes.normal) {
    geometry.computeVertexNormals();
  }
  if (geometry.attributes.uv) return;
  const pos = geometry.attributes.position;
  const norm = geometry.attributes.normal;
  if (!pos || !norm) return;
  const uvs = new Float32Array(pos.count * 2);
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    const nx = Math.abs(norm.getX(i));
    const ny = Math.abs(norm.getY(i));
    const nz = Math.abs(norm.getZ(i));
    if (ny >= nx && ny >= nz) {
      uvs[i * 2] = x * 0.9;
      uvs[i * 2 + 1] = z * 0.9;
    } else if (nx >= nz) {
      uvs[i * 2] = z * 0.9;
      uvs[i * 2 + 1] = y * 0.9;
    } else {
      uvs[i * 2] = x * 0.9;
      uvs[i * 2 + 1] = y * 0.9;
    }
  }
  geometry.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
}

export class MaterialEnhancer {
  constructor() {
    this.walnut = makeWalnutTextures();
    this.gunmetal = makeBrushedGunmetalTextures();
    this.marble = makeHonedMarbleTextures();
    this.stainless = makeBrushedStainlessTextures();
  }

  enhanceFurnitureNode(root, objectMeta, lightingPreset) {
    const furnitureCats = new Set([
      'table',
      'pedestal',
      'riser',
      'crate',
      'workbench',
      'service_counter',
      'kitchen_station',
      'pickup_rack',
      'corridor_arch',
    ]);
    if (!furnitureCats.has(objectMeta.category)) return;

    const isStainlessFixture =
      objectMeta.category === 'kitchen_station' || objectMeta.category === 'pickup_rack';
    const isColdCrate = objectMeta.category === 'crate';
    const palette =
      lightingPreset === 'zen_daylight'
        ? 'walnut'
        : lightingPreset === 'mars_orbit'
          ? 'foundry'
          : 'gallery';

    root.traverse((node) => {
      if (!node.isMesh || !node.material) return;
      ensureBoxUVs(node.geometry);
      const name = (node.name || '').toLowerCase();
      const matName = (node.material.name || '').toLowerCase();

      const isTrim =
        name.includes('trim') ||
        name.includes('bevel') ||
        name.includes('foot') ||
        name.includes('reveal') ||
        name.includes('latch') ||
        name.includes('rib') ||
        matName.includes('brass') ||
        matName.includes('alu');

      const isFrame =
        name.includes('leg') ||
        name.includes('frame') ||
        name.includes('runner') ||
        name.includes('base') ||
        name.includes('subframe');

      if (isTrim) {
        node.material = new THREE.MeshStandardMaterial({
          color: isStainlessFixture
            ? 0xd4d8de
            : palette === 'walnut'
              ? 0xb5915a
              : palette === 'foundry'
                ? 0x6b7280
                : 0xa1a1aa,
          metalness: 0.9,
          roughness: 0.22,
          envMapIntensity: 1.35,
        });
      } else if (isFrame) {
        node.material = new THREE.MeshStandardMaterial({
          map: this.gunmetal.map,
          roughnessMap: this.gunmetal.roughnessMap,
          color: palette === 'walnut' ? 0x26211e : 0x1e2026,
          metalness: 0.82,
          roughness: 0.36,
          envMapIntensity: 1.15,
        });
      } else if (isStainlessFixture) {
        node.material = new THREE.MeshStandardMaterial({
          map: this.stainless.map,
          roughnessMap: this.stainless.roughnessMap,
          metalness: 0.84,
          roughness: 0.28,
          envMapIntensity: 1.32,
        });
      } else if (isColdCrate) {
        node.material = new THREE.MeshStandardMaterial({
          map: this.gunmetal.map,
          roughnessMap: this.gunmetal.roughnessMap,
          color: 0x3b424c,
          metalness: 0.45,
          roughness: 0.42,
          envMapIntensity: 1.1,
        });
      } else if (palette === 'walnut') {
        node.material = new THREE.MeshStandardMaterial({
          map: this.walnut.map,
          roughnessMap: this.walnut.roughnessMap,
          metalness: 0.08,
          roughness: 0.42,
          envMapIntensity: 1.15,
        });
      } else if (palette === 'foundry') {
        node.material = new THREE.MeshStandardMaterial({
          map: this.gunmetal.map,
          roughnessMap: this.gunmetal.roughnessMap,
          metalness: 0.78,
          roughness: 0.34,
          envMapIntensity: 1.25,
        });
      } else {
        node.material = new THREE.MeshStandardMaterial({
          map: this.marble.map,
          roughnessMap: this.marble.roughnessMap,
          metalness: 0.16,
          roughness: 0.28,
          envMapIntensity: 1.25,
        });
      }
    });
  }
}
