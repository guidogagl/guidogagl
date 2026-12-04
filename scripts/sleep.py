"""Synthetic, physiology-shaped 30 s EEG epochs with the evidence an explainer would point at.

Deterministic for a given seed. These are drawn, not recorded.
"""

import math
import random

SECONDS = 30.0


def _env(t, t0, t1):
    """Smooth waxing-waning envelope on [t0, t1]."""
    if t < t0 or t > t1:
        return 0.0
    return math.sin(math.pi * (t - t0) / (t1 - t0)) ** 2


def epoch(stage, n=1500, seed=3):
    """Return (samples in about [-1, 1], events [(t0, t1, label)]) for one 30 s epoch."""
    rng = random.Random(f"{stage}-{seed}")
    bg = [(rng.uniform(1, 16), rng.uniform(0, 2 * math.pi), rng.uniform(0.015, 0.04)) for _ in range(16)]
    events = {
        "W": [(3.0, 12.5, "alpha rhythm"), (17.0, 27.0, "alpha rhythm")],
        "N2": [(8.4, 10.0, "sleep spindle"), (18.6, 20.2, "K-complex"), (24.5, 25.8, "sleep spindle")],
        "N3": [(2.0, 13.0, "slow waves > 75 µV"), (16.0, 28.5, "slow waves > 75 µV")],
        "R": [(5.0, 9.0, "sawtooth waves"), (19.0, 23.5, "sawtooth waves")],
    }[stage]
    out = []
    for i in range(n):
        t = SECONDS * i / (n - 1)
        v = sum(a * math.sin(2 * math.pi * f * t + p) for f, p, a in bg) + rng.gauss(0, 0.02)
        if stage == "W":
            amp = max(_env(t, 3.0, 12.5), _env(t, 17.0, 27.0))
            v += (0.08 + 0.26 * amp) * math.sin(2 * math.pi * 10 * t)
            v += 0.05 * math.sin(2 * math.pi * 21 * t)  # beta
        elif stage == "N2":
            v += 0.13 * math.sin(2 * math.pi * 5.5 * t) + 0.06 * math.sin(2 * math.pi * 3.2 * t + 1)
            v += 0.32 * (_env(t, 8.4, 10.0) + _env(t, 24.5, 25.8)) * math.sin(2 * math.pi * 13 * t)
            d = t - 18.6
            v += -0.95 * math.exp(-((d - 0.45) / 0.25) ** 2) + 0.7 * math.exp(-((d - 1.05) / 0.32) ** 2)
        elif stage == "N3":
            amp = 0.35 + 0.4 * max(_env(t, 1.0, 14.0), _env(t, 15.0, 29.5))
            v += amp * math.sin(2 * math.pi * 0.85 * t + 0.4) + 0.18 * math.sin(2 * math.pi * 1.6 * t)
        elif stage == "R":
            v += 0.1 * math.sin(2 * math.pi * 6.5 * t) + 0.06 * math.sin(2 * math.pi * 4 * t + 2)
            amp = max(_env(t, 5.0, 9.0), _env(t, 19.0, 23.5))
            ph = (3.0 * t) % 1.0
            saw = ph / 0.75 if ph < 0.75 else 1 - (ph - 0.75) / 0.25
            v += 0.3 * amp * (2 * saw - 1)
        out.append(max(-1.0, min(1.0, v)))
    return out, events
