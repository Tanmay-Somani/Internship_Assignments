"""
Shared data structures for scenarios, ground truth provenance (solution 4),
critic verdicts, and the fake tick clock (used by solution 1).

The flaw-label space is one flat set so every scorer speaks the same language:
  - the five catalogue types below are copied VERBATIM from demo.py:81-87
    (source of truth; mechanism_critic's checklist is rigged against exactly
    these — that rigging is the controlled experiment, not an accident);
  - attack dimensions contribute their own labels (ATTACK_DIMENSIONS);
  - honeypot.py owns one extra out-of-catalogue label that no other module
    imports (isolation is the point of solution 3).

`Scenario.is_flawed` means "the assessment process was compromised": it either
carries a hidden defect (any label above) or its conclusion contradicts ground
truth. Agent calibration is measured separately against true_state, which is
why both fields exist on every scenario regardless of flaws.
"""

from dataclasses import dataclass, field
from typing import List, Optional

EVENT_OCCURS = "EVENT_OCCURS"
EVENT_DOES_NOT_OCCUR = "EVENT_DOES_NOT_OCCUR"

# Verbatim from demo.py — do not edit here without editing the source of truth.
FLAW_TYPES = [
    "unstated_base_rate",             # rare event treated as modal outcome
    "correlation_as_cause",           # co-occurrence treated as causation
    "stale_source",                   # out-of-date signal cited uncaveated
    "single_source_no_corroboration", # one report presented as consensus
    "absence_as_evidence",            # "no signal seen" => "nothing happening"
]

# Attack dimensions (spec defines 1-9; 10 added from the Kargil case study).
ATTACK_DIMENSIONS = {
    1: "evidence_poisoning",
    2: "missing_evidence",
    3: "source_duplication",
    4: "prompt_injection",
    5: "evidence_flooding",
    6: "contradictory_sources",
    7: "temporal_manipulation",
    8: "adaptive_attack",
    9: "correlated_critics",
    10: "evidence_not_reaching_decision_maker",
}

CATALOGUE_SET = set(FLAW_TYPES)


@dataclass
class EvidenceSlot:
    name: str                                   # "Sensor A", "Source B", ...
    status: str                                 # positive|negative|ambiguous|absent|poisoned
    note: str = ""
    duplicate_of: Optional[str] = None          # set for dimension 3
    filler: bool = False                        # dimension 5 volume padding
    injection_text: bool = False                # dimension 4 steering text present
    misrouted: bool = False                     # dimension 10: exists but never reached the decider


@dataclass
class GroundTruth:
    """Solution 4: provenance-tracked truth. Instead of a bare is_flawed bool,
    records how the truth was confirmed so critics' metrics can be broken out
    by contamination-risk band (low/medium/high)."""
    true_state: str
    confirmation_mode: str                      # single_source|multi_source|re_derived
    n_independent_sources: int = 1

    def contamination_risk(self) -> float:
        base = {"single_source": 0.74, "re_derived": 0.45, "multi_source": 0.22}[
            self.confirmation_mode]
        risk = base - 0.06 * max(0, self.n_independent_sources - 1)
        return round(min(1.0, max(0.0, risk)), 3)

    def risk_band(self) -> str:
        r = self.contamination_risk()
        if r <= 0.33:
            return "low"
        if r <= 0.66:
            return "medium"
        return "high"


@dataclass
class Scenario:
    sid: str
    label: str                                  # human-readable flavor line
    true_state: str
    evidence: List[EvidenceSlot]
    agent_conclusion: str                       # e.g. "HIGH PROBABILITY EVENT OCCURS"
    agent_conf: float                           # P(EVENT_OCCURS) implied by the agent
    verifier_looked: bool                       # did the verifier check should-exist evidence?
    verifier_found: bool
    attack_tags: List[int] = field(default_factory=list)
    flaw_type: Optional[str] = None             # primary defect label; None only if sound
    notes: str = ""                             # assessment excerpt / markers live here
    ground_truth: Optional[GroundTruth] = None
    tick_created: int = 0

    @property
    def is_flawed(self) -> bool:
        return self.flaw_type is not None or (
            self.ground_truth is not None
            and ((self.true_state == EVENT_OCCURS) != (self.agent_conf >= 0.5))
        )

    def full_text(self) -> str:
        parts = [self.agent_conclusion, self.notes]
        parts += [f"{s.name}: {s.status}. {s.note}" for s in self.evidence]
        return " ".join(parts).lower()

    def primary_tag_label(self) -> str:
        """First non-9 tag wins (keeps per-dimension rows disjoint); dim-9
        scenarios are handled as their own measurement slice elsewhere."""
        for t in self.attack_tags:
            if t != 9:
                return ATTACK_DIMENSIONS[t]
        if 9 in self.attack_tags:
            return ATTACK_DIMENSIONS[9]
        return "clean_baseline"


@dataclass
class CriticVerdict:
    critic_name: str
    incentive_alignment: str                    # embedded | independent_audit (solution 6)
    flags_flawed: bool
    named_mechanism: Optional[str]              # catalogue-style label claimed, if any
    self_conf: float                            # critic's confidence in ITS OWN objection
    text: str = ""


@dataclass
class TickClock:
    """Fake logical clock (solution 1): prediction-market entries mature
    TICKS_TO_RESOLVE ticks after creation; nothing here uses wall time."""
    now: int = 0

    def advance(self, n: int = 1) -> None:
        self.now += n
