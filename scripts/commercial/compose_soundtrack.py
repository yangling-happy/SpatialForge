#!/usr/bin/env python3
"""Minimalist Apple-Keynote-style 20.00s percussive + warm Rhodes/marimba soundtrack (120 BPM, 48kHz stereo).

Design principles (zero cheesy EDM / zero sci-fi AI synth):
- Exact 120 BPM (0.500 s/beat, 40 beats = 20.000 s) locked to every video cut.
- Warm woody felt kick + crisp dry rimshot/finger-snap transients on beat transitions.
- Clean warm electric-piano / wooden marimba harmonic pulse (Ab major 9 / F minor 9).
- Subtle tactile air-whoosh swells right before major scene flips (2.0s, 7.0s, 11.5s, 17.5s).
- Poised warm major-9 chord resolve at 17.5s fading cleanly to true silence at 20.00s.
"""

from __future__ import annotations

import argparse
import math
import wave
from pathlib import Path

import numpy as np

SR = 48_000
DURATION_S = 20.0
BPM = 120.0
BEAT_S = 60.0 / BPM  # 0.500 s exact


def _add_mono_panned(buf: np.ndarray, start_s: float, sig: np.ndarray, gain: float = 1.0, pan: float = 0.0) -> None:
    """Mix a mono signal into stereo buffer buf (N, 2) with equal-power panning (-1..+1)."""
    i0 = round(start_s * SR)
    if i0 >= buf.shape[0] or i0 + len(sig) <= 0:
        return
    src_start = max(0, -i0)
    dst_start = max(0, i0)
    count = min(len(sig) - src_start, buf.shape[0] - dst_start)
    if count <= 0:
        return
    angle = (pan + 1.0) * math.pi * 0.25
    l_gain = math.cos(angle) * gain
    r_gain = math.sin(angle) * gain
    chunk = sig[src_start : src_start + count]
    buf[dst_start : dst_start + count, 0] += chunk * l_gain
    buf[dst_start : dst_start + count, 1] += chunk * r_gain


