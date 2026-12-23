/**
 * SpatialForge Agent Bench Interactive Workbench — Thin Assembly & Event Router.
 */
import { $, activeReport, createBenchState, t } from './bench_store.js';
import { triggerDownload, exportReportsToCsv, exportSamplesToCsv } from './charts_and_export.js';
import { renderInspector } from './inspector_view.js';
import { renderLodMatrix } from './lod_view.js';
import { renderOverview } from './overview_view.js';
import { renderReplay, renderReplayStep, stopReplayTimer } from './replay_view.js';
import { SyncedViewport3D } from './viewport_sync.js';

const state = createBenchState();
let inspectorViewport = null;
let replayViewport = null;

function updateChromeText() {
  $('back-link').textContent = t(state, 'backToMap');
  $('tab-overview').textContent = t(state, 'tabOverview');
  $('tab-inspector').textContent = t(state, 'tabInspector');
  $('tab-replay').textContent = t(state, 'tabReplay');
  $('tab-lod').textContent = t(state, 'tabLod');
  $('btn-import').textContent = t(state, 'importBtn');
  $('btn-export-json').textContent = t(state, 'exportJson');
  $('btn-export-csv').textContent = t(state, 'exportCsv');
  $('btn-sync-cam').textContent = t(state, 'syncCam');
  $('btn-lang').textContent = state.lang === 'zh' ? 'EN' : '中文';
  $('btn-theme').textContent = state.isLight ? (state.lang === 'zh' ? '深色' : 'Dark') : (state.lang === 'zh' ? '浅色' : 'Light');

  const hasLive = state.reports.some((r) => !r.is_simulated);
  $('integrity-banner').classList.toggle('live-mode', hasLive);
  $('banner-badge').className = `badge ${hasLive ? 'badge-live' : 'badge-sim'}`;
  $('banner-badge').textContent = hasLive ? 'MIXED / LIVE REPORT' : 'SIMULATED OFFLINE DEMO';
  $('banner-text').textContent = hasLive ? t(state, 'liveBanner') : t(state, 'simBanner');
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
  renderOverview(state, (idx) => {
    state.selectedReportIdx = idx;
    syncModelSelectors();
    renderAllViews();
  });
  if (state.activeTab === 'inspector') await renderInspector(state, inspectorViewport);
  if (state.activeTab === 'replay') await renderReplay(state, replayViewport);
  if (state.activeTab === 'lod') await renderLodMatrix(state);
}

async function switchTab(tab) {
  stopReplayTimer(state);
  state.activeTab = tab;
  document.querySelectorAll('.tab-btn').forEach((b) => b.classList.toggle('active', b.dataset.tab === tab));
  document.querySelectorAll('.view-panel').forEach((p) => p.classList.toggle('active', p.id === `panel-${tab}`));
  if (tab === 'inspector') {
    await renderInspector(state, inspectorViewport);
    inspectorViewport.resize();
  } else if (tab === 'replay') {
    await renderReplay(state, replayViewport);
    replayViewport.resize();
  } else if (tab === 'lod') {
    await renderLodMatrix(state);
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
    $(id).addEventListener('change', () => renderInspector(state, inspectorViewport));
  });

  $('chk-gt').addEventListener('change', (e) => {
    state.showGt = e.target.checked;
    renderInspector(state, inspectorViewport);
  });
  $('chk-pred').addEventListener('change', (e) => {
    state.showPred = e.target.checked;
    renderInspector(state, inspectorViewport);
  });
  $('btn-mv-0').addEventListener('click', () => {
    state.imageSlot = 0;
    renderInspector(state, inspectorViewport);
  });
  $('btn-mv-1').addEventListener('click', () => {
    state.imageSlot = 1;
    renderInspector(state, inspectorViewport);
  });
  $('btn-sync-cam').addEventListener('click', () => inspectorViewport.applyCameraPose());

  $('replay-episode-select').addEventListener('change', (e) => {
    stopReplayTimer(state);
    state.selectedEpisodeIdx = Number(e.target.value);
    state.replayStepIdx = 0;
    renderReplayStep(state, replayViewport);
  });
  $('replay-scrubber').addEventListener('input', (e) => {
    stopReplayTimer(state);
    state.replayStepIdx = Number(e.target.value);
    renderReplayStep(state, replayViewport);
  });
  $('btn-replay-prev').addEventListener('click', () => {
    stopReplayTimer(state);
    state.replayStepIdx = Math.max(0, state.replayStepIdx - 1);
    renderReplayStep(state, replayViewport);
  });
  $('btn-replay-next').addEventListener('click', () => {
    stopReplayTimer(state);
    state.replayStepIdx += 1;
    renderReplayStep(state, replayViewport);
  });
  $('btn-replay-reset').addEventListener('click', () => {
    stopReplayTimer(state);
    state.replayStepIdx = 0;
    renderReplayStep(state, replayViewport);
  });
  $('btn-replay-play').addEventListener('click', () => {
    if (state.replayTimer) {
      stopReplayTimer(state);
      return;
    }
    const rep = activeReport(state);
    const ep = rep?.episode_results[state.selectedEpisodeIdx];
    if (!ep) return;
    $('btn-replay-play').textContent = state.lang === 'zh' ? '暂停' : 'Pause';
    state.replayTimer = setInterval(() => {
      if (state.replayStepIdx >= ep.trace.length - 1) {
        stopReplayTimer(state);
        return;
      }
      state.replayStepIdx += 1;
      renderReplayStep(state, replayViewport);
    }, 1100);
  });

  $('lod-scene-select').addEventListener('change', (e) => {
    state.selectedLodScene = e.target.value;
    renderLodMatrix(state);
  });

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

  $('btn-export-json').addEventListener('click', () => {
    const rep = activeReport(state);
    if (!rep) return;
    triggerDownload(
      `spatialforge_bench_${rep.provider.provider_id}.json`,
      JSON.stringify(rep, null, 2),
      'application/json',
    );
  });
  $('btn-export-csv').addEventListener('click', () => {
    const rep = activeReport(state);
    if (!rep) return;
    if (state.activeTab === 'overview') {
      triggerDownload('spatialforge_bench_comparison.csv', exportReportsToCsv(state.reports), 'text/csv');
    } else {
      triggerDownload(`spatialforge_bench_${rep.provider.provider_id}_samples.csv`, exportSamplesToCsv(rep), 'text/csv');
    }
  });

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

  state.reports = await Promise.all(
    comparison.runs.map((run) => fetch(`reports/offline_demo/${run.report_file}`).then((r) => r.json())),
  );

  $('filter-scene').innerHTML =
    `<option value="all">All Scenes (${manifest.scenes.length})</option>` +
    manifest.scenes.map((s) => `<option value="${s}">${s}</option>`).join('');

  syncModelSelectors();
  await renderAllViews();
}

boot().catch((err) => {
  console.error('SpatialForge Agent Bench boot error:', err);
  $('banner-text').textContent = `Load error: ${err.message}`;
});
