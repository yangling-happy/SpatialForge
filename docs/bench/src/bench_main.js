/**
 * SpatialForge Agent Bench Interactive Workbench Controller.
 */
import { SyncedViewport3D } from './viewport_sync.js';
import { renderOverlayCanvas } from './overlay_canvas.js';
import {
  pct,
  fmtNum,
  triggerDownload,
  exportReportsToCsv,
  exportSamplesToCsv,
  renderBarChart,
} from './charts_and_export.js';

const STRINGS = {
  zh: {
    backToMap: '← 3D 门店地图',
    tabOverview: '总览与多模型对比',
    tabInspector: '3D 同步检查与失败分析',
    tabReplay: '多步导航轨迹回放',
    tabLod: 'LOD 画质鲁棒性对照',
    importBtn: '导入报告 JSON',
    exportJson: '导出 JSON',
    exportCsv: '导出 CSV',
    simBanner: '模拟离线基线演示（非真实大模型实测分数）— 当前数据由零密钥确定性基线在 v1.0.0 数据集上实跑生成，用于验证指标、可视化与失败分析；接入真实模型请使用 --allow-live-api 并导入报告 JSON。评测结果仅反映 6 套重构/合成 3D 门店场景，不可直接推广为真实世界泛化能力。',
    liveBanner: '包含真实模型实测报告 — 请注意本评测基于 6 套重构/合成 3D 门店场景，不应直接将指标外推为无约束真实世界泛化能力。',
    syncCam: '重置对齐相机',
  },
  en: {
    backToMap: '← 3D Store Map',
    tabOverview: 'Overview & Compare',
    tabInspector: '3D Inspector & Failures',
    tabReplay: 'Trajectory Replay',
    tabLod: 'LOD Quality Diff',
    importBtn: 'Import Report JSON',
    exportJson: 'Export JSON',
    exportCsv: 'Export CSV',
    simBanner: 'SIMULATED OFFLINE DEMO (NOT real VLM scores) — Generated deterministically with zero-key offline baselines on dataset v1.0.0 to validate metrics, trajectory replay, and failure diagnostics. Run with --allow-live-api to benchmark real models. Scores apply strictly to these 6 3D store scenes and MUST NOT be extrapolated to unconstrained real-world generalization.',
    liveBanner: 'LIVE MODEL REPORT LOADED — Results measure performance strictly on SpatialForge v1.0.0 3D store scenes and MUST NOT be extrapolated directly to real-world generalization.',
    syncCam: 'Sync Camera',
  },
};

const state = {
  lang: 'zh',
  isLight: false,
  activeTab: 'overview',
  manifest: null,
  comparison: null,
  viewsById: new Map(),
  reports: [],
  selectedReportIdx: 0,
  selectedSampleId: null,
  imageSlot: 0,
  showGt: true,
  showPred: true,
  // Replay state
  selectedEpisodeIdx: 0,
  replayStepIdx: 0,
  replayTimer: null,
  // LOD state
  selectedLodScene: 'real_sz_baozi',
};

let inspectorViewport = null;
let replayViewport = null;
let inspectorRenderSeq = 0;
let replayRenderSeq = 0;

function $(id) { return document.getElementById(id); }

function activeReport() {
  return state.reports[state.selectedReportIdx] || state.reports[0] || null;
}

function t(key) {
  return STRINGS[state.lang][key] || STRINGS.en[key] || key;
}

