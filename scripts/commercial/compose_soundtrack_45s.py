#!/usr/bin/env python3
"""Minimalist Apple × OpenAI 45.00s editorial film soundtrack (120 BPM, 48kHz stereo).

Aesthetic: Warm felt piano / Rhodes electric piano + understated studio percussion
(soft felt kick, dry tactile finger snap, gentle brushed shaker) — human, confident,
editorial, zero cheesy EDM / zero sci-fi AI synth.
Locked strictly to 120 BPM (0.500 s/beat = 90 beats = 45.000 s exact).
"""

from __future__ import annotations

import argparse
import math
import wave
from pathlib import Path

import numpy as np

SR = 48_000
DURATION_S = 45.0
BPM = 120.0
BEAT_S = 60.0 / BPM  # 0.500s exact


def _mix(buf: np.ndarray, start_s: float, sig: np.ndarray, gain: float = 1.0, pan: float = 0.0) -> None:
    i0 = round(start_s * SR)
    if i0 >= buf.shape[0] or i0 + len(sig) <= 0:
        return
    src0 = max(0, -i0)
    dst0 = max(0, i0)
    count = min(len(sig) - src0, buf.shape[0] - dst0)
    if count <= 0:
        return
    ang = (pan + 1.0) * math.pi * 0.25
    chunk = sig[src0 : src0 + count]
    buf[dst0 : dst0 + count, 0] += chunk * (math.cos(ang) * gain)
    buf[dst0 : dst0 + count, 1] += chunk * (math.sin(ang) * gain)


def felt_piano(freq_hz: float, dur_s: float = 1.6, softness: float = 1.0) -> np.ndarray:
    """Warm, intimate felt piano note (OpenAI / Apple launch film signature tone)."""
    t = np.arange(int(SR * dur_s)) / SR
    attack = 1.0 - np.exp(-t * 165.0)
    decay = np.exp(-t * (1.35 if dur_s >= 1.5 else 2.4))
    h1 = np.sin(2.0 * np.pi * freq_hz * t)
    h2 = 0.28 * softness * np.sin(2.0 * np.pi * (freq_hz * 2.0) * t) * np.exp(-t * 3.8)
    h3 = 0.10 * softness * np.sin(2.0 * np.pi * (freq_hz * 3.0) * t) * np.exp(-t * 7.5)
    h4 = 0.03 * np.sin(2.0 * np.pi * (freq_hz * 4.0) * t) * np.exp(-t * 14.0)
    # Soft felt hammer thump
    felt = 0.035 * np.sin(2.0 * np.pi * 135.0 * t) * np.exp(-t * 70.0)
    fade = np.ones_like(t)
    tail = min(len(t), int(SR * 0.08))
    fade[-tail:] = np.linspace(1.0, 0.0, tail)
    return (h1 + h2 + h3 + h4 + felt) * attack * decay * fade


def marimba_pluck(freq_hz: float, dur_s: float = 0.42) -> np.ndarray:
    """Clean warm wooden marimba / Rhodes rhythmic pluck."""
    t = np.arange(int(SR * dur_s)) / SR
    attack = 1.0 - np.exp(-t * 320.0)
    decay = np.exp(-t * 5.8)
    h1 = np.sin(2.0 * np.pi * freq_hz * t)
    h2 = 0.18 * np.sin(2.0 * np.pi * (freq_hz * 4.0) * t) * np.exp(-t * 26.0)
    fade = np.ones_like(t)
    tail = min(len(t), int(SR * 0.04))
    fade[-tail:] = np.linspace(1.0, 0.0, tail)
    return (h1 + h2) * attack * decay * fade


