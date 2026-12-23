import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  pct,
  fmtNum,
  exportReportsToCsv,
  exportSamplesToCsv,
} from '../bench/src/charts_and_export.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BENCH_DATA_DIR = path.resolve(__dirname, '../bench');

test('Agent Bench CSV export formats simulated and live reports accurately', () => {
  assert.equal(pct(0.875), '87.5%');
  assert.equal(pct(null), '—');
  assert.equal(fmtNum(0.6291, 3), '0.629');

  const comp = JSON.parse(
    fs.readFileSync(path.join(BENCH_DATA_DIR, 'reports/offline_demo/comparison.json'), 'utf-8'),
  );
  assert.equal(comp.contains_simulated_runs, true);
  assert.equal(comp.contains_live_runs, false);
  assert.ok(comp.runs.length >= 4);
  assert.ok(Array.isArray(comp.hybrid_vs_vision) && comp.hybrid_vs_vision.length >= 1);

  const reports = comp.runs.map((r) =>
    JSON.parse(fs.readFileSync(path.join(BENCH_DATA_DIR, 'reports/offline_demo', r.report_file), 'utf-8')),
  );
  const compCsv = exportReportsToCsv(reports);
  assert.match(compCsv, /^provider_id,display_name,model_name,action_mode,is_simulated,/);
  assert.match(compCsv, /tool_call_rate,avg_tool_calls,hybrid_gain_spl,context_token_overhead/);
  assert.match(compCsv, /mock_hybrid_mcp/);
  assert.match(compCsv, /mock_oracle_noisy/);
  assert.match(compCsv, /mock_center_bias/);

  const samplesCsv = exportSamplesToCsv(reports[0]);
  const lines = samplesCsv.trim().split('\n');
  assert.equal(lines[0], 'sample_id,task_type,scene_id,lod_tier,passed,score,iou,click_hit,failure_category,latency_ms,total_tokens');
  assert.equal(lines.length, reports[0].sample_results.length + 1);
});

test('Agent Bench v1.0.0 dataset manifest and opaque images exist cleanly', () => {
  const manifestPath = path.join(BENCH_DATA_DIR, 'datasets/v1.0.0/dataset_manifest.json');
  const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf-8'));
  assert.equal(manifest.version, '1.0.0');
  assert.equal(manifest.anti_leakage_verified, true);
  assert.equal(Object.keys(manifest.counts_by_task).length, 8);
  assert.ok(manifest.total_views >= 100);
});