function updateChromeText() {
  $('back-link').textContent = t('backToMap');
  $('tab-overview').textContent = t('tabOverview');
  $('tab-inspector').textContent = t('tabInspector');
  $('tab-replay').textContent = t('tabReplay');
  $('tab-lod').textContent = t('tabLod');
  $('btn-import').textContent = t('importBtn');
  $('btn-export-json').textContent = t('exportJson');
  $('btn-export-csv').textContent = t('exportCsv');
  $('btn-sync-cam').textContent = t('syncCam');
  $('btn-lang').textContent = state.lang === 'zh' ? 'EN' : '中文';
  $('btn-theme').textContent = state.isLight ? (state.lang === 'zh' ? '深色' : 'Dark') : (state.lang === 'zh' ? '浅色' : 'Light');

  const hasLive = state.reports.some((r) => !r.is_simulated);
  const banner = $('integrity-banner');
  banner.classList.toggle('live-mode', hasLive);
  $('banner-badge').className = `badge ${hasLive ? 'badge-live' : 'badge-sim'}`;
  $('banner-badge').textContent = hasLive ? 'MIXED / LIVE REPORT' : 'SIMULATED OFFLINE DEMO';
  $('banner-text').textContent = hasLive ? t('liveBanner') : t('simBanner');
}

