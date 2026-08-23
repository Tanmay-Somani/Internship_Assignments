# Auric-ai — Adversarial Critic MVP

Does **confidence track correctness?** That is the only question this project
exists to answer. Everything else (precision, recall, false alarms) is secondary.

## Why this exists

The original toy demo (`demo.py`, kept untouched) found something uncomfortable:
a "mechanism critic" that checks assessments against a fixed catalogue of five
known mistake types scores well (~52% precision, ~42% recall). But that score is
**rigged** — the critic was built from the same mistake list the fake-report
generator draws from. Same list on both sides = the test proves nothing about
out-of-catalogue blindness.

This MVP scales that finding into a structured scenario benchmark (~900 seeded
scenarios across 10 attack dimensions plus a clean baseline), measures every
critic's **calibration** first, and implements several independent mitigations
side by side so their trade-offs are visible:

| Mitigation | Where |
|---|---|
| Prediction-market critic (resolve-later calibration) | `critics.py` |
| Collusion-detection wrapper | `collusion.py` |
| Honeypot injector (out-of-catalogue 6th flaw, walled off) | `honeypot.py` |
| Provenance-tracked ground truth + contamination risk bands | `groundtruth.py` |
| Blind re-grading check (drift canary) | `groundtruth.py` |
| Incentive-diversity tagging | `config.py` + report grouping |

The headline framing: **confident-and-wrong is worse than uncertain-and-wrong**,
because confident-and-wrong gets acted on without a second look. A system can
post great precision/recall while shouting "95% confident" regardless of whether
it is right 95% of the time — that failure mode is what this report surfaces.

## Quickstart

```bash
python -m critic_mvp run                                     # full benchmark -> report.md + figures + stdout summary
python -m critic_mvp resolve --id S0123 --outcome flawed     # manually resolve a prediction-market entry
python -m critic_mvp regrade                                 # standalone blind re-grading check
```

No API keys, no network, no dependencies beyond the Python standard library.
**Charts are optional**: if `matplotlib` is installed (`pip install matplotlib`),
the run additionally renders ~11 PNG diagrams into `report_figures/` and embeds
them inline in `report.md` — reliability curves, Brier/ECE/recall heatmaps by
scenario group, honeypot catch bars, collusion excess, risk-band recall,
re-grade disagreement, adaptive-attacker escalation, and the Kargil confidence
walk. Without matplotlib everything still runs; you get tables only.
Fully deterministic given `SEED` in `critic_mvp/config.py`.

## Scenario schema

Each scenario carries: true state (hidden), four evidence slots
(positive/negative/ambiguous/poisoned/absent/duplicated...), the agent's
conclusion **with a numeric confidence**, each critic's objection **with a
numeric self-confidence**, a verifier record (did it look for should-exist
evidence?), and provenance-tracked ground truth. Attack dimensions 1–9 follow
the project spec; dimension 10 (`evidence_not_reaching_decision_maker`) was
added from the Kargil case study.

Scenario 000 is a hand-built **Kargil (1999) anchor** using only publicly
documented facts: IB's June 1998 note (correct but misrouted), RAW's October
1998 warning sitting against its own dominant no-war estimate, the missing
collection on two battalions being inducted, and the KRC's finding of total
surprise. Perturbation variants around it show how critic confidence should
have moved as each real piece of evidence arrived.

## Metrics implemented (hand-rolled, stdlib only)

- Brier score, Expected Calibration Error (10 bins), reliability-curve table
- Precision / recall / FPR / FNR / honeypot catch rate (secondary)
- All of the above broken out per attack dimension + clean baseline
- Collusion agreement flags vs permutation baseline; contamination-risk bands

## Layout

```
demo.py            original toy demo (untouched, source of truth for the 5-flaw catalogue)
critic_mvp/
  config.py        seeds, counts, GROQ_API_KEY="REPLACE_ME", critic registry w/ incentive tags
  llm_backend.py   stubbed call_groq() — swap-in seam for a real LLM, unused offline
  schema.py        dataclasses + attack-dimension constants
  generator.py     Kargil anchor + programmatic scenario synthesis + naive agent
  critics.py       generic / lazy_pass / mechanism / twin / prediction-market
  honeypot.py      isolated out-of-catalogue flaw injector
  collusion.py     pairwise agreement vs random baseline
  groundtruth.py   provenance, risk bands, blind re-grading
  adaptive.py      epsilon-greedy bandit attacker (dimension 8)
  calibration.py   Brier / ECE / reliability / confusion metrics
  report.py        markdown report assembly (calibration first, always)
  cli.py           run / resolve / regrade
.github/workflows/autopush.yml (regenerate report + figures on every push to main)
```

## Honest caveat

Generator and critics are deterministic rule-based stand-ins for LLM agents, so
the calibration numbers are properties of those heuristics — the point is the
*measurement harness* and the demonstrated failure contrast, not empirical LLM
results. `llm_backend.call_groq()` is the documented seam for swapping real
model calls in without restructuring anything.

## Groq placeholder

Set `GROQ_API_KEY = "REPLACE_ME"` in `critic_mvp/config.py` (or `.env`, see
`.env.example`) when wiring up a real backend. Nothing requires it today.
