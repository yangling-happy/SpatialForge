import test from 'node:test';
import assert from 'node:assert/strict';

import { AppStore } from '../src/app/AppStore.js';

function makeMockStorage(initial = {}) {
  const map = new Map(Object.entries(initial));
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k),
    dump: () => Object.fromEntries(map.entries()),
  };
}

test('AppStore initializes from deep link and persisted storage cleanly', () => {
  const storage = makeMockStorage({
    spatialforge_left_open: '0',
    spatialforge_right_open: '1',
    spatialforge_worker_url: 'https://demo.trycloudflare.com',
  });
  const store = new AppStore({
    search: '?scene=real_sh_mall&mode=consumer&lod=low&device=ios&step=2',
    storage,
  });

  assert.equal(store.get('activePersona'), 'consumer');
  assert.equal(store.get('activeLod'), 'low');
  assert.equal(store.get('lodExplicitFromLink'), true);
  assert.equal(store.get('deviceMode'), 'ios');
  assert.equal(store.get('leftPanelOpen'), false);
  assert.equal(store.get('rightPanelOpen'), true);
  assert.equal(store.get('workerUrl'), 'https://demo.trycloudflare.com');
  assert.equal(store.initialDeepLink.step, 2);
});

test('AppStore emits change events and persists panel + rider arrival check-ins', () => {
  const storage = makeMockStorage();
  const store = new AppStore({ storage });

  const changedKeys = [];
  store.on('change', ({ changed }) => changedKeys.push(...changed));

  store.setPanelOpen('left', false);
  assert.equal(store.get('leftPanelOpen'), false);
  assert.equal(storage.dump().spatialforge_left_open, '0');
  assert.ok(changedKeys.includes('leftPanelOpen'));

  const manifest = {
    scene_id: 'real_sh_mall',
    store_meta: { avg_pickup_sec: 30 },
    navigation_route: {
      estimated_walk_sec: 30,
      waypoints: [
        { step_index: 1 },
        { step_index: 2 },
        { step_index: 3 },
      ],
    },
  };

  assert.deepEqual(store.computeRiderProgress(manifest), {
    doneCount: 0,
    total: 3,
    pct: 0,
    remainingSec: 30,
    complete: false,
  });

  const first = store.toggleCheckedStep('real_sh_mall', 1);
  assert.equal(first.added, true);
  assert.deepEqual(store.computeRiderProgress(manifest), {
    doneCount: 1,
    total: 3,
    pct: 33,
    remainingSec: 20,
    complete: false,
  });

  store.toggleCheckedStep('real_sh_mall', 2);
  store.toggleCheckedStep('real_sh_mall', 3);
  assert.equal(store.computeRiderProgress(manifest).complete, true);
  assert.equal(store.computeRiderProgress(manifest).remainingSec, 0);

  // Toggling again unchecks step 2
  const unchecked = store.toggleCheckedStep('real_sh_mall', 2);
  assert.equal(unchecked.added, false);
  assert.equal(store.computeRiderProgress(manifest).doneCount, 2);

  // Persisted to storage cleanly
  const saved = JSON.parse(storage.dump().spatialforge_checked_steps_v1);
  assert.deepEqual(saved.real_sh_mall, [1, 3]);
});
