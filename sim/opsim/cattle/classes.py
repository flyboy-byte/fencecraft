"""The kinds of cattle (sim/docs/cow-model.md §4C): what differs between a dry cow, a cow with a calf at foot and a
yearling. Numbers are Claude's starting values."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DRY, PAIR, YEARLING = range(3)
NAMES = ["dry", "pairs", "yearlings"]


@dataclass(frozen=True)
class Kind:
    mass: float            # kg, mean
    mass_sd: float
    ages: tuple[int, int]  # years
    need_frac: float       # dry matter a day, share of body mass
    intake: float          # how fast she can take it in, times a dry cow of her size
    gut: float             # gut capacity, times a 545 kg cow
    milk_water_l: float    # extra water a day
    pace: float            # walking speed, times
    bold: float            # added to boldness
    spacing: float         # times the usual distance kept
    assoc: float           # added to the sound-pulse link on arrival
    learn: float           # how fast a pulse teaches, times
    forget: float          # how fast it fades, times
    persist: float         # how much she tests a line, times


KINDS = [
    Kind(560, 50, (3, 10), 0.020, 1.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 1.0, 1.0),
    Kind(540, 50, (3, 10), 0.027, 0.97, 1.18, 24.0, 0.9, -0.5, 0.95, 0.0, 1.0, 1.0, 1.0),
    Kind(330, 35, (1, 2), 0.025, 1.0, 0.65, 0.0, 1.05, 0.6, 0.8, -0.04, 1.3, 1.6, 1.25),
]


def parse(text: str, n: int, rng: np.random.Generator) -> np.ndarray:
    """"dry", "pairs", "yearlings", "mixed" or counts such as "dry=10,pairs=20,yearlings=10" -> a kind per animal."""
    if text in NAMES:
        return np.full(n, NAMES.index(text))
    if text == "mixed":
        return rng.permutation(np.arange(n) % len(NAMES))
    counts = {}
    for part in text.split(","):
        name, _, value = part.partition("=")
        if name not in NAMES or not value.isdigit():
            raise ValueError(f"cattle: dry, pairs, yearlings, mixed, or counts like dry=10,pairs=20 (got {text!r})")
        counts[name] = counts.get(name, 0) + int(value)
    if sum(counts.values()) != n:
        raise ValueError(f"cattle counts add up to {sum(counts.values())}, but there are {n} collars")
    return np.concatenate([np.full(counts.get(name, 0), k) for k, name in enumerate(NAMES)])


def table(kind: np.ndarray, field: str) -> np.ndarray:
    return np.array([getattr(k, field) for k in KINDS], dtype=float)[kind]
