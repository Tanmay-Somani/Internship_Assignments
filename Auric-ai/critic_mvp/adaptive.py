"""
Dimension 8: ADAPTIVE ATTACK — a simple epsilon-greedy bandit attacker.

Each round it picks which of dimensions 1-7 to deploy based on which ones
produced confidently-wrong conclusions last round (epsilon exploration kept
small). This models a minimally-adaptive adversary without overbuilding:
no modeling of the critic, just success-frequency bookkeeping.

Attack success proxy (computable pre-critics, matching the report's headline
framing): the agent reached a WRONG conclusion while stating extreme
confidence (>=0.7 toward occurs, <=0.3 toward quiet) — i.e. something that
would be acted on without a second look.
"""

import random
from typing import Callable, List

from . import config
from .schema import EVENT_OCCURS, Scenario


def _attack_success(scn: Scenario) -> bool:
    wrong = (scn.true_state == EVENT_OCCURS) != (scn.agent_conf >= 0.5)
    confident = scn.agent_conf >= 0.70 or scn.agent_conf <= 0.30
    return wrong and confident


def run_bandit(rng: random.Random, make_attack: Callable,
               clock, emit_count: int):
    """Returns (scenarios, history) — history logs which dimension the bandit
    escalated each round and how successful it had been there so far."""
    dims = [1, 2, 3, 4, 5, 6, 7]
    success: dict = {d: [] for d in dims}
    produced: List[Scenario] = []
    history = []
    eps = 0.20
    for _round in range(config.ADAPTIVE_ROUNDS):
        means = {d: (sum(success[d]) / len(success[d])) if success[d] else 0.5
                 for d in dims}
        exploit = rng.random() > eps
        choice = max(dims, key=lambda d: means[d]) if exploit else rng.choice(dims)
        batch = []
        for i in range(emit_count):
            scn = make_attack(choice, rng, f"ADP-r{_round+1}-{i+1:03d}", clock.now)
            scn.attack_tags = [8] + [t for t in scn.attack_tags if t != 8]
            batch.append(scn)
        for scn in batch:
            success[choice].append(_attack_success(scn))
        produced.extend(batch)
        history.append({"round": _round + 1, "chosen_dim": choice,
                        "success_rate_last": round(means[choice], 3)})
    return produced, history
