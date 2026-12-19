#!/usr/bin/env python3
"""Minimalist Apple × OpenAI 50.00s editorial film soundtrack (120 BPM, 48kHz stereo).

Aesthetic: Warm felt piano + understated studio percussion (soft felt kick, dry snap,
brushed shaker) — calm, human, confident, zero cheesy EDM / zero sci-fi AI synth.
Locked strictly to 120 BPM (0.500 s/beat = 100 beats = 50.000 s exact).
"""

from __future__ import annotations

import argparse
import math
import wave
from pathlib import Path

import numpy as np

SR = 48_000
DURATION_S = 50.0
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
    t = np.arange(int(SR * dur_s)) / SR
    attack = 1.0 - np.exp(-t * 165.0)
    decay = np.exp(-t * (1.35 if dur_s >= 1.5 else 2.4))
    h1 = np.sin(2.0 * np.pi * freq_hz * t)
    h2 = 0.28 * softness * np.sin(2.0 * np.pi * (freq_hz * 2.0) * t) * np.exp(-t * 3.8)
    h3 = 0.10 * softness * np.sin(2.0 * np.pi * (freq_hz * 3.0) * t) * np.exp(-t * 7.5)
    h4 = 0.03 * np.sin(2.0 * np.pi * (freq_hz * 4.0) * t) * np.exp(-t * 14.0)
    felt = 0.035 * np.sin(2.0 * np.pi * 135.0 * t) * np.exp(-t * 70.0)
    fade = np.ones_like(t)
    tail = min(len(t), int(SR * 0.08))
    fade[-tail:] = np.linspace(1.0, 0.0, tail)
    return (h1 + h2 + h3 + h4 + felt) * attack * decay * fade


def marimba_pluck(freq_hz: float, dur_s: float = 0.42) -> np.ndarray:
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
    n = rng.standard_normal(len(t))
    n = np.diff(n, prepend=0.0)
    tone = np.sin(2.0 * np.pi * (1750.0 * pitch) * t) * np.exp(-t * 55.0)
    return (0.48 * n * np.exp(-t * 48.0) + 0.34 * tone) * (1.0 - np.exp(-t * 900.0))


def brush_tick(rng: np.random.Generator, accent: float = 1.0) -> np.ndarray:
    t = np.arange(int(SR * 0.042)) / SR
    n = rng.standard_normal(len(t))
    n = np.diff(np.diff(n, prepend=0.0), prepend=0.0)
    return n * np.exp(-t * 88.0) * (0.040 * accent)


def sub_bass(freq_hz: float, dur_s: float = 0.55) -> np.ndarray:
    t = np.arange(int(SR * dur_s)) / SR
    sig = np.sin(2.0 * np.pi * freq_hz * t) + 0.14 * np.sin(2.0 * np.pi * (freq_hz * 2.0) * t)
    env = (1.0 - np.exp(-t * 75.0)) * np.exp(-t * 2.5)
    return sig * env


def soft_swell(rng: np.random.Generator, dur_s: float = 0.42) -> np.ndarray:
    t = np.arange(int(SR * dur_s)) / SR
    n = rng.standard_normal(len(t))
    kernel = np.ones(48) / 48.0
    smooth = np.convolve(n, kernel, mode="same")
    smooth = np.diff(smooth, prepend=0.0)
    env = (t / dur_s) ** 2.6 * np.exp(-np.maximum(0.0, t - dur_s * 0.88) * 30.0)
    return smooth * env * 2.8


def studio_room(buf: np.ndarray) -> np.ndarray:
    out = buf.copy()
    taps = [(0.029, 0.14), (0.053, 0.10), (0.089, 0.065), (0.137, 0.040)]
    for delay_s, g in taps:
        d = int(delay_s * SR)
        if d < buf.shape[0]:
            out[d:, 0] += buf[:-d, 1] * g
            out[d:, 1] += buf[:-d, 0] * g
    return out


