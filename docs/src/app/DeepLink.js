/**
 * Pure Deep-Link Codec & Catalog Classification Helpers (Node-testable, zero DOM).
 */

export const VALID_PERSONAS = new Set(['rider', 'consumer']);
export const VALID_LODS = new Set(['high', 'mid', 'low']);
export const VALID_DEVICES = new Set(['desktop', 'ios', 'android']);

export function parseDeepLinkSearch(search = '') {
  const params = new URLSearchParams(search);
  const scene = (params.get('scene') || params.get('store') || '').trim();
  const mode = params.get('mode');
  const lod = params.get('lod');
  const device = params.get('device');
  const lang = params.get('lang');
  const stepRaw = Number.parseInt(params.get('step') || '', 10);

  return {
    scene,
    mode: VALID_PERSONAS.has(mode) ? mode : null,
    lod: VALID_LODS.has(lod) ? lod : null,
    device: VALID_DEVICES.has(device) ? device : null,
    lang: lang ? lang.trim() : null,
    step: Number.isFinite(stepRaw) && stepRaw > 0 ? stepRaw : null,
  };
}

export function buildDeepLinkUrl(baseHref, options = {}) {
  const url = new URL(baseHref);
  url.search = '';
  const {
    sceneId = '',
    mode = 'rider',
    lod = 'high',
    lang = 'zh-CN',
    device = 'desktop',
    step = null,
  } = options;

  if (sceneId) url.searchParams.set('scene', sceneId);
  url.searchParams.set('mode', VALID_PERSONAS.has(mode) ? mode : 'rider');
  url.searchParams.set('lod', VALID_LODS.has(lod) ? lod : 'high');
  if (lang) url.searchParams.set('lang', lang);
  if (device && device !== 'desktop' && VALID_DEVICES.has(device)) {
    url.searchParams.set('device', device);
  }
  if (step && Number.isFinite(step) && step > 0 && mode === 'rider') {
    url.searchParams.set('step', String(step));
  }
  return url.toString();
}

export function isRealPortalManifest(manifest) {
  return (
    manifest?.scene_type === 'real_video_portal' &&
    Array.isArray(manifest?.portals) &&
    manifest.portals.length > 0
  );
}

export function isRealVideoScene(entryOrManifest) {
  return (
    entryOrManifest?.scene_type === 'real_video_architecture' ||
    entryOrManifest?.scene_type === 'real_video_portal'
  );
}

export function filterCatalogByGroup(catalog, group) {
  const list = Array.isArray(catalog) ? catalog : [];
  const wantReal = group === 'real';
  const matched = list.filter((s) => (wantReal ? isRealVideoScene(s) : !isRealVideoScene(s)));
  return matched.length > 0 ? matched : list;
}
