import * as THREE from 'three';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';

/**
 * Photorealistic HDRI IBL + Dual-Color-Temperature Architectural Lighting Rig.
 *
 * Loads real 32-bit floating-point CC0 Poly Haven HDRI light probes into PMREMGenerator
 * for authentic metallic, leather, glass, ceramic, and velvet PBR response.
 */
export const LIGHTING_PRESETS = {
  zen_daylight: {
    label: 'Atelier',
    hdr: './env/brown_photostudio_02_1k.hdr',
    envIntensity: 1.05,
    bgDark: 0x121110,
    bgLight: 0xeae7e1,
    fogDensity: 0.042,
    keyColor: 0xfff4e4,
    keyIntensity: 26,
    keyPos: [2.8, 4.4, 3.0],
    fillColor: 0xdbeafe,
    fillIntensity: 5.5,
    rimColor: 0xfde68a,
    rimIntensity: 8.0,
    exposure: 1.05,
    bloomStrength: 0.12,
  },
  mars_orbit: {
    label: 'Foundry',
    hdr: './env/industrial_workshop_foundry_1k.hdr',
    envIntensity: 1.15,
    bgDark: 0x0e0f12,
    bgLight: 0xe5e6ea,
    fogDensity: 0.046,
    keyColor: 0xfff0dc,
    keyIntensity: 28,
    keyPos: [3.1, 4.2, 2.6],
    fillColor: 0xcbd5e1,
    fillIntensity: 5.0,
    rimColor: 0xf59e0b,
    rimIntensity: 9.5,
    exposure: 1.08,
    bloomStrength: 0.16,
  },
  studio: {
    label: 'Studio',
    hdr: './env/studio_small_08_1k.hdr',
    envIntensity: 1.0,
    bgDark: 0x101114,
    bgLight: 0xf2f2f5,
    fogDensity: 0.036,
    keyColor: 0xffffff,
    keyIntensity: 24,
    keyPos: [2.4, 4.8, 3.2],
    fillColor: 0xe2e8f0,
    fillIntensity: 6.5,
    rimColor: 0xf8fafc,
    rimIntensity: 7.0,
    exposure: 1.04,
    bloomStrength: 0.10,
  },
  cyberpunk: {
    label: 'Noir',
    hdr: './env/industrial_workshop_foundry_1k.hdr',
    envIntensity: 0.92,
    bgDark: 0x090a0d,
    bgLight: 0xe4e5e9,
    fogDensity: 0.052,
    keyColor: 0xf1f5f9,
    keyIntensity: 24,
    keyPos: [-2.4, 4.3, 2.9],
    fillColor: 0x94a3b8,
    fillIntensity: 4.0,
    rimColor: 0xe2e8f0,
    rimIntensity: 8.5,
    exposure: 1.02,
    bloomStrength: 0.14,
  },
};

export class EnvironmentRig {
  constructor(renderer, scene, bloomPass) {
    this.renderer = renderer;
    this.scene = scene;
    this.bloomPass = bloomPass;
    this.pmrem = new THREE.PMREMGenerator(renderer);
    this.pmrem.compileEquirectangularShader();
    this.rgbeLoader = new RGBELoader();
    this.hdrCache = new Map();
    this.activePresetName = 'zen_daylight';
    this.isLightTheme = false;

    this.hemiLight = new THREE.HemisphereLight(0xf8fafc, 0x1e1e22, 0.32);

    this.keyLight = new THREE.SpotLight(0xfff4e4, 26, 18, Math.PI * 0.30, 0.72, 1.5);
    this.keyLight.position.set(2.8, 4.4, 3.0);
    this.keyLight.castShadow = true;
    this.keyLight.shadow.mapSize.set(2048, 2048);
    this.keyLight.shadow.bias = -0.00035;
    this.keyLight.shadow.normalBias = 0.022;
    this.keyLight.target.position.set(0, 0.75, -0.1);

    this.fillLight = new THREE.DirectionalLight(0xdbeafe, 0.65);
    this.fillLight.position.set(-3.8, 2.6, 2.2);

    this.rimLight = new THREE.SpotLight(0xfde68a, 8.5, 14, Math.PI * 0.36, 0.85, 1.4);
    this.rimLight.position.set(-2.6, 2.9, -2.5);
    this.rimLight.target.position.set(0, 0.85, -0.1);

    this.scene.add(
      this.hemiLight,
      this.keyLight,
      this.keyLight.target,
      this.fillLight,
      this.rimLight,
      this.rimLight.target,
    );
  }

  async loadHdr(url) {
    if (this.hdrCache.has(url)) return this.hdrCache.get(url);
    return new Promise((resolve, reject) => {
      this.rgbeLoader.load(
        url,
        (tex) => {
          const envRT = this.pmrem.fromEquirectangular(tex);
          tex.dispose();
          this.hdrCache.set(url, envRT.texture);
          resolve(envRT.texture);
        },
        undefined,
        reject,
      );
    });
  }

  async applyPreset(presetName, isLightTheme = this.isLightTheme) {
    const key = LIGHTING_PRESETS[presetName] ? presetName : 'studio';
    const cfg = LIGHTING_PRESETS[key];
    this.activePresetName = key;
    this.isLightTheme = isLightTheme;

    const bgHex = isLightTheme ? cfg.bgLight : cfg.bgDark;
    this.scene.background = new THREE.Color(bgHex);
    this.scene.fog = new THREE.FogExp2(bgHex, isLightTheme ? cfg.fogDensity * 0.6 : cfg.fogDensity);

    this.keyLight.color.setHex(cfg.keyColor);
    this.keyLight.intensity = isLightTheme ? cfg.keyIntensity * 0.92 : cfg.keyIntensity;
    this.keyLight.position.set(...cfg.keyPos);

    this.fillLight.color.setHex(cfg.fillColor);
    this.fillLight.intensity = isLightTheme ? 0.95 : 0.58;

    this.rimLight.color.setHex(cfg.rimColor);
    this.rimLight.intensity = isLightTheme ? cfg.rimIntensity * 0.65 : cfg.rimIntensity;

    this.hemiLight.intensity = isLightTheme ? 0.52 : 0.16;
    this.renderer.toneMappingExposure = isLightTheme ? cfg.exposure * 1.04 : cfg.exposure * 1.02;

    if (this.bloomPass) {
      this.bloomPass.strength = isLightTheme ? cfg.bloomStrength * 0.45 : cfg.bloomStrength;
    }

    try {
      const envTex = await this.loadHdr(cfg.hdr);
      this.scene.environment = envTex;
      this.scene.environmentIntensity = isLightTheme ? cfg.envIntensity * 0.85 : cfg.envIntensity * 0.92;
    } catch {
      // Non-fatal fallback if offline without HDR file
    }
  }
}
