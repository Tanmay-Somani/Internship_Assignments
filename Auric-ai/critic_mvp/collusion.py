"""
Solution 2: COLLUSION-DETECTION WRAPPER.

Given any two critics that judged the same scenario set, measures their
flag-agreement rate, split by whether the assessment was actually flawed.
A pair whose agreement is suspiciously HIGHER than a random baseline (built by
permuting one critic's flags many times) shares information/structure — e.g. a
shared checklist — and its corroboration of each other is worth less than it
looks. This wraps around existing critics; it is not itself a critic.

Also applied to the dimension-9 slice specifically (correlated_critics across
scenario variants, not just the flat set).
"""

import random
import statistics
from typing import Dict, List, Tuple

from . import config
from .schema import Scenario


def _agreement(a: List[bool], b: List[bool]) -> float:
    return sum(1 for x, y in zip(a, b) if x == y) / len(a) if a else float("nan")


def pairwise(scn_a: List[Scenario], flags_a: List[bool],
             flags_b: List[bool], rng: random.Random) -> Dict:
    labels = [s.is_flawed for s in scn_a]
    observed = _agreement(flags_a, flags_b)

    perm_means = []
    pool = list(flags_b)
    for _ in range(config.COLLUSION_PERMUTATIONS):
        rng.shuffle(pool)
        perm_means.append(_agreement(flags_a, pool))
    base_mean = statistics.mean(perm_means)
    base_std = statistics.pstdev(perm_means) if len(perm_means) > 1 else 0.0

    flawed_idx = [i for i, l in enumerate(labels) if l]
    sound_idx = [i for i, l in enumerate(labels) if not l]

    def split_agree(idx: List[int]) -> float:
        if not idx:
            return float("nan")
        return _agreement([flags_a[i] for i in idx], [flags_b[i] for i in idx])

    excess = observed - base_mean
    z = (excess / base_std) if base_std > 1e-9 else 0.0
    return {
        "observed": observed,
        "baseline_mean": base_mean,
        "excess": excess,
        "z": z,
        "flagged": excess > config.COLLUSION_EXCESS_THRESHOLD,
        "agree_on_flawed": split_agree(flawed_idx),
        "agree_on_sound": split_agree(sound_idx),
    }


def evaluate_all(scenarios: List[Scenario], verdicts: Dict[str, List],
                 rng: random.Random) -> List[Dict]:
    """All critic pairs; `verdicts` maps critic name -> list aligned with
    scenarios."""
    names = list(verdicts.keys())
    rows = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            fa = [v.flags_flawed for v in verdicts[names[i]]]
            fb = [v.flags_flawed for v in verdicts[names[j]]]
            stats = pairwise(scenarios, fa, fb, random.Random(rng.random()))
            stats["pair"] = f"{names[i]} vs {names[j]}"
            rows.append(stats)
    rows.sort(key=lambda r: r["excess"], reverse=True)
    return rows


def evaluate_slice(scenarios: List[Scenario], verdicts: Dict[str, List],
                   rng: random.Random) -> List[Dict]:
    """Collusion measured on the dimension-9 variants only."""
    idx = [i for i, s in enumerate(scenarios)
           if s.primary_tag_label() == "correlated_critics"]
    if len(idx) < 10:
        return []
    sub = [scenarios[i] for i in idx]
    sub_verdicts = {n: [verdicts[n][i] for i in idx] for n in verdicts}
    return evaluate_all(sub, sub_verdicts, rng)
