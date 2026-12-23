import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { BLUEPRINT_PRESETS, validateBlueprintLocally } from '../src/ui/BlueprintStudio.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '..', '..');
const CONTRACTS_DIR = path.join(REPO_ROOT, 'contracts');

function loadJson(p) {
  return JSON.parse(fs.readFileSync(p, 'utf8'));
}

test('Web BLUEPRINT_PRESETS match contracts/store-blueprint.schema.json archetypes and required fields', () => {
  const bpSchema = loadJson(path.join(CONTRACTS_DIR, 'store-blueprint.schema.json'));
  const schemaArchetypes = bpSchema.properties.archetype.enum;
  assert.deepEqual(Object.keys(BLUEPRINT_PRESETS).sort(), [...schemaArchetypes].sort());

  const hexRe = new RegExp(bpSchema.properties.primary_color.pattern);
  const idRe = new RegExp(bpSchema.properties.scene_id.pattern);

  for (const [key, preset] of Object.entries(BLUEPRINT_PRESETS)) {
    for (const reqKey of bpSchema.required) {
      assert.ok(preset[reqKey] !== undefined, `Preset '${key}' missing required SSOT key '${reqKey}'`);
    }
    assert.ok(idRe.test(preset.scene_id), `Preset '${key}' scene_id violates SSOT pattern`);
    assert.ok(hexRe.test(preset.primary_color), `Preset '${key}' primary_color violates SSOT pattern`);
    assert.ok(preset.waypoints.length >= bpSchema.properties.waypoints.minItems);
  }
});

test('Web validateBlueprintLocally matches contracts/blueprint-validation.schema.json', () => {
  const valSchema = loadJson(path.join(CONTRACTS_DIR, 'blueprint-validation.schema.json'));
  const estRequired = valSchema.properties.estimated_lod.required;

  for (const preset of Object.values(BLUEPRINT_PRESETS)) {
    const res = validateBlueprintLocally(preset, 'demo.mp4');
    assert.equal(res.valid, true);
    for (const k of estRequired) {
      assert.ok(res.estimated_lod[k] !== undefined, `Local validator missing estimated_lod.${k}`);
    }
  }

  const bad = validateBlueprintLocally({ archetype: 'invalid', waypoints: [] }, 'demo.mp4');
  assert.equal(bad.valid, false);
  assert.ok(Array.isArray(bad.errors) && bad.errors.length > 0);
});

test('Web BlueprintStudio LOD estimates match contracts/archetype-specs.json SSOT exactly', () => {
  const specs = loadJson(path.join(CONTRACTS_DIR, 'archetype-specs.json'));
  assert.deepEqual(Object.keys(BLUEPRINT_PRESETS).sort(), Object.keys(specs.archetypes).sort());

  for (const [arch, budget] of Object.entries(specs.archetypes)) {
    const res = validateBlueprintLocally(BLUEPRINT_PRESETS[arch], 'demo.mp4');
    assert.equal(res.valid, true);
    assert.equal(res.estimated_lod.high_triangles, budget.high_tris, `${arch} high_triangles drifted from SSOT`);
    assert.equal(res.estimated_lod.high_kb, budget.high_kb, `${arch} high_kb drifted from SSOT`);
    assert.equal(res.estimated_lod.mid_kb, budget.mid_kb, `${arch} mid_kb drifted from SSOT`);
    assert.equal(res.estimated_lod.low_kb, budget.low_kb, `${arch} low_kb drifted from SSOT`);
    assert.equal(
      res.estimated_lod.weak_signal_safe,
      budget.low_kb <= specs.weak_signal_max_low_kb,
      `${arch} weak_signal_safe threshold drifted`,
    );
  }
});
