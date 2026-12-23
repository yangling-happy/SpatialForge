/**
 * LOD Quality Robustness Comparison tab renderer (HIGH / MID / LOW side-by-side matrix).
 */
import { $, activeReport } from './bench_store.js';
import { pct, fmtNum } from './charts_and_export.js';
import { renderOverlayCanvas } from './overlay_canvas.js';

export async function renderLodMatrix(state) {
  const rep = activeReport(state);
  if (!rep) return;

  const lodSamples = rep.sample_results.filter((s) => s.task_type === 'lod_robustness');
  const scenes = [...new Set(lodSamples.map((s) => s.scene_id))];
  const sceneSel = $('lod-scene-select');
  sceneSel.innerHTML = scenes.map((sid) => `<option value="${sid}">${sid}</option>`).join('');
  if (scenes.includes(state.selectedLodScene)) sceneSel.value = state.selectedLodScene;
  else if (scenes.length) state.selectedLodScene = scenes[0];

  const lr = rep.metrics.lod_robustness || {};
  $('lod-delta-summary').innerHTML = `
    <span class="badge badge-neutral">HIGH Pass: ${pct(lr.high?.pass_rate)} (mIoU ${fmtNum(lr.high?.mean_iou, 3)})</span>
    <span class="badge badge-neutral">MID Pass: ${pct(lr.mid?.pass_rate)} (mIoU ${fmtNum(lr.mid?.mean_iou, 3)})</span>
    <span class="badge badge-neutral">LOW Pass: ${pct(lr.low?.pass_rate)} (mIoU ${fmtNum(lr.low?.mean_iou, 3)})</span>
    <span class="badge ${(lr.delta_low_minus_high_pass_rate || 0) < -0.15 ? 'badge-fail' : 'badge-pass'}">Δ(LOW − HIGH): ${pct(lr.delta_low_minus_high_pass_rate)}</span>
  `;

  const byGroup = new Map();
  for (const s of lodSamples.filter((x) => x.scene_id === state.selectedLodScene)) {
    const grp = s.ground_truth?.pair_group || s.sample_id;
    if (!byGroup.has(grp)) byGroup.set(grp, {});
    byGroup.get(grp)[s.lod_tier] = s;
  }

  const container = $('lod-groups-container');
  container.innerHTML = '';

  for (const [grpId, tiers] of byGroup.entries()) {
    const refSample = tiers.high || tiers.mid || tiers.low;
    const subKind = refSample?.ground_truth?.sub_task || 'object_localization';
    const label = state.lang === 'zh' ? refSample?.ground_truth?.neutral_label_zh : refSample?.ground_truth?.neutral_label;
    const section = document.createElement('div');
    section.className = 'card';
    section.innerHTML = `
      <div class="card-header">
        <h3 class="card-title">${subKind.toUpperCase()} · ${label || grpId}</h3>
        <span class="mono muted" style="font-size:11px;">${grpId}</span>
      </div>
      <div class="lod-grid" id="grid-${grpId}"></div>
    `;
    container.appendChild(section);

    const grid = section.querySelector(`#grid-${grpId}`);
    for (const tier of ['high', 'mid', 'low']) {
      const s = tiers[tier];
      if (!s) continue;
      const viewRec = state.viewsById.get(s.view_ids[0]);
      const card = document.createElement('div');
      card.className = 'lod-card';
      const scoreLabel = s.iou != null ? `IoU ${s.iou.toFixed(3)}` : s.click_hit ? 'CLICK HIT' : 'CLICK MISS';
      card.innerHTML = `
        <div class="lod-card-head">
          <span>${tier.toUpperCase()} LOD</span>
          <span class="badge ${s.passed ? 'badge-pass' : 'badge-fail'}">${scoreLabel}</span>
        </div>
        <div class="viewport-canvas-wrap"><canvas></canvas></div>
        <div class="lod-card-foot mono">
          <span>${viewRec ? `${(viewRec.triangles || 0).toLocaleString()} tris` : '—'}</span>
          <span>${viewRec ? `${Math.round((viewRec.payload_bytes || 0) / 1024)} KB` : '—'}</span>
          <span>${s.image_files[0]}</span>
        </div>
      `;
      grid.appendChild(card);
      await renderOverlayCanvas(card.querySelector('canvas'), `datasets/v1.0.0/images/${s.image_files[0]}`, s, {
        showGt: true,
        showPred: true,
      });
    }
  }
}