function renderOverview() {
  const rep = activeReport();
  if (!rep) return;
  const m = rep.metrics;

  // KPI Cards covering all 10 metrics
  const kpis = [
    { label: 'Accuracy (Discrete)', val: pct(m.overall_accuracy), sub: `${rep.provider.provider_id}` },
    { label: 'Grounding mIoU', val: fmtNum(m.grounding_mean_iou, 3), sub: `IoU@0.5: ${pct(m.grounding_iou_at_50)}` },
    { label: 'Click Success Rate', val: pct(m.click_success_rate), sub: `Center Dist: ${fmtNum(m.click_mean_center_dist, 3)}` },
    { label: 'Navigation SR', val: pct(m.navigation_success_rate), sub: `${rep.episode_results.length} episodes` },
    { label: 'SPL (Path Eff.)', val: fmtNum(m.spl, 3), sub: `Avg Steps: ${fmtNum(m.average_steps_all, 2)}` },
    { label: 'Repeated Action Rate', val: pct(m.repeated_action_rate), sub: 'Lower is better' },
    { label: 'TTFT / Latency', val: m.ttft_stats?.mean_ms != null ? `${m.ttft_stats.mean_ms}ms` : 'N/A', sub: `Total: ${m.latency_stats?.mean_ms ?? '—'} ms` },
    { label: 'Tokens / Est. Cost', val: `${m.total_tokens.toLocaleString()}`, sub: `$${Number(m.estimated_cost_usd || 0).toFixed(4)}` },
  ];

  const kpiGrid = $('kpi-grid');
  kpiGrid.innerHTML = kpis
    .map(
      (k) => `
    <div class="kpi-card">
      <div class="kpi-label">${k.label}</div>
      <div class="kpi-val">${k.val}</div>
      <div class="kpi-sub">${k.sub}</div>
    </div>`,
    )
    .join('');

  // Multi-model comparison table
  const tbody = $('compare-tbody');
  tbody.innerHTML = '';
  state.reports.forEach((r, idx) => {
    const rm = r.metrics;
    const hm = rm.hybrid_mcp || {};
    const mode = r.action_mode || hm.action_mode || 'vision_only';
    const isHybrid = mode === 'hybrid_mcp';
    const tr = document.createElement('tr');
    if (idx === state.selectedReportIdx) tr.className = 'selected-row';
    tr.innerHTML = `
      <td><strong>${r.provider.display_name}</strong><div class="muted mono" style="font-size:11px;">${r.provider.model_name}</div></td>
      <td><span class="badge ${r.is_simulated ? 'badge-sim' : 'badge-live'}">${r.is_simulated ? 'SIMULATED' : 'LIVE API'}</span></td>
      <td><span class="badge ${isHybrid ? 'badge-mcp' : 'badge-neutral'}">${isHybrid ? 'VISION + MCP' : 'VISION ONLY'}</span></td>
      <td class="mono">${pct(rm.overall_accuracy)}</td>
      <td class="mono">${fmtNum(rm.grounding_mean_iou, 3)}</td>
      <td class="mono">${pct(rm.click_success_rate)}</td>
      <td class="mono">${pct(rm.navigation_success_rate)}</td>
      <td class="mono">${fmtNum(rm.spl, 3)}</td>
      <td class="mono">${fmtNum(rm.average_steps_all, 2)}</td>
      <td class="mono">${pct(rm.repeated_action_rate)}</td>
      <td class="mono">${isHybrid ? `${pct(hm.tool_call_rate)} (${fmtNum(hm.avg_tool_calls, 2)}/ep)` : '—'}</td>
      <td class="mono">${isHybrid ? `${(hm.context_token_overhead || 0).toLocaleString()}` : '0'}</td>
      <td class="mono">${rm.latency_stats?.mean_ms != null ? rm.latency_stats.mean_ms + 'ms' : '—'}</td>
      <td class="mono">${rm.total_tokens.toLocaleString()}</td>
    `;
    tr.addEventListener('click', () => {
      state.selectedReportIdx = idx;
      syncModelSelectors();
      renderAllViews();
    });
    tbody.appendChild(tr);
  });

  // Vision-Only vs Hybrid Vision+MCP (OSWorld-MCP) comparison card
  const hybridCard = $('hybrid-compare-card');
  const hybridGrid = $('hybrid-compare-grid');
  const hybridRun = state.reports.find((r) => (r.action_mode || r.metrics?.hybrid_mcp?.action_mode) === 'hybrid_mcp');
  const visionRef =
    state.reports.find((r) => r.provider.provider_id === 'mock_oracle_noisy') ||
    state.reports.find((r) => (r.action_mode || 'vision_only') === 'vision_only');
  if (hybridCard && hybridGrid && hybridRun && visionRef) {
    hybridCard.classList.remove('hidden');
    const hm = hybridRun.metrics.hybrid_mcp || {};
    const splGain =
      hm.hybrid_gain_spl != null ? hm.hybrid_gain_spl : Number((hybridRun.metrics.spl - visionRef.metrics.spl).toFixed(4));
    const repDelta = hybridRun.metrics.repeated_action_rate - visionRef.metrics.repeated_action_rate;
    const isSimPair = hybridRun.is_simulated || visionRef.is_simulated;
    $('hybrid-card-title').textContent =
      state.lang === 'zh'
        ? '纯视觉 vs 视觉与 MCP 混合动作空间对照（OSWorld-MCP 范式）'
        : 'Pure Vision vs Hybrid Vision+MCP Action Space (OSWorld-MCP Paradigm)';
    $('hybrid-card-badge').className = `badge ${isSimPair ? 'badge-sim' : 'badge-live'}`;
    $('hybrid-card-badge').textContent = isSimPair ? 'SIMULATED COMPARISON' : 'LIVE API COMPARISON';

    const items = [
      {
        label: state.lang === 'zh' ? '导航成功率 (Vision / Hybrid)' : 'Navigation SR (Vision / Hybrid)',
        val: `${pct(visionRef.metrics.navigation_success_rate)} → ${pct(hybridRun.metrics.navigation_success_rate)}`,
        sub: `${visionRef.provider.provider_id} vs ${hybridRun.provider.provider_id}`,
      },
      {
        label: state.lang === 'zh' ? 'SPL 路径效率增益' : 'Hybrid SPL Gain',
        val: `${splGain >= 0 ? '+' : ''}${fmtNum(splGain, 4)}`,
        sub: `${fmtNum(visionRef.metrics.spl, 3)} → ${fmtNum(hybridRun.metrics.spl, 3)}`,
      },
      {
        label: state.lang === 'zh' ? '重复震荡动作率变化' : 'Repeated Action Rate',
        val: `${pct(visionRef.metrics.repeated_action_rate)} → ${pct(hybridRun.metrics.repeated_action_rate)}`,
        sub: `${repDelta <= 0 ? '' : '+'}${(repDelta * 100).toFixed(1)} pp`,
      },
      {
        label: state.lang === 'zh' ? 'MCP 工具调用率与均次' : 'MCP Tool Call Rate',
        val: `${pct(hm.tool_call_rate)}`,
        sub: `${fmtNum(hm.avg_tool_calls, 2)} calls / episode`,
      },
      {
        label: state.lang === 'zh' ? 'MCP 上下文 Token 开销' : 'Context Token Overhead',
        val: `${(hm.context_token_overhead || 0).toLocaleString()} tok`,
        sub: `Schema ${(hm.schema_tokens_overhead || 0).toLocaleString()} + Resp ${(hm.tool_response_tokens_total || 0).toLocaleString()}`,
      },
    ];
    hybridGrid.innerHTML = items
      .map(
        (it) => `
      <div class="hybrid-metric">
        <div class="hybrid-metric-label">${it.label}</div>
        <div class="hybrid-metric-val">${it.val}</div>
        <div class="hybrid-metric-sub">${it.sub}</div>
      </div>`,
      )
      .join('');
  } else if (hybridCard) {
    hybridCard.classList.add('hidden');
  }

  // Per-task pass rate breakdown chart
  const taskItems = Object.entries(m.per_task_scores || {}).map(([task, data]) => ({
    label: task,
    value: data.pass_rate || 0,
    displayValue: pct(data.pass_rate),
  }));
  renderBarChart($('task-chart'), taskItems, (it) => (it.value >= 0.75 ? '#10b981' : it.value >= 0.45 ? '#f59e0b' : '#ef4444'));

  // Failure taxonomy breakdown
  const failEntries = Object.entries(m.failure_breakdown || {}).sort((a, b) => b[1] - a[1]);
  const maxFail = Math.max(1, ...failEntries.map(([, c]) => c));
  renderBarChart(
    $('failure-chart'),
    failEntries.map(([k, count]) => ({ label: k, value: count / maxFail, displayValue: `${count}` })),
    () => '#ef4444',
  );
}