def felt_kick(dur_s: float = 0.25) -> np.ndarray:
    t = np.arange(int(SR * dur_s)) / SR
    freq = 45.0 + 68.0 * np.exp(-t * 38.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / SR
    body = np.sin(phase) * np.exp(-t * 14.0)
    atk = np.sin(2.0 * np.pi * 175.0 * t) * np.exp(-t * 95.0) * 0.28
    return (body + atk) * (1.0 - np.exp(-t * 420.0))


def dry_snap(rng: np.random.Generator, pitch: float = 1.0) -> np.ndarray:
    t = np.arange(int(SR * 0.09)) / SR
    env1 = np.exp(-t * 88.0)
    t2 = np.maximum(0.0, t - 0.010)
    env2 = np.where(t >= 0.010, np.exp(-t2 * 72.0), 0.0)
    n = rng.normal(0.0, 1.0, len(t))
    bp = n * (np.sin(2.0 * np.pi * (1700.0 * pitch) * t) + 0.55 * np.sin(2.0 * np.pi * (2900.0 * pitch) * t))
    wood = np.sin(2.0 * np.pi * (800.0 * pitch) * t) * np.exp(-t * 95.0) * 0.40
    return bp * (0.4 * env1 + 0.6 * env2) * 0.34 + wood


def brush_tick(rng: np.random.Generator, accent: float = 1.0) -> np.ndarray:
    t = np.arange(int(SR * 0.05)) / SR
    n = rng.normal(0.0, 1.0, len(t))
    hp = np.diff(np.diff(n, prepend=0.0), prepend=0.0)
    env = np.where(t < 0.007, t / 0.007, np.exp(-(t - 0.007) * 78.0))
    return hp * env * 0.075 * accent


def sub_bass(freq_hz: float, dur_s: float = 0.72) -> np.ndarray:
    t = np.arange(int(SR * dur_s)) / SR
    atk = 1.0 - np.exp(-t * 120.0)
    dec = np.exp(-t * 3.1)
    sig = np.sin(2.0 * np.pi * freq_hz * t) + 0.18 * np.sin(2.0 * np.pi * (freq_hz * 2.0) * t) * np.exp(-t * 8.0)
    fade = np.ones_like(t)
    tail = min(len(t), int(SR * 0.06))
    fade[-tail:] = np.linspace(1.0, 0.0, tail)
    return sig * atk * dec * fade


def soft_swell(rng: np.random.Generator, dur_s: float = 0.42) -> np.ndarray:
    t = np.arange(int(SR * dur_s)) / SR
    n = rng.normal(0.0, 1.0, len(t))
    sm = np.convolve(n, np.ones(56) / 56.0, mode="same")
    pk = dur_s * 0.84
    env = np.where(t < pk, (t / pk) ** 2.3, np.exp(-((t - pk) / (dur_s * 0.11)) ** 2))
    return sm * env * 0.24


def studio_room(buf: np.ndarray) -> np.ndarray:
    out = buf.copy()
    for d_s, gl, gr in [(0.031, 0.15, 0.08), (0.059, 0.07, 0.14), (0.097, 0.08, 0.05), (0.149, 0.04, 0.07)]:
        d = round(d_s * SR)
        if d < buf.shape[0]:
            out[d:, 0] += buf[: buf.shape[0] - d, 1] * gl
            out[d:, 1] += buf[: buf.shape[0] - d, 0] * gr
    return out


def compose_45s(out_wav: Path, seed: int = 20261219) -> None:
    rng = np.random.default_rng(seed)
    buf = np.zeros((int(SR * DURATION_S), 2), dtype=np.float64)
    kick = felt_kick()

    # ACT 1 (0.0 - 4.5s): Quiet, contemplative OpenAI-style felt-piano intro (zero drums yet!)
    # Gentle motif in Ab major / F minor 9
    intro_notes = [
        (0.05, 311.13, 2.0, -0.22, 0.28),  # Eb4
        (0.55, 392.00, 1.8, 0.18, 0.24),   # G4
        (1.10, 415.30, 2.0, -0.10, 0.26),  # Ab4
        (2.25, 261.63, 2.2, -0.25, 0.30),  # C4 (synced to Light Flip!)
        (2.27, 466.16, 2.2, 0.25, 0.26),   # Bb4
        (3.00, 523.25, 1.6, 0.08, 0.25),   # C5
        (3.75, 415.30, 1.1, -0.15, 0.22),  # Ab4
    ]
    for ts, hz, dur, pan, g in intro_notes:
        _mix(buf, ts, felt_piano(hz, dur_s=dur), gain=g, pan=pan)
    _mix(buf, 2.25, dry_snap(rng, 1.05), gain=0.28, pan=0.0)
    _mix(buf, 4.08, soft_swell(rng, 0.42), gain=0.80, pan=0.0)

    # ACTS 2-6 (4.5s - 41.0s): Warm rhythmic editorial propulsion across 7 harmonic chapters
    # Each tuple: (start_s, end_s, bass_hz, chord_hzs, groove_energy)
    chapters = [
        # Act 2: Three.js 3D Architectural Hero Orbits (4.5 - 13.5s)
        (4.5, 7.5, 87.31, [207.65, 261.63, 311.13, 392.00, 415.30], 0.90),    # Fm9 (Hutong snow)
        (7.5, 10.5, 69.30, [207.65, 261.63, 311.13, 349.23, 415.30], 0.95),   # DbMaj9 (Shanghai B1)
        (10.5, 13.5, 103.83, [261.63, 311.13, 392.00, 466.16, 523.25], 1.00), # AbMaj9 (Shenzhen Light)
        # Act 3: GitHub Open-Source Editorial (13.5 - 18.5s) — slightly calmer, clear & airy
        (13.5, 16.0, 77.78, [233.08, 261.63, 349.23, 392.00, 466.16], 0.78),  # Eb6/9
        (16.0, 18.5, 87.31, [207.65, 261.63, 311.13, 392.00, 523.25], 0.82),  # Fm9
        # Act 4: Live Web 4-Step Walkthrough (18.5 - 28.5s) — crisp forward drive!
        (18.5, 21.0, 69.30, [207.65, 261.63, 349.23, 415.30, 523.25], 1.00),  # DbMaj9
        (21.0, 23.5, 77.78, [233.08, 311.13, 349.23, 392.00, 466.16], 1.00),  # Eb6/9
        (23.5, 26.0, 103.83, [261.63, 311.13, 392.00, 466.16, 523.25], 1.02), # AbMaj9
        (26.0, 28.5, 87.31, [207.65, 261.63, 311.13, 392.00, 466.16], 0.98),  # Fm11
        # Act 5: Mobile Dual-Phone Showcase (28.5 - 34.5s) — bright lift on gallery white!
        (28.5, 31.5, 69.30, [261.63, 311.13, 349.23, 415.30, 523.25], 1.04),  # DbMaj9 high
        (31.5, 34.5, 103.83, [261.63, 311.13, 392.00, 466.16, 622.25], 1.04), # AbMaj9 sparkle
        # Act 6: Agent Bench Evaluation & Trajectory Replay (34.5 - 41.0s) — focused, crisp tech pulse
        (34.5, 37.5, 87.31, [207.65, 261.63, 311.13, 392.00, 415.30], 0.94),  # Fm9
        (37.5, 41.0, 77.78, [233.08, 311.13, 349.23, 415.30, 466.16], 0.98),  # Eb11 tension
    ]

    # Percussion grid: beats 9..81 (4.5s to 40.5s)
    for beat in range(9, 82):
        tb = beat * BEAT_S
        # Energy scaling by section (calmer during GitHub editorial 13.5-18.5s)
        e = 0.72 if 13.5 <= tb < 18.5 else 1.0
        rel_b = beat - 9
        if rel_b % 2 == 0:
            _mix(buf, tb, kick, gain=0.58 * e, pan=0.0)
        if rel_b % 4 == 1 and e > 0.8:
            _mix(buf, tb + 0.25, kick, gain=0.30 * e, pan=0.0)
        if rel_b % 2 == 1:
            _mix(buf, tb, dry_snap(rng, 0.97 + (rel_b % 3) * 0.05), gain=0.40 * e, pan=0.14 if rel_b % 4 == 1 else -0.14)
        _mix(buf, tb, brush_tick(rng, 1.0), gain=0.52 * e, pan=-0.22)
        if tb + 0.25 < 40.95:
            _mix(buf, tb + 0.25, brush_tick(rng, 0.58), gain=0.45 * e, pan=0.22)

    # Melodic marimba + warm felt piano + sub bass per chapter
    pat = [0, 2, 1, 3, 4, 2, 3, 1]
    for s0, s1, bass_hz, chord, energy in chapters:
        # Warm felt piano chord entry
        for idx, hz in enumerate(chord[:4]):
            _mix(buf, s0 + idx * 0.012, felt_piano(hz, dur_s=2.0), gain=0.14 * energy, pan=-0.36 + idx * 0.24)
        # Rhythmic sub bass + wooden marimba pulse
        step = 0
        tc = s0
        while tc < s1 - 0.05:
            if step % 2 == 0:
                _mix(buf, tc, sub_bass(bass_hz, dur_s=0.55), gain=0.38 * energy, pan=0.0)
            hz = chord[pat[step % len(pat)]]
            gain_p = (0.19 if step % 4 == 0 else 0.12) * energy
            _mix(buf, tc, marimba_pluck(hz, dur_s=0.40), gain=gain_p, pan=-0.26 if step % 2 == 0 else 0.26)
            step += 1
            tc = round(s0 + step * 0.25, 4)

    # Subtle airy swells on major editorial act flips
    for flip in (10.5, 13.5, 18.5, 28.5, 34.5, 41.0):
        _mix(buf, flip - 0.40, soft_swell(rng, 0.40), gain=0.68, pan=0.0)

    # Tactile UI clicks synced to 4 Web steps & Agent Bench Replay steps
    for ui_t in (21.0, 23.5, 26.0, 31.5, 37.5, 38.375, 39.25, 40.125):
        _mix(buf, ui_t, dry_snap(rng, 1.32), gain=0.22, pan=0.0)

    # ACT 7 (41.0 - 45.0s): Poised OpenAI × Apple resolve
    _mix(buf, 41.0, kick, gain=0.48, pan=0.0)
    _mix(buf, 41.0, sub_bass(103.83, dur_s=3.2), gain=0.36, pan=0.0)
    for idx, hz in enumerate([207.65, 261.63, 311.13, 392.00, 466.16]):
        _mix(buf, 41.0 + idx * 0.025, felt_piano(hz, dur_s=3.4), gain=0.17, pan=-0.4 + idx * 0.2)
    # Final delicate high Ab5 bell-like piano touch on logo lockup at 42.5s
    _mix(buf, 42.50, felt_piano(523.25, dur_s=2.2), gain=0.16, pan=-0.12)
    _mix(buf, 42.54, felt_piano(830.61, dur_s=2.2, softness=0.7), gain=0.10, pan=0.16)

    buf = studio_room(buf)

    # Smooth fade-in (20ms) & clean fade-out to digital silence over final 0.70s
    fi = int(SR * 0.020)
    fo = int(SR * 0.70)
    buf[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    buf[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None]

    # Transparent studio soft limiter -> target peak -1.5 dBFS (~ -14.5 LUFS)
    buf = np.tanh(buf * 1.15) / 1.15
    pk = float(np.max(np.abs(buf)))
    if pk > 1e-6:
        buf *= (10.0 ** (-1.5 / 20.0)) / pk

    pcm = np.clip(buf * 32767.0, -32768, 32767).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Composed 45.00s Apple/OpenAI soundtrack -> {out_wav} ({out_wav.stat().st_size // 1024} KB)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    compose_45s(Path(args.out))


if __name__ == "__main__":
    main()