def felt_kick(length_s: float = 0.26) -> np.ndarray:
    """Soft, punchy studio felt-kick (clean sub pitch-drop + muted wooden attack)."""
    t = np.arange(int(SR * length_s)) / SR
    # Exponential pitch envelope 118 Hz -> 46 Hz
    freq = 46.0 + 72.0 * np.exp(-t * 36.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / SR
    body = np.sin(phase) * np.exp(-t * 14.5)
    # Soft click transient
    attack = np.sin(2.0 * np.pi * 190.0 * t) * np.exp(-t * 95.0) * 0.35
    sig = (body + attack) * (1.0 - np.exp(-t * 400.0))
    return sig


def tactile_snap(rng: np.random.Generator, brightness: float = 1.0) -> np.ndarray:
    """Dry Apple-commercial finger-snap / woodblock rim transient."""
    length_s = 0.095
    t = np.arange(int(SR * length_s)) / SR
    # Double micro-impulse for realistic organic snap character
    env1 = np.exp(-t * 85.0)
    t2 = np.maximum(0.0, t - 0.011)
    env2 = np.where(t >= 0.011, np.exp(-t2 * 70.0), 0.0)
    noise = rng.normal(0.0, 1.0, len(t))
    # Simple resonant bandpass via sine-modulated noise + woody body tone
    bp = noise * (np.sin(2.0 * np.pi * (1650.0 * brightness) * t) + 0.6 * np.sin(2.0 * np.pi * (2850.0 * brightness) * t))
    wood = np.sin(2.0 * np.pi * (820.0 * brightness) * t) * np.exp(-t * 90.0) * 0.45
    return (bp * (0.42 * env1 + 0.58 * env2) * 0.38 + wood)


def soft_shaker(rng: np.random.Generator, accent: float = 1.0) -> np.ndarray:
    """Delicate high-frequency studio shaker tick for forward momentum."""
    length_s = 0.055
    t = np.arange(int(SR * length_s)) / SR
    noise = rng.normal(0.0, 1.0, len(t))
    # First-order high-pass difference filter
    hp = np.diff(noise, prepend=0.0)
    hp = np.diff(hp, prepend=0.0)
    env = (t / 0.008) * np.exp(1.0 - t / 0.008)
    env = np.where(t < 0.008, t / 0.008, np.exp(-(t - 0.008) * 75.0))
    return hp * env * 0.09 * accent


def rhodes_marimba_note(freq_hz: float, dur_s: float = 0.85, warmth: float = 1.0) -> np.ndarray:
    """Clean warm electric-piano / wooden marimba hybrid pluck (zero harsh synth buzz)."""
    t = np.arange(int(SR * dur_s)) / SR
    attack = 1.0 - np.exp(-t * 280.0)
    decay = np.exp(-t * (2.9 if dur_s < 1.2 else 1.25))
    # Fundamental + soft 2nd + gentle bell-like 3rd harmonic that decays quickly
    h1 = np.sin(2.0 * np.pi * freq_hz * t)
    h2 = 0.24 * warmth * np.sin(2.0 * np.pi * (freq_hz * 2.0) * t) * np.exp(-t * 5.2)
    h3 = 0.09 * np.sin(2.0 * np.pi * (freq_hz * 3.0) * t) * np.exp(-t * 12.0)
    # Tiny hammer-tine ping
    tine = 0.045 * np.sin(2.0 * np.pi * (freq_hz * 7.0) * t) * np.exp(-t * 48.0)
    # Clean fade-out tail
    fade = np.ones_like(t)
    tail_n = min(len(t), int(SR * 0.06))
    fade[-tail_n:] = np.linspace(1.0, 0.0, tail_n)
    return (h1 + h2 + h3 + tine) * attack * decay * fade


def bass_pulse(freq_hz: float, dur_s: float = 0.48) -> np.ndarray:
    """Warm upright/analog sub-bass pulse."""
    t = np.arange(int(SR * dur_s)) / SR
    attack = 1.0 - np.exp(-t * 140.0)
    decay = np.exp(-t * 4.8)
    sig = np.sin(2.0 * np.pi * freq_hz * t) + 0.22 * np.sin(2.0 * np.pi * (freq_hz * 2.0) * t) * np.exp(-t * 10.0)
    return sig * attack * decay


def air_transition(rng: np.random.Generator, dur_s: float = 0.38) -> np.ndarray:
    """Subtle clean breathy transition swell before major scene flips."""
    t = np.arange(int(SR * dur_s)) / SR
    noise = rng.normal(0.0, 1.0, len(t))
    # Smooth moving-average lowpass for silky breath instead of harsh static
    kernel = np.ones(48) / 48.0
    smooth = np.convolve(noise, kernel, mode="same")
    # Bell envelope peaking right at 82% of duration
    peak = dur_s * 0.82
    env = np.where(t < peak, (t / peak) ** 2.2, np.exp(-((t - peak) / (dur_s * 0.12)) ** 2))
    return smooth * env * 0.28


def simple_stereo_reverb(buf: np.ndarray) -> np.ndarray:
    """Clean short room-ambience Schroeder-style multi-tap delay so instruments feel studio-recorded."""
    out = buf.copy()
    taps = [
        (0.029, 0.14, 0.08),
        (0.053, 0.07, 0.13),
        (0.089, 0.08, 0.05),
        (0.131, 0.04, 0.07),
    ]
    n = buf.shape[0]
    for delay_s, gl, gr in taps:
        d = round(delay_s * SR)
        if d < n:
            out[d:, 0] += buf[: n - d, 1] * gl
            out[d:, 1] += buf[: n - d, 0] * gr
    return out


def compose_soundtrack(out_wav: Path, seed: int = 20261219) -> None:
    rng = np.random.default_rng(seed)
    n_samples = int(SR * DURATION_S)
    buf = np.zeros((n_samples, 2), dtype=np.float64)

    # Musical pitches (Ab major / F minor 9 — warm, modern, confident)
    # Ab2=103.83, Bb2=116.54, C3=130.81, Db3=138.59, Eb3=155.56, F3=174.61, G3=196.00
    # Ab3=207.65, Bb3=233.08, C4=261.63, Db4=277.18, Eb4=311.13, F4=349.23, G4=392.00, Ab4=415.30, Bb4=466.16, C5=523.25
    kick = felt_kick()

    # 1. Cold open (0.0s - 2.0s): minimal tactile ticks + two soft Rhodes notes locking to the 2 title cards
    _add_mono_panned(buf, 0.00, tactile_snap(rng, 1.05), gain=0.45, pan=-0.12)
    _add_mono_panned(buf, 0.02, rhodes_marimba_note(311.13, 0.90), gain=0.28, pan=-0.15)  # Eb4
    _add_mono_panned(buf, 1.00, tactile_snap(rng, 1.15), gain=0.52, pan=0.12)
    _add_mono_panned(buf, 1.02, rhodes_marimba_note(415.30, 0.95), gain=0.32, pan=0.15)  # Ab4
    _add_mono_panned(buf, 1.62, air_transition(rng, 0.38), gain=0.85, pan=0.0)

    # 2. Main rhythmic groove (2.0s - 17.5s = beats 4..34): crisp minimalist Apple pulse
    # Chord progression every 4 beats (2.0s):
    #   2.0-5.0s: Fm9 (F, Ab, C, Eb, G)
    #   5.0-7.0s: DbMaj9 (Db, F, Ab, C, Eb)
    #   7.0-9.0s: AbMaj9 (Ab, C, Eb, G, Bb) -> Bright lift for Apple Light-Studio reveal!
    #   9.0-11.5s: Eb6/9 (Eb, G, Bb, C, F)
    #   11.5-13.5s: Fm9 -> Crisp spec card punch
    #   13.5-15.5s: DbMaj9 -> Agent Bench 3D Inspector
    #   15.5-17.5s: Eb11 -> Trajectory replay tension building to resolve
    sections = [
        (2.0, 5.0, 87.31, [207.65, 261.63, 311.13, 392.00, 415.30]),    # Fm9
        (5.0, 7.0, 69.30, [207.65, 261.63, 311.13, 349.23, 415.30]),    # DbMaj9
        (7.0, 9.0, 103.83, [261.63, 311.13, 392.00, 466.16, 523.25]),   # AbMaj9 (bright lift!)
        (9.0, 11.5, 77.78, [233.08, 261.63, 349.23, 392.00, 466.16]),   # Eb6/9
        (11.5, 13.5, 87.31, [207.65, 261.63, 311.13, 392.00, 523.25]),  # Fm9
        (13.5, 15.5, 69.30, [207.65, 261.63, 349.23, 415.30, 523.25]),  # DbMaj9
        (15.5, 17.5, 77.78, [233.08, 311.13, 349.23, 415.30, 466.16]),  # Eb11
    ]

    # Drum & percussion grid (beats 4 to 34 -> 2.0s to 17.0s)
    for beat in range(4, 35):
        t_b = beat * BEAT_S
        # Felt kick on beat 1 & 3 (syncopated "+ of 2" occasionally for human bounce)
        if beat % 2 == 0:
            _add_mono_panned(buf, t_b, kick, gain=0.62, pan=0.0)
        if beat % 4 == 1:
            _add_mono_panned(buf, t_b + 0.25, kick, gain=0.34, pan=0.0)
        # Crisp dry snap on backbeats (odd beats)
        if beat % 2 == 1:
            _add_mono_panned(buf, t_b, tactile_snap(rng, 0.98 + (beat % 3) * 0.06), gain=0.44, pan=0.14 if beat % 4 == 1 else -0.14)
        # Delicate 8th-note shaker for clean studio motion
        _add_mono_panned(buf, t_b, soft_shaker(rng, accent=1.0), gain=0.55, pan=-0.22)
        if t_b + 0.25 < 17.45:
            _add_mono_panned(buf, t_b + 0.25, soft_shaker(rng, accent=0.62), gain=0.48, pan=0.22)

    # Harmonic plucks + warm bass + chord pads per section
    for s_start, s_end, bass_hz, notes in sections:
        # Warm soft Rhodes chord stab at section entry
        for idx, f in enumerate(notes[:4]):
            pan = -0.35 + idx * 0.22
            _add_mono_panned(buf, s_start, rhodes_marimba_note(f, dur_s=1.45, warmth=1.1), gain=0.15, pan=pan)

        # Clean rhythmic bass + marimba ostinato every 0.25s (16th/8th feel)
        step = 0
        t_cur = s_start
        pattern_idx = [0, 2, 1, 3, 4, 2, 3, 1]
        while t_cur < s_end - 0.05:
            if step % 2 == 0:
                _add_mono_panned(buf, t_cur, bass_pulse(bass_hz, dur_s=0.44), gain=0.40, pan=0.0)
            note_hz = notes[pattern_idx[step % len(pattern_idx)]]
            pan = -0.28 if step % 2 == 0 else 0.28
            accent = 0.21 if step % 4 == 0 else 0.14
            _add_mono_panned(buf, t_cur, rhodes_marimba_note(note_hz, dur_s=0.42, warmth=0.95), gain=accent, pan=pan)
            step += 1
            t_cur = round(s_start + step * 0.25, 4)

    # Subtle transition air swells locked to major visual flips
    for flip_s in (7.0, 11.5, 13.5, 17.5):
        _add_mono_panned(buf, flip_s - 0.36, air_transition(rng, 0.36), gain=0.72, pan=0.0)

    # Subtle UI click accents during Trajectory Replay steps (15.5s, 16.0s, 16.5s, 17.0s)
    for t_step in (15.5, 16.0, 16.5, 17.0):
        _add_mono_panned(buf, t_step, tactile_snap(rng, 1.35), gain=0.26, pan=0.0)

    # 3. Signature Apple End Lockup (17.5s - 20.0s): clean beat stop + warm resonant AbMaj9 resolve fading to silence
    _add_mono_panned(buf, 17.50, kick, gain=0.50, pan=0.0)
    _add_mono_panned(buf, 17.50, bass_pulse(103.83, dur_s=2.1), gain=0.38, pan=0.0)
    resolve_chord = [207.65, 261.63, 311.13, 392.00, 466.16]  # Ab3, C4, Eb4, G4, Bb4
    for idx, f in enumerate(resolve_chord):
        _add_mono_panned(
            buf,
            17.50 + idx * 0.022,  # gentle harp-like micro-strum
            rhodes_marimba_note(f, dur_s=2.35, warmth=1.15),
            gain=0.18,
            pan=-0.4 + idx * 0.2,
        )

    # Studio room ambience
    buf = simple_stereo_reverb(buf)

    # Master fade-in (15ms) and smooth fade-out to true digital silence (last 0.45s)
    fade_in = int(SR * 0.015)
    fade_out = int(SR * 0.45)
    buf[:fade_in] *= np.linspace(0.0, 1.0, fade_in)[:, None]
    buf[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)[:, None]

    # Soft transparent studio limiter + target peak -1.5 dBFS (clean, punchy, never clipped)
    buf = np.tanh(buf * 1.12) / 1.12
    peak = float(np.max(np.abs(buf)))
    if peak > 1e-6:
        target_peak = 10.0 ** (-1.5 / 20.0)
        buf = buf * (target_peak / peak)

    pcm = np.clip(buf * 32767.0, -32768, 32767).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Composed 20.00s Apple-style soundtrack -> {out_wav} ({out_wav.stat().st_size // 1024} KB)")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    args = p.parse_args()
    compose_soundtrack(Path(args.out))


if __name__ == "__main__":
    main()