function getFilteredSamples() {
  const rep = activeReport();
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

async function renderInspectorDetail(sample) {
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

  // Multi-view switcher visibility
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

  // Render 2D visual input + GT/Pred Canvas Overlay (sequence-guarded against rapid filter switches)
  const imgUrl = `datasets/v1.0.0/images/${imgFile}`;
  await renderOverlayCanvas($('input-overlay-canvas'), imgUrl, sample, {
    showGt: state.showGt,
    showPred: state.showPred,
    imageSlot: state.imageSlot,
    isStale: () => seq !== inspectorRenderSeq,
  });

  // Sync live 3D viewport to exact benchmark camera pose & LOD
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

async function renderInspector() {
  const rep = activeReport();
  if (!rep) return;

  // Populate dynamic failure categories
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

  const list = getFilteredSamples();
  $('sample-count-badge').textContent = `${list.length} / ${rep.sample_results.length}`;
  const container = $('sample-list');
  container.innerHTML = '';

  let activeSample = list.find((s) => s.sample_id === state.selectedSampleId) || list[0] || null;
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
      renderInspectorDetail(s);
    });
    container.appendChild(div);
  }
  await renderInspectorDetail(activeSample);
}

function stopReplayTimer() {
  if (state.replayTimer) {
    clearInterval(state.replayTimer);
    state.replayTimer = null;
  }
  $('btn-replay-play').textContent = state.lang === 'zh' ? '播放轨迹' : 'Play';
}

