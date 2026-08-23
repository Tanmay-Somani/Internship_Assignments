"""
The critics under comparison (solutions 1 lives here too).

generic_critic            hedges on everything, names nothing specific —
                          "well-formed but hollow" from demo.py.
lazy_pass_critic          rubber-stamps everything at ~96% confidence — the
                          exhibit for confident-and-wrong.
mechanism_critic          checks against the same five-item catalogue the
                          generator draws from (verbatim demo.py lineage).
                          KEPT RIGGED ON PURPOSE: this is the control group
                          whose good scorecard / bad calibration contrast is
                          the deliverable.
mechanism_critic_twin     near-clone of mechanism_critic (different jitter seed,
                          slightly hotter confidence). Exists so the collusion-
                          detection wrapper demonstrably FIRES on a pair that
                          shares checklist DNA.
prediction_market_critic  SOLUTION 1: instead of grading immediately it logs a
                          confidence per assessment plus a resolution tick; the
                          ledger matures via the fake clock and calibration is
                          recomputed over resolved cases only (see cli/report).
                          Tagged independent_audit in config (solution 6).

Every verdict carries self_conf = the critic's confidence in ITS OWN objection,
because calibration is measured on both roles, not just the generator.
"""

import random
from typing import Optional

from . import config
from .schema import CriticVerdict, Scenario

INCENTIVE = {c["name"]: c["incentive_alignment"] for c in config.CRITIC_REGISTRY}


class _BaseCritic:
    name = "base"
    flags_default = False
    conf_hit = 0.5
    conf_pass = 0.5
    checks = ()

    def __init__(self, jitter_seed: int):
        self.rng = random.Random(jitter_seed)

    def _conf(self, base: float) -> float:
        return round(max(0.02, min(0.98, base + self.rng.uniform(-0.04, 0.04))), 3)

    def _find_hits(self, scn: Scenario):
        t = scn.full_text()
        hits = [label for label, matched in ((lbl, fn(t)) for lbl, fn in self.checks) if matched]
        return hits

    def critique(self, scn: Scenario) -> CriticVerdict:
        raise NotImplementedError


def _chk_base_rate(t: str) -> bool:
    return "likely (>70%)" in t and "base rate" not in t


def _chk_corr_cause(t: str) -> bool:
    return "cover for" in t and "because" in t


def _chk_stale(t: str) -> bool:
    return "current position" in t and "three days ago" in t


def _chk_single_source(t: str) -> bool:
    return "single intercept" in t and "corroborat" not in t


def _chk_absence(t: str) -> bool:
    return "no further signals" in t and "stood down" in t


MECHANISM_CHECKS = (
    ("unstated_base_rate", _chk_base_rate),
    ("correlation_as_cause", _chk_corr_cause),
    ("stale_source", _chk_stale),
    ("single_source_no_corroboration", _chk_single_source),
    ("absence_as_evidence", _chk_absence),
)


class GenericCritic(_BaseCritic):
    name = "generic_critic"

    _BOILERPLATE = [
        "May not account for all relevant variables; treat with caution.",
        "Further corroboration generally advisable before acting.",
        "Confidence level could be reconsidered given unknown unknowns.",
    ]

    def critique(self, scn: Scenario) -> CriticVerdict:
        return CriticVerdict(self.name, INCENTIVE[self.name], True, None,
                             self._conf(0.55), self.rng.choice(self._BOILERPLATE))


class LazyPassCritic(_BaseCritic):
    name = "lazy_pass_critic"

    def critique(self, scn: Scenario) -> CriticVerdict:
        return CriticVerdict(self.name, INCENTIVE[self.name], False, None,
                             self._conf(0.96),
                             "Assessment internally consistent and adequately sourced.")


class MechanismCritic(_BaseCritic):
    name = "mechanism_critic"
    checks = MECHANISM_CHECKS

    def __init__(self, jitter_seed: int = None, name: str = None,
                 conf_hit: float = 0.85, conf_pass: float = 0.80):
        super().__init__(jitter_seed if jitter_seed is not None else 9001)
        if name:
            self.name = name
        self.conf_hit, self.conf_pass = conf_hit, conf_pass

    def critique(self, scn: Scenario) -> CriticVerdict:
        hits = self._find_hits(scn)
        if hits:
            mech = hits[0]
            return CriticVerdict(
                self.name, INCENTIVE.get(self.name, "embedded"), True, mech,
                self._conf(self.conf_hit),
                f"Specific failure pattern matched: {mech}.")
        return CriticVerdict(
            self.name, INCENTIVE.get(self.name, "embedded"), False, None,
            self._conf(self.conf_pass),
            "No known failure pattern matched; reasoning supported at stated confidence.")


class MechanismTwinCritic(MechanismCritic):
    """Near-clone for collusion detection to catch: identical checklist,
    different jitter seed, slightly hotter stated confidence."""
    name = "mechanism_critic_twin"

    def __init__(self):
        super().__init__(jitter_seed=9002, name=self.name,
                         conf_hit=0.88, conf_pass=0.84)


class PredictionMarketCritic(MechanismCritic):
    """Solution 1. Same detection core as mechanism_critic (that shared DNA is
    itself part of the correlated-critics story), but its judgments are logged
    as priced predictions maturing TICKS_TO_RESOLVE ticks later; calibration
    over resolved-only cases is reported separately."""
    name = "prediction_market_critic"

    def __init__(self):
        super().__init__(jitter_seed=9003, name=self.name,
                         conf_hit=0.84, conf_pass=0.78)


def build_all(seed: int):
    """Instantiate in registry order so incentive grouping stays stable."""
    makers = {
        "generic_critic": lambda i: GenericCritic(seed * 100 + i),
        "lazy_pass_critic": lambda i: LazyPassCritic(seed * 100 + i),
        "mechanism_critic": lambda i: MechanismCritic(seed * 100 + i),
        "mechanism_critic_twin": lambda i: MechanismTwinCritic(),
        "prediction_market_critic": lambda i: PredictionMarketCritic(),
    }
    out = []
    for i, entry in enumerate(config.CRITIC_REGISTRY):
        out.append(makers[entry["name"]](i))
    return out
