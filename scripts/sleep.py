"""Synthetic, physiology-shaped sleep data. Deterministic for a given seed. Not real recordings."""

import math
import random

DEPTH = {"W": 0, "R": 1, "N1": 2, "N2": 3, "N3": 4}  # hypnogram row, top to bottom


def hypnogram(seed=7, hours=8.0):
    """Segments (stage, minutes) for one night: ~90 min cycles, N3 early, REM growing."""
    rng = random.Random(seed)
    segs = [("W", 12), ("N1", 6)]
    n_cycles = 5
    for c in range(n_cycles):
        frac = c / (n_cycles - 1)
        n3 = max(0.0, 32 * (1 - frac) ** 1.6 + rng.uniform(-3, 3))
        rem = 8 + 22 * frac + rng.uniform(-3, 3)
        segs += [("N2", 14 + rng.uniform(-4, 6))]
        if n3 > 4:
            segs += [("N3", n3), ("N2", 6 + rng.uniform(0, 6))]
        if c > 0 and rng.random() < 0.5:
            segs += [("W", rng.uniform(1, 3)), ("N1", rng.uniform(2, 4))]
        segs += [("N2", 8 + rng.uniform(0, 8)), ("R", rem)]
        if c < n_cycles - 1:
            segs += [("N1", rng.uniform(2, 5))]
    total = sum(m for _, m in segs)
    scale = hours * 60 / (total + 8)
    segs = [(s, m * scale) for s, m in segs] + [("W", 8 * scale)]
    return segs


def _burst(t, t0, dur):
    """Waxing-waning envelope (spindle shape) centred at t0."""
    if abs(t - t0) > dur / 2:
        return 0.0
    return math.cos(math.pi * (t - t0) / dur) ** 2


def eeg(stage, n=600, seconds=6.0, seed=0):
    """n samples of a synthetic EEG excerpt for a stage, amplitude roughly in [-1, 1]."""
    rng = random.Random(f"{stage}-{seed}")
    # 1/f-like background: a few slow random sines.
    bg = [(rng.uniform(0.5, 30), rng.uniform(0, 2 * math.pi), rng.uniform(0.02, 0.06) / (1 + i))
          for i in range(14)]
    spindle_t = rng.uniform(1.0, seconds - 1.0)
    kc_t = rng.uniform(0.8, seconds - 1.5)
    out = []
    for i in range(n):
        t = seconds * i / (n - 1)
        v = sum(a * math.sin(2 * math.pi * f * t + p) for f, p, a in bg)
        v += rng.gauss(0, 0.03)
        if stage == "W":  # alpha, 10 Hz, modulated
            v += 0.32 * (0.6 + 0.4 * math.sin(2 * math.pi * 0.4 * t)) * math.sin(2 * math.pi * 10 * t)
        elif stage == "N1":  # low-amplitude theta
            v += 0.22 * math.sin(2 * math.pi * 6 * t) + 0.1 * math.sin(2 * math.pi * 4.5 * t + 1)
        elif stage == "N2":  # theta + one spindle + one K-complex
            v += 0.16 * math.sin(2 * math.pi * 5.5 * t)
            v += 0.42 * _burst(t, spindle_t, 1.0) * math.sin(2 * math.pi * 13 * t)
            d = t - kc_t
            v += -1.0 * math.exp(-((d - 0.15) / 0.12) ** 2) + 0.75 * math.exp(-((d - 0.5) / 0.2) ** 2)
        elif stage == "N3":  # high-amplitude delta
            v += 0.75 * math.sin(2 * math.pi * 0.9 * t + 0.3) + 0.3 * math.sin(2 * math.pi * 1.7 * t)
        elif stage == "R":  # sawtooth waves, mixed frequency
            ph = (3.0 * t) % 1.0
            saw = (ph / 0.8) if ph < 0.8 else (1 - (ph - 0.8) / 0.2)
            v += 0.28 * (2 * saw - 1) * (0.5 + 0.5 * math.sin(2 * math.pi * 0.5 * t))
            v += 0.1 * math.sin(2 * math.pi * 7 * t)
        out.append(v)
    # One fixed scale for all stages, so N3 stays visibly larger than wake.
    return [max(-1.0, min(1.0, x / 1.25)) for x in out]
