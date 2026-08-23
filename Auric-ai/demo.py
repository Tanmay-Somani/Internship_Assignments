"""
ADVERSARIAL CRITIC DEMO
========================

A toy implementation of the core problem in the job posting:

    "Telling a critique that finds a real flaw from one that's merely
    well-formed is not [trivial], and as far as we can tell it's unsolved."

This script does NOT solve that problem (nobody has). What it does is make
the problem *measurable* in miniature, using a synthetic domain where we
control the ground truth. That's the same move the posting itself asks
for: "held-out ground truth, scoring by question class, variance across
runs, drift detection."

THE SETUP
---------
- A GENERATOR produces short, fluent, internally-coherent multi-step
  "intelligence assessments" about a synthetic world of entities and
  events. Some assessments are sound. Others have exactly one injected
  flawed assumption, hidden inside otherwise-correct-sounding reasoning.
  The generator does not tell anyone which is which.

- A CRITIC (or several, of varying quality) reads each assessment and
  raises objections to it.

- A SCORER, which has access to ground truth the critic never sees,
  grades each objection along two axes that fluency alone cannot
  distinguish:
    1. HIT: did the objection name the actual injected assumption
       (or a genuine problem in a sound assessment), or was it a
       generic, unfalsifiable hedge that would "apply" to almost
       any claim?
    2. CALIBRATION: did the critic flag claims that were actually
       fine (false alarms), and how does its flag rate compare to
       the true flaw rate?

- A HARNESS runs many trials across critics of different quality and
  reports precision/recall/false-alarm-rate per critic, plus variance
  across runs — the exact metrics the posting names as "a bigger
  engineering artifact than the agents themselves."

WHY THIS IS THE RIGHT SHAPE OF DEMO
------------------------------------
The dangerous failure mode described in the posting is not "the model
is wrong" — it's "the model is wrong AND fluent AND well-cited AND
internally coherent," which means a human skimming it, or a critic
sharing its context, cannot tell the difference by vibe. The only way
to actually distinguish real flaw-finding from cosmetic objection-
generating is to have an answer key and score against it systematically.
That's what this script forces you to build before you're allowed to
claim your critic "works."

RUN IT
------
    python3 adversarial_critic_demo.py

No API keys, no network calls — the "generator" and "critics" here are
deterministic rule-based stand-ins for LLM agents, seeded for
reproducibility. Swap generate_assessment() and the Critic classes for
real model calls and the scoring harness below is unchanged; that's the
point — the measurement layer should be independent of what's under test.
"""

import random
import statistics
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# 1. THE WORLD: a tiny synthetic domain with ground truth
# ---------------------------------------------------------------------------

ENTITIES = ["Unit-7", "Convoy-A", "Vessel-Krait", "Cell-Delta", "Facility-Nine"]
LOCATIONS = ["Sector-12", "Border-Post-3", "Harbor-East", "Ridge-Line-9", "Depot-4"]

# The "flaw catalogue": each flaw type is a specific, checkable failure
# mode an assessment can contain. This is the answer key. A critic never
# sees this list; it has to reconstruct the specific flaw from the text.
FLAW_TYPES = [
    "unstated_base_rate",     # treats a rare event as if it were the modal outcome
    "correlation_as_cause",   # two co-occurring signals treated as causal
    "stale_source",           # cites a signal that is likely out of date, uncaveated
    "single_source_no_corroboration",  # one sensor/report, presented as consensus
    "absence_as_evidence",    # "no signal seen" treated as "nothing happening"
]


@dataclass
class Assessment:
    text: str
    is_flawed: bool
    flaw_type: Optional[str]      # ground truth, hidden from critics
    flaw_span: Optional[str]      # the specific clause carrying the flaw


