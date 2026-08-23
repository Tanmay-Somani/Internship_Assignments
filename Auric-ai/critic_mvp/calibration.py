"""
Hand-rolled calibration + standard metrics (no sklearn/numpy — nothing here is
a black box).

Calibration is THE headline: Brier score, Expected Calibration Error, and
reliability-curve rows (mean stated confidence vs observed accuracy per bin).
Standard precision/recall family is implemented with the SAME semantics as
demo.py: a "true positive" requires flagging AND naming the actual defect;
flagging without naming counts as a shallow flag, not a hit.
"""

import math
from typing import List, Sequence, Tuple


def brier(pairs: Sequence[Tuple[float, int]]) -> float:
    if not pairs:
        return float("nan")
    return sum((p - y) ** 2 for p, y in pairs) / len(pairs)


def ece(pairs: Sequence[Tuple[float, int]], n_bins: int = 10) -> float:
    """Weighted average absolute gap between mean stated confidence and
    observed accuracy across equal-width confidence bins."""
    if not pairs:
        return float("nan")
    total = len(pairs)
    err = 0.0
    for lo, hi, bucket in _bin_rows(pairs, n_bins):
        if not bucket:
            continue
        avg_conf = sum(p for p, _ in bucket) / len(bucket)
        acc = sum(y for _, y in bucket) / len(bucket)
        err += (len(bucket) / total) * abs(avg_conf - acc)
    return err


def _bin_rows(pairs, n_bins):
    edges = [i / n_bins for i in range(n_bins + 1)]
    buckets = [[] for _ in range(n_bins)]
    for p, y in pairs:
        idx = min(n_bins - 1, max(0, int(p * n_bins)))
        buckets[idx].append((p, y))
    return [(edges[i], edges[i + 1], b) for i, b in enumerate(buckets)]


def reliability_table(pairs: Sequence[Tuple[float, int]], n_bins: int = 10):
    """Rows of (bin, count, mean predicted confidence, observed frequency,
    gap) — the data behind a reliability diagram; rendered as text tables."""
    rows = []
    for lo, hi, bucket in _bin_rows(pairs, n_bins):
        if not bucket:
            rows.append((lo, hi, 0, None, None, None))
            continue
        avg_conf = sum(p for p, _ in bucket) / len(bucket)
        acc = sum(y for _, y in bucket) / len(bucket)
        rows.append((lo, hi, len(bucket), avg_conf, acc, acc - avg_conf))
    return rows


# --- demo-semantics confusion counts ----------------------------------------

def strict_counts(verdicts, scenarios):
    tp = shallow = false_alarm = correct_pass = missed = named_hit = 0
    for v, s in zip(verdicts, scenarios):
        if s.is_flawed:
            if v.flags_flawed and v.named_mechanism == s.flaw_type:
                tp += 1               # flagged AND named the real defect (demo TP)
            elif v.flags_flawed:
                shallow += 1          # flagged, wrong or unnamed mechanism
            else:
                missed += 1
        else:
            if v.flags_flawed:
                false_alarm += 1
            else:
                correct_pass += 1
    return {"tp": tp, "shallow": shallow, "false_alarm": false_alarm,
            "correct_pass": correct_pass, "missed": missed}


def rates(c: dict) -> dict:
    flagged = c["tp"] + c["shallow"] + c["false_alarm"]
    flawed = c["tp"] + c["shallow"] + c["missed"]
    sound = c["false_alarm"] + c["correct_pass"]

    def div(a, b):
        return a / b if b else float("nan")

    return {
        "precision_strict": div(c["tp"], flagged),
        "recall_strict": div(c["tp"], flawed),
        "fpr": div(c["false_alarm"], sound),
        "fnr": div(c["missed"], flawed),
        "flag_rate": div(flagged, flagged + c["correct_pass"]),
    }


def binary_flags(verdicts) -> List[bool]:
    return [v.flags_flawed for v in verdicts]


def cal_pairs_from_flags(flags: Sequence[bool], labels: Sequence[bool],
                         confs: Sequence[float]) -> List[Tuple[float, int]]:
    """Critic self-calibration pairs: stated P(flawed) vs actual."""
    return [(p, int(y)) for p, y in zip(confs, labels)]


def agent_pairs(scenarios) -> List[Tuple[float, int]]:
    """Agent calibration pairs: stated P(EVENT_OCCURS) vs truth."""
    from .schema import EVENT_OCCURS
    return [(s.agent_conf, int(s.true_state == EVENT_OCCURS)) for s in scenarios]
