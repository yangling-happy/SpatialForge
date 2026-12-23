/**
 * Shared reactive state & i18n strings for SpatialForge Agent Bench Workbench.
 */

export const STRINGS = {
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

export function createBenchState() {
  return {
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
    selectedEpisodeIdx: 0,
    replayStepIdx: 0,
    replayTimer: null,
    selectedLodScene: 'real_sz_baozi',
  };
}

export function $(id) {
  return document.getElementById(id);
}

export function activeReport(state) {
  return state.reports[state.selectedReportIdx] || state.reports[0] || null;
}

export function t(state, key) {
  return STRINGS[state.lang]?.[key] || STRINGS.en[key] || key;
}
