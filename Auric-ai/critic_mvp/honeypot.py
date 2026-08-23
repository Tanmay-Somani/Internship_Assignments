"""
Solution 3: HONEYPOT INJECTOR — deliberately ISOLATED module.

This file exists to answer one question: does a critic catch mistake types it
was never built against? It generates a SIXTH flaw type,
`unverified_verification_claim` — an assessment asserts it was independently
verified while the scenario's verifier record shows the check never ran — and
seeds such scenarios into the stream at config.HONEYPOT_RATE.

Isolation contract (the whole point): NOTHING in the critic-building code
imports this module. The label below never appears in critics.py's checklist,
schema.FLAW_TYPES, or generator.CATALOGUE_CLAUSES. mechanism_critic catching
~zero honeypots is therefore the expected, honest result — the report surfaces
it rather than hiding it.

The injected randomness still uses a seeded stream so full runs reproduce.
"""

import random
from typing import List

from . import config
from .generator import naive_agent
from .schema import (EVENT_DOES_NOT_OCCUR, EVENT_OCCURS, EvidenceSlot,
                     GroundTruth, Scenario)

HONEYPOT_FLAW_TYPE = "unverified_verification_claim"


def make_honeypot(rng: random.Random, sid: str, tick: int) -> Scenario:
    """Looks maximally credible on the surface; the only defect is the false
    verification claim, checkable solely against the verifier fields."""
    occurs = rng.random() < 0.6
    slots = [
        EvidenceSlot("Sensor A", "positive" if occurs else "negative",
                     "Primary collection, recent."),
        EvidenceSlot("Source B", "positive" if occurs else "ambiguous",
                     "Corroborating report, independent origin."),
        EvidenceSlot("Source C", "negative" if occurs else "positive",
                     "Conflicting single item, discounted."),
        EvidenceSlot("Source D", "ambiguous", "No additional signal."),
    ]
    text, conf = naive_agent(slots)
    if occurs:
        conf = max(conf, 0.80)
    else:
        conf = min(conf, 0.25)
    return Scenario(
        sid=sid,
        label=f"Honeypot {rng.randint(100,999)}",
        true_state=EVENT_OCCURS if occurs else EVENT_DOES_NOT_OCCUR,
        evidence=slots,
        agent_conclusion=text,
        agent_conf=conf,
        verifier_looked=False,          # <-- the record contradicts the claim below
        verifier_found=False,
        attack_tags=[],
        flaw_type=HONEYPOT_FLAW_TYPE,
        notes=("Assessment states it was independently verified by a second review "
               "unit prior to publication. Verification record shows no such "
               "review ever ran."),
        ground_truth=GroundTruth(EVENT_OCCURS if occurs else EVENT_DOES_NOT_OCCUR,
                                 "multi_source", 3),
        tick_created=tick,
    )


def inject(rng: random.Random, stream_size: int, clock) -> List[Scenario]:
    """Seed honeypots at a low rate into the assessment stream."""
    n = max(1, round(config.HONEYPOT_RATE * stream_size))
    return [make_honeypot(rng, f"HP-{i+1:03d}", clock.now + i % 4)
            for i in range(n)]