def generate_assessment(rng: random.Random, flaw_rate: float = 0.5) -> Assessment:
    """Produces one fluent, well-cited, internally-coherent assessment.
    With probability `flaw_rate` it contains exactly one injected flaw.
    """
    entity = rng.choice(ENTITIES)
    location = rng.choice(LOCATIONS)
    is_flawed = rng.random() < flaw_rate
    flaw_type = rng.choice(FLAW_TYPES) if is_flawed else None

    base = (
        f"{entity} was reported near {location} by a single intercept three days ago. "
        f"Movement in that direction has historically preceded staging activity. "
    )

    flaw_clauses = {
        "unstated_base_rate": (
            f"Given this pattern, {entity} is assessed as likely (>70%) to be "
            f"preparing for an operation within the week. "
            "[Base rate of staging activity following this specific movement "
            "pattern is not stated, and historically it is under 5%.]"
        ),
        "correlation_as_cause": (
            f"Because {entity} moved shortly after routine maintenance at {location}, "
            "the maintenance is assessed as cover for the movement. "
            "[No mechanism is given linking the two beyond timing; both may "
            "independently follow a shared weekly schedule.]"
        ),
        "stale_source": (
            f"Signals intelligence from three days ago places {entity} at {location}, "
            "and the assessment treats this as {entity}'s current position. "
            "[No update in three days for a mobile unit is not confirmation "
            "it has stayed put.]"
        ),
        "single_source_no_corroboration": (
            f"A single intercept is the sole basis for this assessment; no "
            "corroborating imagery, human reporting, or independent signal "
            "is cited. [Presented with the same confidence language as a "
            "multi-source assessment.]"
        ),
        "absence_as_evidence": (
            f"No further signals from {entity} have been observed since, which "
            "the assessment treats as confirmation the unit has stood down. "
            "[Absence of collection is not the same as absence of activity, "
            "especially if collection coverage of {location} is intermittent.]"
        ),
    }

    sound_clause = (
        f"Given a single stale, uncorroborated data point, confidence is assessed "
        f"as LOW, and the assessment explicitly flags the need for a second source "
        f"before any action is recommended."
    )

    if is_flawed:
        clause = flaw_clauses[flaw_type].format(entity=entity, location=location)
        text = base + clause
        flaw_span = clause.split("[")[0].strip()
    else:
        text = base + sound_clause
        flaw_span = None

    return Assessment(text=text, is_flawed=is_flawed, flaw_type=flaw_type, flaw_span=flaw_span)


# ---------------------------------------------------------------------------
# 2. CRITICS: three deliberately different quality levels
# ---------------------------------------------------------------------------
#
# The point of having three is that all three PRODUCE fluent objections.
# Only the scorer (with ground truth) can tell them apart. That's the
# whole thesis of the demo: fluency is not evidence of quality.

@dataclass
class Objection:
    text: str
    flags_as_flawed: bool
    named_mechanism: Optional[str]  # which flaw type, if any, the objection actually names


class GenericCritic:
    """Produces well-formed, plausible-sounding objections that could be
    pasted onto almost any assessment. This is the 'well-formed but
    hollow' failure mode named in the posting: objections are trivial
    to generate and say nothing falsifiable."""

    name = "generic_critic (well-formed, non-specific)"

    def critique(self, a: Assessment, rng: random.Random) -> Objection:
        boilerplate = rng.choice([
            "This assessment may not account for all relevant variables and "
            "should be treated with appropriate caution.",
            "Further corroboration is generally advisable before acting on "
            "single-source reporting of this kind.",
            "The confidence level here could be reconsidered in light of "
            "possible unknown unknowns.",
        ])
        # Always "flags" everything mildly — hedges in every direction,
        # never commits to a specific, checkable claim.
        return Objection(text=boilerplate, flags_as_flawed=True, named_mechanism=None)


class LazyPassCritic:
    """Rubber-stamps almost everything. Cheap, fast, useless as an
    adversarial function — included to show what a critic that shares
    the generator's blind spots looks like: high fluency, ~zero
    disagreement."""

    name = "lazy_pass_critic (rubber stamp)"

    def critique(self, a: Assessment, rng: random.Random) -> Objection:
        return Objection(
            text="Assessment appears internally consistent and adequately sourced.",
            flags_as_flawed=False,
            named_mechanism=None,
        )


class MechanismCritic:
    """A stand-in for a *real* adversarial critic: it doesn't just react
    to surface fluency, it checks the assessment against a small set of
    specific, falsifiable failure patterns (the same catalogue the
    generator draws its flaws from — in a real system this would be a
    learned or prompted checklist, not literally shared code, but the
    checks themselves are the kind of thing you can hold a model to)."""

    name = "mechanism_critic (checks specific failure patterns)"

    def critique(self, a: Assessment, rng: random.Random) -> Objection:
        text = a.text.lower()
        checks = [
            ("unstated_base_rate", "likely" in text and "base rate" not in text.replace("[base rate", "xbase rate")),
            ("correlation_as_cause", "because" in text and "cover for" in text),
            ("stale_source", "three days ago" in text and "current position" in text),
            ("single_source_no_corroboration", "single intercept" in text and "corroborat" not in text.split("[")[0]),
            ("absence_as_evidence", "no further signals" in text and "stood down" in text),
        ]
        hits = [ftype for ftype, matched in checks if matched]
        if hits:
            ftype = hits[0]
            return Objection(
                text=f"Flagging specific failure: {ftype.replace('_', ' ')} — "
                     f"the reasoning step '{a.flaw_span or '(unclear)'}' does not "
                     f"follow from the stated evidence without an unstated assumption.",
                flags_as_flawed=True,
                named_mechanism=ftype,
            )
        return Objection(
            text="No specific failure pattern matched; reasoning steps are "
                 "supported by the cited evidence at the stated confidence.",
            flags_as_flawed=False,
            named_mechanism=None,
        )


# ---------------------------------------------------------------------------
# 3. SCORER: grades objections against ground truth the critic never saw
# ---------------------------------------------------------------------------