async function renderReplayStep() {
  const seq = ++replayRenderSeq;
  const rep = activeReport();
  if (!rep || !rep.episode_results.length) return;
  const ep = rep.episode_results[state.selectedEpisodeIdx] || rep.episode_results[0];
  if (!ep || !ep.trace.length) return;

  state.replayStepIdx = Math.max(0, Math.min(ep.trace.length - 1, state.replayStepIdx));
  const step = ep.trace[state.replayStepIdx];

  $('replay-scrubber').max = String(Math.max(0, ep.trace.length - 1));
  $('replay-scrubber').value = String(state.replayStepIdx);
  $('replay-step-label').textContent = `Step ${step.step} / ${ep.trace.length}`;

  const mcpSummaryBadges =
    ep.action_mode === 'hybrid_mcp' || (ep.tool_calls_count || 0) > 0
      ? `<span class="badge badge-mcp">MCP Calls: ${ep.tool_calls_count || 0}</span>
         <span class="badge badge-neutral">MCP Context: ${(ep.tool_context_tokens || 0).toLocaleString()} tok</span>`
      : '';
  $('replay-ep-summary').innerHTML = `
    <span class="badge ${ep.success ? 'badge-pass' : 'badge-fail'}">${ep.success ? 'SUCCESS' : ep.termination_reason}</span>
    <span class="badge badge-neutral">SPL: ${ep.spl.toFixed(3)}</span>
    <span class="badge badge-neutral">Path: ${ep.path_length_m}m / Opt ${ep.optimal_path_m}m</span>
    <span class="badge ${ep.repeated_action_count > 0 ? 'badge-fail' : 'badge-pass'}">Repeated Actions: ${ep.repeated_action_count} (${pct(ep.repeated_action_rate)})</span>
    ${mcpSummaryBadges}
  `;

  // Timeline chips
  const strip = $('replay-step-strip');
  strip.innerHTML = '';
  ep.trace.forEach((st, idx) => {
    const chip = document.createElement('button');
    const usedMcp = Boolean(st.mcp_tool_called);
    chip.className = `step-chip ${idx === state.replayStepIdx ? 'active' : ''} ${st.is_repeated_action ? 'loop-warn' : usedMcp ? 'mcp-used' : ''}`;
    chip.textContent = `#${st.step} ${st.action}${usedMcp ? ' [MCP]' : ''}${st.is_repeated_action ? ' ⚠' : ''}`;
    if (st.mcp_tool_response_summary) chip.title = st.mcp_tool_response_summary;
    chip.addEventListener('click', () => {
      stopReplayTimer();
      state.replayStepIdx = idx;
      renderReplayStep();
    });
    strip.appendChild(chip);
  });

  $('replay-step-json').textContent = JSON.stringify(step, null, 2);

  // Render exact step observation image
  const imgUrl = `datasets/v1.0.0/images/${step.image_file}`;
  await renderOverlayCanvas($('replay-obs-canvas'), imgUrl, null, {
    stepOverlay: step,
    isStale: () => seq !== replayRenderSeq,
  });

  // Sync live 3D replay viewport
  if (seq !== replayRenderSeq) return;
  const viewRec = state.viewsById.get(step.view_id);
  if (viewRec && state.activeTab === 'replay') {
    $('replay-cam-meta').textContent = `${ep.scene_id} · Node ${step.node_index} · Dist ${step.distance_to_goal_m}m`;
    try {
      await replayViewport.syncToView(viewRec);
    } catch (err) {
      console.error('Replay 3D sync error:', err);
    }
  }
}

async function renderReplay() {
  const rep = activeReport();
  if (!rep) return;
  const sel = $('replay-episode-select');
  sel.innerHTML = rep.episode_results
    .map(
      (ep, idx) =>
        `<option value="${idx}">${ep.episode_id} · ${ep.scene_id} · ${ep.success ? 'PASS' : 'FAIL'} (SPL ${ep.spl.toFixed(2)}, Rep ${ep.repeated_action_count})</option>`,
    )
    .join('');
  state.selectedEpisodeIdx = Math.min(state.selectedEpisodeIdx, Math.max(0, rep.episode_results.length - 1));
  sel.value = String(state.selectedEpisodeIdx);
  await renderReplayStep();
}

