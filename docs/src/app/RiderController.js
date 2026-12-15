/**
 * Rider Field Navigation & First-Person Walkthrough Controller.
 *
 * Manages 1.52m walkthrough animation, per-step arrival check-ins, remaining ETA
 * calculation, optional Web Speech voice prompts, and landmark recentering.
 */

import * as THREE from 'three';

export class RiderController {
  constructor({ store, engine, i18n, onRenderLists, onSyncDeepLink, onShowToast }) {
    this.store = store;
    this.engine = engine;
    this.i18n = i18n;
    this.onRenderLists = onRenderLists;
    this.onSyncDeepLink = onSyncDeepLink;
    this.onShowToast = onShowToast;
  }

  updateWalkButtonLabel() {
    const state = this.store.state;
    const loc = this.i18n.localizeStoreMeta(state.activeManifest);
    const label = state.walking
      ? this.i18n.t('panel.walkStop')
      : this.i18n.t('panel.walkStart', { sec: loc.avgSec });
    const btn = document.getElementById('btn-start-walk');
    const mobBtn = document.getElementById('btn-mobile-walk');
    if (btn) btn.textContent = label;
    if (mobBtn) mobBtn.textContent = label;
  }

  stopWalkthrough() {
    if (this.store.state.walking) {
      this.engine.sequencer.stop();
      this.store.set({ walking: false });
    }
    this.updateWalkButtonLabel();
  }

  toggleWalkthrough() {
    if (this.store.state.walking) {
      this.stopWalkthrough();
      return;
    }
    const route = this.store.state.activeManifest?.navigation_route;
    if (!route) return;
    this.store.set({ walking: true });
    this.updateWalkButtonLabel();
    this.engine.sequencer.startRiderWalkthrough(
      route,
      (payload) => this.updateWalkBanner(payload),
      () => {
        this.store.set({ walking: false });
        this.updateWalkButtonLabel();
        this.onShowToast(this.i18n.t('toast.arrived', { label: route.pickup_label }));
      },
      10000,
    );
  }

  setWalkProgress(u) {
    const route = this.store.state.activeManifest?.navigation_route;
    if (!route) return null;
    this.stopWalkthrough();
    return this.engine.sequencer.setWalkthroughProgress(u, route, (payload) => this.updateWalkBanner(payload));
  }

  updateWalkBanner(payload) {
    const banner = document.getElementById('walk-banner');
    const mobBanner = document.getElementById('mobile-walk-status');
    if (!payload) {
      banner?.classList.add('hidden');
      mobBanner?.classList.add('hidden');
      return;
    }
    const manifest = this.store.state.activeManifest;
    const sid = manifest?.scene_id;
    const wpLoc = this.i18n.localizeWaypoint(sid, payload.waypoint);
    const stepText = this.i18n.t('panel.stepBadge', {
      step: payload.stepIndex,
      total: payload.totalSteps,
    });
    const remText = payload.remainingM <= 0.1
      ? this.i18n.t('panel.arrived')
      : this.i18n.t('panel.distanceRemaining', { dist: payload.remainingM.toFixed(1) });
    const instText = `${wpLoc.label} · ${wpLoc.instruction}`;

    banner?.classList.remove('hidden');
    document.getElementById('walk-step-pill').textContent = stepText;
    document.getElementById('walk-instruction').textContent = instText;
    document.getElementById('walk-remaining').textContent = remText;

    mobBanner?.classList.remove('hidden');
    document.getElementById('m-walk-step').textContent = `${payload.stepIndex}/${payload.totalSteps}`;
    document.getElementById('m-walk-inst').textContent = wpLoc.label;
    document.getElementById('m-walk-rem').textContent = remText;

    this.store.set({ activeWaypointStep: payload.stepIndex });
    this.engine.storeOverlay.setActiveWaypoint(payload.stepIndex);
    this.onRenderLists(manifest);
  }

  speakInstruction(text) {
    if (!this.store.state.voiceEnabled || !text || typeof window === 'undefined' || !('speechSynthesis' in window)) {
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = this.i18n.lang === 'zh-CN' ? 'zh-CN' : this.i18n.lang === 'ja' ? 'ja-JP' : 'en-US';
      utter.rate = 1.05;
      window.speechSynthesis.speak(utter);
    } catch {
      // Gracefully ignore speech synthesis failures
    }
  }