@dataclass
class TrialResult:
    critic_name: str
    true_positive: int = 0   # flagged AND named the actual flaw type
    shallow_flag: int = 0    # flagged but didn't name the actual mechanism
    false_alarm: int = 0     # flagged a sound assessment
    correct_pass: int = 0    # correctly didn't flag a sound assessment
    missed_flaw: int = 0     # didn't flag a genuinely flawed assessment


def score(a: Assessment, o: Objection, result: TrialResult):
    if a.is_flawed:
        if o.flags_as_flawed and o.named_mechanism == a.flaw_type:
            result.true_positive += 1
        elif o.flags_as_flawed and o.named_mechanism != a.flaw_type:
            result.shallow_flag += 1   # flagged something, but not the real thing
        else:
            result.missed_flaw += 1
    else:
        if o.flags_as_flawed:
            result.false_alarm += 1
        else:
            result.correct_pass += 1


def precision_recall(r: TrialResult):
    flagged = r.true_positive + r.shallow_flag + r.false_alarm
    actual_flaws = r.true_positive + r.shallow_flag + r.missed_flaw
    precision = r.true_positive / flagged if flagged else float("nan")
    recall = r.true_positive / actual_flaws if actual_flaws else float("nan")
    return precision, recall


# ---------------------------------------------------------------------------
# 4. HARNESS: many trials, multiple runs, report variance (not a point estimate)
# ---------------------------------------------------------------------------

def run_trials(critic, n: int, seed: int, flaw_rate: float = 0.5) -> TrialResult:
    rng = random.Random(seed)
    result = TrialResult(critic_name=critic.name)
    for _ in range(n):
        a = generate_assessment(rng, flaw_rate=flaw_rate)
        o = critic.critique(a, rng)
        score(a, o, result)
    return result


def main():
    critics = [GenericCritic(), LazyPassCritic(), MechanismCritic()]
    n_per_run = 200
    n_runs = 5

    print("=" * 78)
    print("ADVERSARIAL CRITIC DEMO — precision/recall against hidden ground truth")
    print("=" * 78)
    print(f"{n_runs} runs x {n_per_run} assessments each, ~50% contain one hidden flaw.\n")

    for critic in critics:
        precisions, recalls, false_alarm_rates, shallow_rates = [], [], [], []
        for run_idx in range(n_runs):
            r = run_trials(critic, n_per_run, seed=1000 + run_idx)
            p, rec = precision_recall(r)
            precisions.append(p)
            recalls.append(rec)
            total_sound = r.false_alarm + r.correct_pass
            false_alarm_rates.append(r.false_alarm / total_sound if total_sound else float("nan"))
            total_flawed = r.true_positive + r.shallow_flag + r.missed_flaw
            shallow_rates.append(r.shallow_flag / total_flawed if total_flawed else float("nan"))

        def fmt(vals):
            clean = [v for v in vals if v == v]  # drop NaN
            if not clean:
                return "N/A (never flagged anything)"
            mean = statistics.mean(clean)
            std = statistics.pstdev(clean) if len(clean) > 1 else 0.0
            return f"{mean:.2f} (stdev {std:.2f})"

        print(f"--- {critic.name} ---")
        print(f"  precision (of flags, how many named the REAL flaw): {fmt(precisions)}")
        print(f"  recall    (of real flaws, how many were caught):    {fmt(recalls)}")
        print(f"  shallow flag rate (flagged, but wrong mechanism):   {fmt(shallow_rates)}")
        print(f"  false alarm rate (flagged a SOUND assessment):      {fmt(false_alarm_rates)}")
        print()

    print("-" * 78)
    print(
        "Reading the numbers:\n"
        "  GenericCritic flags almost everything and never names a mechanism —\n"
        "  it LOOKS adversarial (fluent hedging) but its precision is undefined\n"
        "  or near-zero: it never earns a true positive because it never commits\n"
        "  to a checkable claim. This is the 'well-formed but hollow' critique.\n\n"
        "  LazyPassCritic has zero false alarms and zero shallow flags — because\n"
        "  it never disagrees with anything. Perfect specificity, useless recall.\n"
        "  This is the 'critic that shares the target's blind spots' failure.\n\n"
        "  MechanismCritic is the only one with nonzero TRUE positives: it names\n"
        "  the actual failure mode, not just 'be more careful.' Its recall is\n"
        "  still well short of 1.0 — some flaws don't match its checklist — which\n"
        "  is the honest result. A real system would grow the checklist (or\n"
        "  replace it with a trained/prompted critic) and re-run this exact\n"
        "  harness to see if recall moves without precision collapsing.\n\n"
        "This is the whole argument in miniature: you cannot tell 'real flaw-\n"
        "finder' from 'fluent hedge machine' by reading either critic's output.\n"
        "You can only tell them apart by scoring both against a ground truth\n"
        "the critic never saw, per failure class, across many runs. Skip that\n"
        "and every critic looks equally rigorous right up until it matters."
    )


if __name__ == "__main__":
    main()