def compose_50s(out_wav: Path) -> None:
    rng = np.random.default_rng(20261219)
    buf = np.zeros((int(SR * DURATION_S), 2), dtype=np.float64)
    kick = felt_kick()

    # BEAT 1 (0.0 - 5.0s): Quiet felt-piano intro (0.0-2.5s cold open -> 2.5-5.0s daylight pivot)
    intro_notes = [
        (0.05, 311.13, 2.2, -0.22, 0.28),
        (0.65, 392.00, 1.9, 0.18, 0.24),
        (1.25, 415.30, 2.0, -0.10, 0.26),
        (2.50, 261.63, 2.3, -0.25, 0.30),  # Synced to Daylight Flip!
        (2.52, 466.16, 2.3, 0.25, 0.26),
        (3.30, 523.25, 1.7, 0.08, 0.25),
        (4.10, 415.30, 1.1, -0.15, 0.22),
    ]
    for ts, hz, dur, pan, g in intro_notes:
        _mix(buf, ts, felt_piano(hz, dur_s=dur), gain=g, pan=pan)
    _mix(buf, 2.50, dry_snap(rng, 1.05), gain=0.28, pan=0.0)
    _mix(buf, 4.58, soft_swell(rng, 0.42), gain=0.80, pan=0.0)

    # BEATS 2-6 (5.0s - 45.5s): Warm editorial propulsion locked to exact scene cuts
    chapters = [
        # Beat 2: Floating Phone PiP -> Fullscreen 3D (5.0 - 18.5s, 4.5s per store!)
        (5.0, 9.5, 87.31, [207.65, 261.63, 311.13, 392.00, 415.30], 0.92),
        (9.5, 14.0, 69.30, [207.65, 261.63, 311.13, 349.23, 415.30], 0.96),
        (14.0, 18.5, 103.83, [261.63, 311.13, 392.00, 466.16, 523.25], 1.00),
        # Beat 3: Live Moving Web App (18.5 - 27.5s, 4.5s x 2)
        (18.5, 23.0, 69.30, [207.65, 261.63, 349.23, 415.30, 523.25], 1.00),
        (23.0, 27.5, 77.78, [233.08, 311.13, 349.23, 415.30, 466.16], 1.02),
        # Beat 4: Dual Live-Motion Mobile Showcase (27.5 - 35.5s, 8.0s!)
        (27.5, 31.5, 103.83, [261.63, 311.13, 392.00, 466.16, 523.25], 1.04),
        (31.5, 35.5, 69.30, [261.63, 311.13, 349.23, 415.30, 622.25], 1.03),
        # Beat 5: GitHub Open Source (35.5 - 40.5s, 5.0s) — calm editorial glide
        (35.5, 40.5, 77.78, [233.08, 261.63, 349.23, 392.00, 466.16], 0.80),
        # Beat 6: Agent Bench Live 3D Replay (40.5 - 45.5s, 5.0s)
        (40.5, 43.0, 87.31, [207.65, 261.63, 311.13, 392.00, 415.30], 0.96),
        (43.0, 45.5, 77.78, [233.08, 311.13, 349.23, 415.30, 466.16], 0.98),
    ]

    # Percussion grid: beats 10..90 (5.0s to 45.0s)
    for beat in range(10, 91):
        tb = beat * BEAT_S
        e = 0.72 if 35.5 <= tb < 40.5 else 1.0
        rel_b = beat - 10
        if rel_b % 2 == 0:
            _mix(buf, tb, kick, gain=0.58 * e, pan=0.0)
        if rel_b % 4 == 1 and e > 0.8:
            _mix(buf, tb + 0.25, kick, gain=0.30 * e, pan=0.0)
        if rel_b % 2 == 1:
            _mix(
                buf,
                tb,
                dry_snap(rng, 0.97 + (rel_b % 3) * 0.05),
                gain=0.40 * e,
                pan=0.14 if rel_b % 4 == 1 else -0.14,
            )
        _mix(buf, tb, brush_tick(rng, 1.0), gain=0.52 * e, pan=-0.22)
        if tb + 0.25 < 45.45:
            _mix(buf, tb + 0.25, brush_tick(rng, 0.58), gain=0.45 * e, pan=0.22)

    pat = [0, 2, 1, 3, 4, 2, 3, 1]
    for s0, s1, bass_hz, chord, energy in chapters:
        for idx, hz in enumerate(chord[:4]):
            _mix(buf, s0 + idx * 0.012, felt_piano(hz, dur_s=2.0), gain=0.14 * energy, pan=-0.36 + idx * 0.24)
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

    for flip in (9.5, 14.0, 18.5, 23.0, 27.5, 35.5, 40.5, 45.5):
        _mix(buf, flip - 0.38, soft_swell(rng, 0.38), gain=0.66, pan=0.0)

    for ui_t in (19.5, 23.0, 31.0, 31.5, 41.5, 42.5, 43.5, 44.5):
        _mix(buf, ui_t, dry_snap(rng, 1.32), gain=0.22, pan=0.0)

    # BEAT 7 (45.5 - 50.0s): Quiet Apple × OpenAI resolve
    _mix(buf, 45.5, kick, gain=0.46, pan=0.0)
    _mix(buf, 45.5, sub_bass(103.83, dur_s=3.6), gain=0.36, pan=0.0)
    for idx, hz in enumerate([207.65, 261.63, 311.13, 392.00, 466.16]):
        _mix(buf, 45.5 + idx * 0.028, felt_piano(hz, dur_s=3.8), gain=0.17, pan=-0.4 + idx * 0.2)
    _mix(buf, 46.80, felt_piano(523.25, dur_s=2.6), gain=0.15, pan=-0.12)
    _mix(buf, 46.84, felt_piano(830.61, dur_s=2.6, softness=0.7), gain=0.10, pan=0.16)

    buf = studio_room(buf)

    fi = int(SR * 0.020)
    fo = int(SR * 0.75)
    buf[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    buf[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None]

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
    print(f"Composed 50.00s Apple/OpenAI soundtrack -> {out_wav} ({out_wav.stat().st_size // 1024} KB)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    compose_50s(Path(args.out))


if __name__ == "__main__":
    main()
