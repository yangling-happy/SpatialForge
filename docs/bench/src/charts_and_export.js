/**
 * Comparison table rendering, task-breakdown bar charts, failure breakdown, and JSON/CSV export helpers.
 */

export function pct(v) {
  if (v == null || Number.isNaN(v)) return '—';
  return `${(v * 100).toFixed(1)}%`;
}

export function fmtNum(v, digits = 3) {
  if (v == null || Number.isNaN(v)) return '—';
  return Number(v).toFixed(digits);
}

export function triggerDownload(filename, content, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function exportReportsToCsv(reports) {
  const headers = [
    'provider_id',
    'display_name',
    'model_name',
    'action_mode',
    'is_simulated',
    'dataset_version',
    'overall_accuracy',
    'grounding_mean_iou',
    'grounding_iou_at_50',
    'click_success_rate',
    'navigation_success_rate',
    'spl',
    'average_steps_all',
    'repeated_action_rate',
    'tool_call_rate',
    'avg_tool_calls',
    'hybrid_gain_spl',
    'context_token_overhead',
    'ttft_mean_ms',
    'latency_mean_ms',
    'total_tokens',
    'estimated_cost_usd',
    'lod_delta_low_minus_high',
  ];
  const lines = [headers.join(',')];
  for (const r of reports) {
    const m = r.metrics;
    const hm = m.hybrid_mcp || {};
    const row = [
      r.provider.provider_id,
      `"${String(r.provider.display_name).replaceAll('"', '""')}"`,
      r.provider.model_name,
      r.action_mode || 'vision_only',
      r.is_simulated,
      r.dataset_version,
      m.overall_accuracy,
      m.grounding_mean_iou,
      m.grounding_iou_at_50,
      m.click_success_rate,
      m.navigation_success_rate,
      m.spl,
      m.average_steps_all,
      m.repeated_action_rate,
      hm.tool_call_rate ?? 0,
      hm.avg_tool_calls ?? 0,
      hm.hybrid_gain_spl ?? '',
      hm.context_token_overhead ?? 0,
      m.ttft_stats?.mean_ms ?? '',
      m.latency_stats?.mean_ms ?? '',
      m.total_tokens,
      m.estimated_cost_usd,
      m.lod_robustness?.delta_low_minus_high_pass_rate ?? '',
    ];
    lines.push(row.join(','));
  }
  return lines.join('\n') + '\n';
}

export function exportSamplesToCsv(report) {
  const headers = [
    'sample_id',
    'task_type',
    'scene_id',
    'lod_tier',
    'passed',
    'score',
    'iou',
    'click_hit',
    'failure_category',
    'latency_ms',
    'total_tokens',
  ];
  const lines = [headers.join(',')];
  for (const s of report.sample_results || []) {
    lines.push(
      [
        s.sample_id,
        s.task_type,
        s.scene_id,
        s.lod_tier,
        s.passed,
        s.score,
        s.iou ?? '',
        s.click_hit ?? '',
        s.failure_category || '',
        s.latency_ms ?? '',
        s.total_tokens ?? 0,
      ].join(','),
    );
  }
  return lines.join('\n') + '\n';
}

export function renderBarChart(containerEl, items, colorFn) {
  containerEl.innerHTML = '';
  if (!items.length) {
    containerEl.innerHTML = '<div class="muted">No data</div>';
    return;
  }
  for (const item of items) {
    const row = document.createElement('div');
    row.className = 'bar-row';
    const ratio = Math.max(0, Math.min(1, item.value));
    const fillCol = colorFn ? colorFn(item) : '#3b82f6';
    row.innerHTML = `
      <div class="mono" style="font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${item.label}">${item.label}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${(ratio * 100).toFixed(1)}%;background:${fillCol};"></div></div>
      <div class="mono" style="text-align:right;font-size:11.5px;">${item.displayValue}</div>
    `;
    containerEl.appendChild(row);
  }
}
