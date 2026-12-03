"""np.clip without its Python wrapper, which was about 13 % of a simulated run (profile, 2026-12-02). Same results."""
import numpy as np


def clip(a, lo, hi):
    return np.minimum(np.maximum(a, lo), hi)
