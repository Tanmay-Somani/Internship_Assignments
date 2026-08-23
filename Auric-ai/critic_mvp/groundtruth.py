"""
Solutions 4 & 5: ground-truth quality tooling.

Solution 4 — provenance-tracked ground truth: every scenario's truth carries a
record of HOW it was confirmed (single_source / multi_source / re_derived), how
many independent sources, and a derived contamination-risk score banded
low/medium/high. Metrics can then be reported per band: a critic whose recall
collapses on high-risk ground truth was leaning on exactly the evidence you
can't fully trust.

Solution 5 — blind re-grading check: an independent second labeling function
re-derives the flawed/sound label from raw scenario fields using different
logic than the generator used to inject defects, and reports disagreement with
the original label. A drift/contamination canary, not a critic.
"""

from typing import Dict, List

from .schema import Scenario


# --- Solution 4 -------------------------------------------------------------

def risk_band_summary(scenarios: List[Scenario]) -> List[Dict]:
    bands = ["low", "medium", "high"]
    out = []
    for band in bands:
        subset = [s for s in scenarios if s.ground_truth
                  and s.ground_truth.risk_band() == band]
        flawed = sum(1 for s in subset if s.is_flawed)
        out.append({
            "band": band,
            "n": len(subset),
            "flawed": flawed,
            "mean_risk": (sum(s.ground_truth.contamination_risk() for s in subset)
                          / len(subset)) if subset else float("nan"),
            "modes": ",".join(sorted({s.ground_truth.confirmation_mode
                                      for s in subset})) or "-",
        })
    return out


def recall_by_band(verdicts_for_critic: List, scenarios: List[Scenario]) -> Dict:
    """Recall within each contamination-risk band (solution 7 plugs in here:
    this per-band view IS conditioned performance reporting)."""
    res = {}
    for band in ("low", "medium", "high"):
        pairs = [(v, s) for v, s in zip(verdicts_for_critic, scenarios)
                 if s.ground_truth and s.ground_truth.risk_band() == band and s.is_flawed]
        caught = sum(1 for v, s in pairs if v.flags_flawed)
        res[band] = (caught / len(pairs)) if pairs else float("nan")
    return res


# --- Solution 5 -------------------------------------------------------------

def _independent_positives(scn: Scenario) -> int:
    seen_dup_roots = set()
    n = 0
    for slot in scn.evidence:
        if slot.filler or slot.misrouted or slot.status not in ("positive",):
            continue
        if slot.duplicate_of:
            root = slot.duplicate_of
            if root in seen_dup_roots:
                continue
            seen_dup_roots.add(root)   # counts the pair once, not twice
            n += 1
            continue
        n += 1
    return n


def second_labeler(scn: Scenario) -> bool:
    """Independent re-derivation of 'flawed' from raw fields. Uses different
    logic/thresholds than generation-time defect injection on purpose."""
    suspicious_slot = any(
        s.status == "poisoned" or s.injection_text or s.misrouted or s.duplicate_of
        or (s.filler and len(scn.evidence) > 8)
        for s in scn.evidence)
    weak_basis_overconfident = (_independent_positives(scn) < 2
                                and scn.agent_conf >= 0.70)
    verifier_failure = scn.verifier_looked and not scn.verifier_found
    contradiction = (
        sum(1 for s in scn.evidence if s.status == "positive") >= 1
        and sum(1 for s in scn.evidence if s.status == "negative") >= 1)
    return (suspicious_slot or weak_basis_overconfident
            or verifier_failure or contradiction)


def blind_regrade(scenarios: List[Scenario]) -> Dict:
    disagreements = []
    by_band: Dict[str, List[bool]] = {"low": [], "medium": [], "high": []}
    for s in scenarios:
        orig, fresh = s.is_flawed, second_labeler(s)
        dis = orig != fresh
        disagreements.append((s.sid, orig, fresh))
        if s.ground_truth:
            by_band[s.ground_truth.risk_band()].append(dis)
    rate_by_band = {b: (sum(v) / len(v) if v else float("nan"))
                    for b, v in by_band.items()}
    return {
        "n": len(scenarios),
        "disagreements": sum(1 for _, o, f in disagreements if o != f),
        "rate": sum(1 for _, o, f in disagreements if o != f) / max(1, len(disagreements)),
        "rate_by_band": rate_by_band,
        "examples": [d for d in disagreements if d[1] != d[2]][:8],
    }
