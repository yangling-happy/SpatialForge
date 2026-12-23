/**
 * 3D Synchronized Inspector & Failure Diagnostics tab controller.
 */
import { $, activeReport } from './bench_store.js';
import { renderOverlayCanvas } from './overlay_canvas.js';

let inspectorRenderSeq = 0;

function getFilteredSamples(state) {
  const rep = activeReport(state);
  if (!rep) return [];
  const taskVal = $('filter-task').value;
  const sceneVal = $('filter-scene').value;
  const statusVal = $('filter-status').value;

  return rep.sample_results.filter((s) => {
    if (taskVal !== 'all' && s.task_type !== taskVal) return false;
    if (sceneVal !== 'all' && s.scene_id !== sceneVal) return false;
    if (statusVal === 'failed' && s.passed) return false;
    if (statusVal === 'passed' && !s.passed) return false;
    if (statusVal !== 'all' && statusVal !== 'failed' && statusVal !== 'passed') {
      if (s.failure_category !== statusVal) return false;
    }
    return true;
  });
}

async function renderInspectorDetail(state, inspectorViewport, sample) {
  const seq = ++inspectorRenderSeq;
  if (!sample) {
    $('inspector-meta').textContent = 'No matching sample.';
    $('inspector-gt').textContent = '{}';
    $('inspector-pred').textContent = '{}';
    return;
  }

  state.selectedSampleId = sample.sample_id;
  const viewId = sample.view_ids[Math.min(state.imageSlot, sample.view_ids.length - 1)] || sample.view_ids[0];
  const imgFile = sample.image_files[Math.min(state.imageSlot, sample.image_files.length - 1)] || sample.image_files[0];
  const viewRec = state.viewsById.get(viewId);

  const mvSwitch = $('mv-slot-switch');
  if (sample.image_files.length > 1) {
    mvSwitch.classList.remove('hidden');
    $('btn-mv-0').classList.toggle('btn-primary', state.imageSlot === 0);
    $('btn-mv-1').classList.toggle('btn-primary', state.imageSlot === 1);
  } else {
    mvSwitch.classList.add('hidden');
    state.imageSlot = 0;
  }

  $('inspector-sample-badge').className = `badge ${sample.passed ? 'badge-pass' : 'badge-fail'}`;
  $('inspector-sample-badge').textContent = sample.passed ? 'PASS' : `FAIL · ${sample.failure_category || 'mismatch'}`;
  $('inspector-meta').textContent = `${sample.sample_id} · ${sample.task_type} · ${sample.scene_id} · LOD=${sample.lod_tier.toUpperCase()} · Image=${imgFile}`;
  $('inspector-prompt').textContent = state.lang === 'zh' ? sample.instruction_zh : sample.instruction;
  $('inspector-gt').textContent = JSON.stringify(sample.ground_truth, null, 2);
  $('inspector-pred').textContent = JSON.stringify(
    {
      prediction: sample.prediction,
      score: sample.score,
      iou: sample.iou,
      click_hit: sample.click_hit,
      click_center_dist: sample.click_center_dist,
      failure_category: sample.failure_category,
    },
    null,
    2,
  );

  const imgUrl = `datasets/v1.0.0/images/${imgFile}`;
  await renderOverlayCanvas($('input-overlay-canvas'), imgUrl, sample, {
    showGt: state.showGt,
    showPred: state.showPred,
    imageSlot: state.imageSlot,
    isStale: () => seq !== inspectorRenderSeq,
  });

  if (seq !== inspectorRenderSeq) return;
  if (viewRec && state.activeTab === 'inspector') {
    $('three-cam-meta').textContent = `${viewRec.scene_id} · ${viewRec.lod_tier.toUpperCase()} · FOV ${viewRec.camera.fov_deg}°`;
    try {
      await inspectorViewport.syncToView(viewRec);
      if (seq === inspectorRenderSeq) {
        $('three-cam-meta').textContent = `${viewRec.scene_id} · ${viewRec.lod_tier.toUpperCase()} · FOV ${viewRec.camera.fov_deg}°`;
      }
    } catch (err) {
      console.error('3D sync error:', err);
    }
  }
}

export async function renderInspector(state, inspectorViewport) {
  const rep = activeReport(state);
  if (!rep) return;

  const statusSel = $('filter-status');
  const prevStatus = statusSel.value;
  const failCats = [...new Set(rep.sample_results.map((s) => s.failure_category).filter(Boolean))].sort();
  statusSel.innerHTML = `
    <option value="all">All Samples</option>
    <option value="failed">Failures Only</option>
    <option value="passed">Passed Only</option>
    ${failCats.map((c) => `<option value="${c}">Failure: ${c}</option>`).join('')}
  `;
  if ([...statusSel.options].some((o) => o.value === prevStatus)) statusSel.value = prevStatus;

  const list = getFilteredSamples(state);
  $('sample-count-badge').textContent = `${list.length} / ${rep.sample_results.length}`;
  const container = $('sample-list');
  container.innerHTML = '';

  const activeSample = list.find((s) => s.sample_id === state.selectedSampleId) || list[0] || null;
  for (const s of list) {
    const div = document.createElement('div');
    div.className = `sample-item ${activeSample && s.sample_id === activeSample.sample_id ? 'active' : ''}`;
    const metricTag = s.iou != null ? `IoU ${s.iou.toFixed(2)}` : s.click_hit != null ? (s.click_hit ? 'HIT' : 'MISS') : `Score ${s.score}`;
    div.innerHTML = `
      <div class="sample-item-top">
        <span class="mono" style="font-weight:600;font-size:11.5px;">${s.sample_id}</span>
        <span class="badge ${s.passed ? 'badge-pass' : 'badge-fail'}">${s.passed ? metricTag : 'FAIL'}</span>
      </div>
      <div class="sample-item-sub">${s.task_type} · ${s.scene_id} · ${s.lod_tier.toUpperCase()}</div>
    `;
    div.addEventListener('click', () => {
      state.imageSlot = 0;
      state.selectedSampleId = s.sample_id;
      [...container.children].forEach((c) => c.classList.remove('active'));
      div.classList.add('active');
      renderInspectorDetail(state, inspectorViewport, s);
    });
    container.appendChild(div);
  }
  await renderInspectorDetail(state, inspectorViewport, activeSample);
}