async function renderLodMatrix() {
  const rep = activeReport();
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

  // Group paired samples for the chosen scene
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
      const canvas = card.querySelector('canvas');
      await renderOverlayCanvas(canvas, `datasets/v1.0.0/images/${s.image_files[0]}`, s, {
        showGt: true,
        showPred: true,
      });
    }
  }
}

function syncModelSelectors() {
  const html = state.reports
    .map((r, i) => `<option value="${i}">${r.is_simulated ? '[SIM] ' : '[LIVE] '}${r.provider.display_name}</option>`)
    .join('');
  ['filter-model', 'replay-model', 'lod-model'].forEach((id) => {
    const el = $(id);
    if (el) {
      el.innerHTML = html;
      el.value = String(state.selectedReportIdx);
    }
  });
}

async function renderAllViews() {
  updateChromeText();
  renderOverview();
  if (state.activeTab === 'inspector') await renderInspector();
  if (state.activeTab === 'replay') await renderReplay();
  if (state.activeTab === 'lod') await renderLodMatrix();
}

async function switchTab(tab) {
  stopReplayTimer();
  state.activeTab = tab;
  document.querySelectorAll('.tab-btn').forEach((b) => b.classList.toggle('active', b.dataset.tab === tab));
  document.querySelectorAll('.view-panel').forEach((p) => p.classList.toggle('active', p.id === `panel-${tab}`));
  if (tab === 'inspector') {
    await renderInspector();
    inspectorViewport.resize();
  } else if (tab === 'replay') {
    await renderReplay();
    replayViewport.resize();
  } else if (tab === 'lod') {
    await renderLodMatrix();
  }
}

function bindEvents() {
  document.querySelectorAll('.tab-btn').forEach((b) => {
    b.addEventListener('click', () => switchTab(b.dataset.tab));
  });

  ['filter-model', 'replay-model', 'lod-model'].forEach((id) => {
    $(id).addEventListener('change', (e) => {
      state.selectedReportIdx = Number(e.target.value);
      syncModelSelectors();
      renderAllViews();
    });
  });

  ['filter-task', 'filter-scene', 'filter-status'].forEach((id) => {
    $(id).addEventListener('change', () => renderInspector());
  });

  $('chk-gt').addEventListener('change', (e) => {
    state.showGt = e.target.checked;
    renderInspector();
  });
  $('chk-pred').addEventListener('change', (e) => {
    state.showPred = e.target.checked;
    renderInspector();
  });
  $('btn-mv-0').addEventListener('click', () => {
    state.imageSlot = 0;
    renderInspector();
  });
  $('btn-mv-1').addEventListener('click', () => {
    state.imageSlot = 1;
    renderInspector();
  });
  $('btn-sync-cam').addEventListener('click', () => inspectorViewport.applyCameraPose());

  // Replay controls
  $('replay-episode-select').addEventListener('change', (e) => {
    stopReplayTimer();
    state.selectedEpisodeIdx = Number(e.target.value);
    state.replayStepIdx = 0;
    renderReplayStep();
  });
  $('replay-scrubber').addEventListener('input', (e) => {
    stopReplayTimer();
    state.replayStepIdx = Number(e.target.value);
    renderReplayStep();
  });
  $('btn-replay-prev').addEventListener('click', () => {
    stopReplayTimer();
    state.replayStepIdx = Math.max(0, state.replayStepIdx - 1);
    renderReplayStep();
  });
  $('btn-replay-next').addEventListener('click', () => {
    stopReplayTimer();
    state.replayStepIdx += 1;
    renderReplayStep();
  });
  $('btn-replay-reset').addEventListener('click', () => {
    stopReplayTimer();
    state.replayStepIdx = 0;
    renderReplayStep();
  });
  $('btn-replay-play').addEventListener('click', () => {
    if (state.replayTimer) {
      stopReplayTimer();
      return;
    }
    const rep = activeReport();
    const ep = rep?.episode_results[state.selectedEpisodeIdx];
    if (!ep) return;
    $('btn-replay-play').textContent = state.lang === 'zh' ? '暂停' : 'Pause';
    state.replayTimer = setInterval(() => {
      if (state.replayStepIdx >= ep.trace.length - 1) {
        stopReplayTimer();
        return;
      }
      state.replayStepIdx += 1;
      renderReplayStep();
    }, 1100);
  });

  $('lod-scene-select').addEventListener('change', (e) => {
    state.selectedLodScene = e.target.value;
    renderLodMatrix();
  });

  // Theme & language
  $('btn-lang').addEventListener('click', () => {
    state.lang = state.lang === 'zh' ? 'en' : 'zh';
    renderAllViews();
  });
  $('btn-theme').addEventListener('click', () => {
    state.isLight = !state.isLight;
    document.body.classList.toggle('theme-light', state.isLight);
    inspectorViewport.setLightTheme(state.isLight);
    replayViewport.setLightTheme(state.isLight);
    updateChromeText();
  });

  // JSON & CSV Exports
  $('btn-export-json').addEventListener('click', () => {
    const rep = activeReport();
    if (!rep) return;
    triggerDownload(
      `spatialforge_bench_${rep.provider.provider_id}.json`,
      JSON.stringify(rep, null, 2),
      'application/json',
    );
  });
  $('btn-export-csv').addEventListener('click', () => {
    const rep = activeReport();
    if (!rep) return;
    if (state.activeTab === 'overview') {
      triggerDownload('spatialforge_bench_comparison.csv', exportReportsToCsv(state.reports), 'text/csv');
    } else {
      triggerDownload(`spatialforge_bench_${rep.provider.provider_id}_samples.csv`, exportSamplesToCsv(rep), 'text/csv');
    }
  });

  // Import custom user EvalReport JSON (e.g., from live Qwen-VL / GLM-4V / MiniMax / OpenAI run)
  $('btn-import').addEventListener('click', () => $('file-import-report').click());
  $('file-import-report').addEventListener('change', async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      if (!parsed.metrics || !parsed.provider || !Array.isArray(parsed.sample_results)) {
        alert('Invalid EvalReport JSON format.');
        return;
      }
      state.reports.unshift(parsed);
      state.selectedReportIdx = 0;
      syncModelSelectors();
      await renderAllViews();
    } catch (err) {
      alert(`Failed to parse JSON: ${err.message}`);
    } finally {
      e.target.value = '';
    }
  });
}