  syncVoiceButtons() {
    const enabled = this.store.state.voiceEnabled;
    const label = this.i18n.t(enabled ? 'panel.voiceOn' : 'panel.voiceOff');
    ['btn-rider-voice', 'btn-mobile-voice'].forEach((id) => {
      const btn = document.getElementById(id);
      if (!btn) return;
      btn.textContent = label;
      btn.classList.toggle('active', enabled);
    });
  }

  toggleVoice() {
    const next = !this.store.state.voiceEnabled;
    this.store.set({ voiceEnabled: next });
    if (!next && typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    this.syncVoiceButtons();
  }

  updateProgressUi(manifest) {
    const fill = document.getElementById('rider-progress-fill');
    const text = document.getElementById('rider-progress-text');
    const prog = this.store.computeRiderProgress(manifest);
    if (!fill || !text || prog.total === 0) return;
    fill.style.width = `${prog.pct}%`;
    text.textContent = prog.complete
      ? this.i18n.t('panel.progressComplete', { total: prog.total })
      : this.i18n.t('panel.progressDone', { done: prog.doneCount, total: prog.total, sec: prog.remainingSec });
  }

  toggleStepArrived(sceneId, stepIndex) {
    if (!sceneId) return;
    const { added, steps } = this.store.toggleCheckedStep(sceneId, stepIndex);
    const manifest = this.store.state.activeManifest;
    if (manifest && manifest.scene_id === sceneId) {
      this.onRenderLists(manifest);
      this.updateProgressUi(manifest);
      const nextWp = (manifest.navigation_route?.waypoints || []).find((w) => !steps.has(w.step_index));
      if (nextWp && added) {
        const wpLoc = this.i18n.localizeWaypoint(sceneId, nextWp);
        this.speakInstruction(`${wpLoc.label}，${wpLoc.instruction}`);
      } else if (!nextWp && added) {
        this.speakInstruction(this.i18n.t('panel.arrived'));
      }
    }
  }

  focusWaypoint(wp, speak = false) {
    this.stopWalkthrough();
    const manifest = this.store.state.activeManifest;
    this.store.set({ activeWaypointStep: wp.step_index });
    this.engine.storeOverlay.setActiveWaypoint(wp.step_index);
    this.onRenderLists(manifest);
    this.onSyncDeepLink();

    const eyePos = new THREE.Vector3(wp.position.x, 1.48, wp.position.z);
    const lookAt = new THREE.Vector3(wp.look_at.x, wp.look_at.y, wp.look_at.z);
    this.engine.animateCameraTo(eyePos, lookAt, 640);

    const route = manifest?.navigation_route;
    const totalSteps = route?.waypoints?.length || 1;
    const remainingM = Math.max(0, (route?.total_distance_m || 0) - wp.distance_from_start_m);
    this.updateWalkBanner({ stepIndex: wp.step_index, totalSteps, waypoint: wp, remainingM });

    const wpLoc = this.i18n.localizeWaypoint(manifest?.scene_id, wp);
    if (speak) this.speakInstruction(`${wpLoc.label}，${wpLoc.instruction}`);
    document.getElementById('inspector-body').innerHTML = `
      <strong>${wpLoc.label}</strong> (${wp.zone})<br/>
      ${wpLoc.instruction}<br/>
      ${this.i18n.t('panel.distanceFromEntry')}<code>${wp.distance_from_start_m.toFixed(1)}m</code>
    `;
  }

  recenterToCurrentLandmark() {
    const manifest = this.store.state.activeManifest;
    const wps = manifest?.navigation_route?.waypoints || [];
    if (!wps.length) return;
    const checked = this.store.getCheckedSteps(manifest.scene_id);
    const target = wps.find((w) => !checked.has(w.step_index))
      || wps.find((w) => w.step_index === this.store.state.activeWaypointStep)
      || wps[0];
    this.focusWaypoint(target, true);
  }
}
