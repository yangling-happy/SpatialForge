/**
 * Multi-Step Navigation Trajectory Replay tab controller (with MCP tool-call diagnostics).
 */
import { $, activeReport } from './bench_store.js';
import { pct } from './charts_and_export.js';
import { renderOverlayCanvas } from './overlay_canvas.js';

let replayRenderSeq = 0;

export function stopReplayTimer(state) {
  if (state.replayTimer) {
    clearInterval(state.replayTimer);
    state.replayTimer = null;
  }
  $('btn-replay-play').textContent = state.lang === 'zh' ? '播放轨迹' : 'Play';
}

export async function renderReplayStep(state, replayViewport) {
  const seq = ++replayRenderSeq;
  const rep = activeReport(state);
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

  const strip = $('replay-step-strip');
  strip.innerHTML = '';
  ep.trace.forEach((st, idx) => {
    const chip = document.createElement('button');
    const usedMcp = Boolean(st.mcp_tool_called);
    chip.className = `step-chip ${idx === state.replayStepIdx ? 'active' : ''} ${st.is_repeated_action ? 'loop-warn' : usedMcp ? 'mcp-used' : ''}`;
    chip.textContent = `#${st.step} ${st.action}${usedMcp ? ' [MCP]' : ''}${st.is_repeated_action ? ' ⚠' : ''}`;
    if (st.mcp_tool_response_summary) chip.title = st.mcp_tool_response_summary;
    chip.addEventListener('click', () => {
      stopReplayTimer(state);
      state.replayStepIdx = idx;
      renderReplayStep(state, replayViewport);
    });
    strip.appendChild(chip);
  });

  $('replay-step-json').textContent = JSON.stringify(step, null, 2);

  const imgUrl = `datasets/v1.0.0/images/${step.image_file}`;
  await renderOverlayCanvas($('replay-obs-canvas'), imgUrl, null, {
    stepOverlay: step,
    isStale: () => seq !== replayRenderSeq,
  });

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

export async function renderReplay(state, replayViewport) {
  const rep = activeReport(state);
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
  await renderReplayStep(state, replayViewport);
}