async function boot() {
  inspectorViewport = new SyncedViewport3D($('inspector-three-stage'));
  replayViewport = new SyncedViewport3D($('replay-three-stage'));
  bindEvents();

  const [manifest, views, comparison] = await Promise.all([
    fetch('datasets/v1.0.0/dataset_manifest.json').then((r) => r.json()),
    fetch('datasets/v1.0.0/views.json').then((r) => r.json()),
    fetch('reports/offline_demo/comparison.json').then((r) => r.json()),
  ]);

  state.manifest = manifest;
  state.comparison = comparison;
  views.forEach((v) => state.viewsById.set(v.view_id, v));
  $('dataset-ver-pill').textContent = `v${manifest.version}`;
  $('dataset-ver-pill').title = `${manifest.total_samples} tasks · ${manifest.total_episodes} episodes · ${manifest.total_views} views`;

  const loadedReports = await Promise.all(
    comparison.runs.map((run) => fetch(`reports/offline_demo/${run.report_file}`).then((r) => r.json())),
  );
  state.reports = loadedReports;

  // Populate scene filter
  const sceneSel = $('filter-scene');
  sceneSel.innerHTML = `<option value="all">All Scenes (${manifest.scenes.length})</option>` +
    manifest.scenes.map((s) => `<option value="${s}">${s}</option>`).join('');

  syncModelSelectors();
  await renderAllViews();
}

boot().catch((err) => {
  console.error('SpatialForge Agent Bench boot error:', err);
  $('banner-text').textContent = `Load error: ${err.message}`;
});
