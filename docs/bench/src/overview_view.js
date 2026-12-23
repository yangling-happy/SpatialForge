/**
 * Overview tab renderer: KPI grid, multi-model comparison table, Vision-Only vs Hybrid MCP panel, and bar charts.
 */
import { $, activeReport } from './bench_store.js';
import { pct, fmtNum, renderBarChart } from './charts_and_export.js';

function renderHybridComparisonCard(state) {
  const hybridCard = $('hybrid-compare-card');
  const hybridGrid = $('hybrid-compare-grid');
  const hybridRun = state.reports.find((r) => (r.action_mode || r.metrics?.hybrid_mcp?.action_mode) === 'hybrid_mcp');
  const visionRef =
    state.reports.find((r) => r.provider.provider_id === 'mock_oracle_noisy') ||
    state.reports.find((r) => (r.action_mode || 'vision_only') === 'vision_only');

  if (!hybridCard || !hybridGrid || !hybridRun || !visionRef) {
    if (hybridCard) hybridCard.classList.add('hidden');
    return;
  }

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
}

export function renderOverview(state, onSelectReport) {
  const rep = activeReport(state);
  if (!rep) return;
  const m = rep.metrics;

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

  $('kpi-grid').innerHTML = kpis
    .map(
      (k) => `
    <div class="kpi-card">
      <div class="kpi-label">${k.label}</div>
      <div class="kpi-val">${k.val}</div>
      <div class="kpi-sub">${k.sub}</div>
    </div>`,
    )
    .join('');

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
    tr.addEventListener('click', () => onSelectReport(idx));
    tbody.appendChild(tr);
  });

  renderHybridComparisonCard(state);

  const taskItems = Object.entries(m.per_task_scores || {}).map(([task, data]) => ({
    label: task,
    value: data.pass_rate || 0,
    displayValue: pct(data.pass_rate),
  }));
  renderBarChart($('task-chart'), taskItems, (it) => (it.value >= 0.75 ? '#10b981' : it.value >= 0.45 ? '#f59e0b' : '#ef4444'));

  const failEntries = Object.entries(m.failure_breakdown || {}).sort((a, b) => b[1] - a[1]);
  const maxFail = Math.max(1, ...failEntries.map(([, c]) => c));
  renderBarChart(
    $('failure-chart'),
    failEntries.map(([k, count]) => ({ label: k, value: count / maxFail, displayValue: `${count}` })),
    () => '#ef4444',
  );
}
