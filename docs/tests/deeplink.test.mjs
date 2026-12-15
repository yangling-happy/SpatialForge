import test from 'node:test';
import assert from 'node:assert/strict';

import {
  buildDeepLinkUrl,
  filterCatalogByGroup,
  isRealPortalManifest,
  isRealVideoScene,
  parseDeepLinkSearch,
} from '../src/app/DeepLink.js';

test('parseDeepLinkSearch parses scene, alias, mode, lod, device, lang, and step safely', () => {
  const parsed = parseDeepLinkSearch('?scene=real_sh_mall&mode=rider&lod=low&lang=zh-CN&device=ios&step=3');
  assert.deepEqual(parsed, {
    scene: 'real_sh_mall',
    mode: 'rider',
    lod: 'low',
    device: 'ios',
    lang: 'zh-CN',
    step: 3,
  });

  // Supports ?store= alias and rejects invalid enum values
  const sanitized = parseDeepLinkSearch('?store=real_bj_hutong&mode=admin&lod=ultra&device=fridge&step=-2');
  assert.deepEqual(sanitized, {
    scene: 'real_bj_hutong',
    mode: null,
    lod: null,
    device: null,
    lang: null,
    step: null,
  });
});

test('buildDeepLinkUrl round-trips cleanly and omits desktop/non-rider step params', () => {
  const built = buildDeepLinkUrl('https://yangling-happy.github.io/SpatialForge/?old=1', {
    sceneId: 'real_sz_baozi',
    mode: 'rider',
    lod: 'low',
    lang: 'ja',
    device: 'android',
    step: 4,
  });
  const parsed = parseDeepLinkSearch(new URL(built).search);
  assert.equal(parsed.scene, 'real_sz_baozi');
  assert.equal(parsed.mode, 'rider');
  assert.equal(parsed.lod, 'low');
  assert.equal(parsed.lang, 'ja');
  assert.equal(parsed.device, 'android');
  assert.equal(parsed.step, 4);

  const consumerLink = buildDeepLinkUrl('https://yangling-happy.github.io/SpatialForge/', {
    sceneId: 'real_bj_hutong',
    mode: 'consumer',
    lod: 'high',
    lang: 'en',
    device: 'desktop',
    step: 2,
  });
  const u = new URL(consumerLink);
  assert.equal(u.searchParams.get('device'), null);
  assert.equal(u.searchParams.get('step'), null);
});

test('filterCatalogByGroup partitions real-video and synthetic stores with safe fallback', () => {
  const catalog = [
    { scene_id: 'real_sz_baozi', scene_type: 'real_video_architecture' },
    { scene_id: 'mall_b1_coffee', scene_type: 'synthetic_store' },
  ];
  assert.equal(isRealVideoScene(catalog[0]), true);
  assert.equal(isRealVideoScene(catalog[1]), false);
  assert.equal(isRealPortalManifest({ scene_type: 'real_video_portal', portals: [{}] }), true);
  assert.equal(isRealPortalManifest({ scene_type: 'real_video_portal', portals: [] }), false);

  assert.deepEqual(filterCatalogByGroup(catalog, 'real').map((s) => s.scene_id), ['real_sz_baozi']);
  assert.deepEqual(filterCatalogByGroup(catalog, 'synthetic').map((s) => s.scene_id), ['mall_b1_coffee']);
});
