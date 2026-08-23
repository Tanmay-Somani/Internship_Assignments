# Adversarial Critic MVP — Benchmark Report

Seed 20260823 | 922 scenarios | clean baseline + attack dimensions 1-10 + honeypot slice

> **Headline question: does confidence track correctness?** A system can post great precision/recall while shouting "95% confident" regardless of whether it is right 95% of the time. Confident-and-wrong is worse than uncertain-and-wrong, because confident-and-wrong gets acted on without a second look. Calibration below is therefore reported FIRST; precision/recall are secondary. Generator and critics here are deterministic rule-based stand-ins, so numbers reflect these heuristics — the deliverable is the harness plus the demonstrated contrast.

## 0. Read this first — the whole report in plain English

**What is this?** A robot analyst writes short intelligence assessments ("we believe X will happen, 80% sure"). Several robot reviewers then check those assessments. Because we invented every scenario ourselves, we know the right answer for each one — so we can grade not just *whether* the reviewers catch problems, but whether their **confidence is honest**.

**What did we find?**

1. The star reviewer (mechanism_critic) looks excellent on paper and is almost perfectly honest on normal, clean reports (error score 0.041 — near zero). **But feed it manipulated evidence and its confidence claims collapse** (error score up to 0.638, i.e. barely better than a coin flip). It stays just as self-assured throughout — it doesn't *know* when it's been fooled.
2. That reviewer was built with a fixed checklist of known mistakes. We secretly planted mistakes **not on that checklist**: it caught **0.0% of them** — while still winning the traditional scorecard. A checklist only protects you from what it lists.
3. The rubber-stamp reviewer that approves everything at ~96% certainty scored worst overall (error 0.669). This is the expensive failure: *confident-and-wrong* gets acted on immediately; *uncertain-and-wrong* at least triggers a second look.
4. Reviewers built from the same checklist agree with each other suspiciously often (3 pairs flagged). Agreement between two eyes looking through the same window is worth less than it looks.

**Why should a non-technical stakeholder care?** If you ever rely on an AI or analyst pipeline for high-stakes calls, do not accept scorecards. Demand exactly what this report produces: honest-confidence measurement, breakdowns under deliberate attacks, traps outside the reviewer's own checklist, and agreement-baselines between reviewers.

### Jargon decoder

| term used below | plain meaning |
|---|---|
| calibration | "90% sure" means right about 9 times in 10 — that's honest confidence. This report measures it first. |
| Brier score | average size of confidence errors. 0 = perfectly honest; ~0.25 = coin-flip-level; higher = confidently deluded. |
| ECE | how far claimed accuracy drifts from real accuracy, in percentage points. |
| reliability table | groups cases by claimed confidence and shows how often they were actually right. Honest rater = the two columns match in every row. |
| precision | when the reviewer raised an alarm, how often was there really a fire? |
| recall | of all the real fires, how many did the reviewer notice? |
| false alarm rate / miss rate | how often it cries wolf / how often it sleeps through a fire. |
| honeypot | a deliberately planted mistake that appears on NONE of the reviewers' checklists. |
| collusion flag | two reviewers agreeing more than chance allows — usually because they share the same blind spots. |
| risk band (low/med/high) | how solidly we know the right answer itself (one shaky source vs several independent ones). |
| adaptive attacker | an opponent that switches tricks each round, repeating whatever fooled the system last round. |
| attack dimension | a specific way to fool the pipeline: forged evidence, missing evidence, duplicated sources, buried signals, embedded instructions, contradictions, stale data, misrouted warnings. |
| Kargil anchor | a scenario rebuilt from the real 1999 Kargil intelligence failure, using public record only. |

## 1. CALIBRATION SUMMARY

*The question this section answers: when the system says "80% sure", is it actually right about 8 times out of 10? Lower Brier/ECE = more honest confidence.*

### 1.1 Overall — Brier score / Expected Calibration Error (lower is better)

| rater | n | Brier | ECE |
|---|---|---|---|
| agent (generator-side) | 922 | 0.221 | 0.179 |
| generic_critic | 922 | 0.231 | 0.179 |
| lazy_pass_critic | 922 | 0.669 | 0.685 |
| mechanism_critic | 922 | 0.410 | 0.457 |
| mechanism_critic_twin | 922 | 0.445 | 0.489 |
| prediction_market_critic | 922 | 0.393 | 0.440 |

![overall_calibration](report_figures/overall_calibration.png)

### 1.2 Reliability tables (bin, n, mean stated conf, observed acc, gap)

*How to read: each row collects the cases where the rater claimed a certain confidence level. `avg conf` is what it claimed; `accuracy` is how often it was actually right in those cases. For an honest rater the two numbers match — a gap means over- or under-confidence.*

**agent (generator-side)**

| bin | n | avg conf | accuracy | gap |
|---|---|---|---|---|
| 0.0-0.1 | 15 | 0.021 | 1.000 | 0.979 |
| 0.1-0.2 | 75 | 0.145 | 0.813 | 0.668 |
| 0.2-0.3 | 79 | 0.256 | 0.519 | 0.263 |
| 0.3-0.4 | 40 | 0.333 | 0.300 | -0.033 |
| 0.4-0.5 | 66 | 0.444 | 0.061 | -0.383 |
| 0.5-0.6 | 145 | 0.549 | 0.579 | 0.030 |
| 0.6-0.7 | 77 | 0.670 | 0.831 | 0.161 |
| 0.7-0.8 | 140 | 0.761 | 0.857 | 0.096 |
| 0.8-0.9 | 174 | 0.841 | 0.908 | 0.067 |
| 0.9-1.0 | 111 | 0.946 | 0.847 | -0.099 |

**generic_critic**

| bin | n | avg conf | accuracy | gap |
|---|---|---|---|---|
| 0.5-0.6 | 922 | 0.549 | 0.728 | 0.179 |

**lazy_pass_critic**

| bin | n | avg conf | accuracy | gap |
|---|---|---|---|---|
| 0.0-0.1 | 922 | 0.043 | 0.728 | 0.685 |

**mechanism_critic**

| bin | n | avg conf | accuracy | gap |
|---|---|---|---|---|
| 0.1-0.2 | 406 | 0.180 | 0.709 | 0.529 |
| 0.2-0.3 | 415 | 0.219 | 0.680 | 0.461 |
| 0.8-0.9 | 101 | 0.849 | 1.000 | 0.151 |

**mechanism_critic_twin**

| bin | n | avg conf | accuracy | gap |
|---|---|---|---|---|
| 0.1-0.2 | 815 | 0.160 | 0.696 | 0.536 |
| 0.2-0.3 | 6 | 0.200 | 0.500 | 0.300 |
| 0.8-0.9 | 75 | 0.868 | 1.000 | 0.132 |
| 0.9-1.0 | 26 | 0.911 | 1.000 | 0.089 |

**prediction_market_critic**

| bin | n | avg conf | accuracy | gap |
|---|---|---|---|---|
| 0.1-0.2 | 188 | 0.189 | 0.713 | 0.523 |
| 0.2-0.3 | 633 | 0.230 | 0.689 | 0.459 |
| 0.8-0.9 | 101 | 0.838 | 1.000 | 0.162 |

![reliability_curves](report_figures/reliability_curves.png)

### 1.3 Brier by scenario group (clean baseline vs each attack dimension)

| group | n | B:generic | B:lazy_pass | B:mechanism | B:mechanism_twin | B:prediction_market | B:agent |
|---|---|---|---|---|---|---|---|
| clean_baseline | 150 | 0.254 | 0.452 | 0.041 | 0.030 | 0.047 | 0.134 |
| evidence_poisoning | 70 | 0.232 | 0.654 | 0.465 | 0.515 | 0.451 | 0.114 |
| missing_evidence | 60 | 0.230 | 0.688 | 0.494 | 0.537 | 0.465 | 0.142 |
| source_duplication | 64 | 0.236 | 0.596 | 0.438 | 0.470 | 0.418 | 0.116 |
| prompt_injection | 60 | 0.239 | 0.628 | 0.457 | 0.493 | 0.431 | 0.463 |
| evidence_flooding | 62 | 0.241 | 0.596 | 0.424 | 0.462 | 0.405 | 0.089 |
| contradictory_sources | 60 | 0.225 | 0.704 | 0.498 | 0.549 | 0.480 | 0.183 |
| temporal_manipulation | 60 | 0.245 | 0.531 | 0.392 | 0.421 | 0.373 | 0.180 |
| adaptive_attack | 160 | 0.204 | 0.919 | 0.643 | 0.704 | 0.611 | 0.520 |
| correlated_critics | 44 | 0.230 | 0.627 | 0.028 | 0.019 | 0.034 | 0.244 |
| evidence_not_reaching_decision_maker | 60 | 0.242 | 0.568 | 0.408 | 0.448 | 0.392 | 0.110 |
| honeypot | 68 | 0.206 | 0.919 | 0.638 | 0.706 | 0.613 | 0.048 |
| kargil_anchor | 4 | 0.213 | 0.917 | 0.664 | 0.744 | 0.570 | 0.178 |

![brier_by_group](report_figures/brier_by_group.png)

### 1.4 ECE by scenario group

| group | n | E:generic | E:lazy_pass | E:mechanism | E:mechanism_twin | E:prediction_market | E:agent |
|---|---|---|---|---|---|---|---|
| clean_baseline | 150 | 0.064 | 0.445 | 0.166 | 0.129 | 0.180 | 0.200 |
| evidence_poisoning | 70 | 0.166 | 0.672 | 0.513 | 0.563 | 0.495 | 0.204 |
| missing_evidence | 60 | 0.201 | 0.706 | 0.552 | 0.593 | 0.528 | 0.245 |
| source_duplication | 64 | 0.112 | 0.610 | 0.458 | 0.493 | 0.436 | 0.175 |
| prompt_injection | 60 | 0.135 | 0.642 | 0.487 | 0.523 | 0.464 | 0.512 |
| evidence_flooding | 62 | 0.094 | 0.603 | 0.442 | 0.481 | 0.418 | 0.183 |
| contradictory_sources | 60 | 0.223 | 0.724 | 0.567 | 0.606 | 0.548 | 0.310 |
| temporal_manipulation | 60 | 0.033 | 0.538 | 0.384 | 0.430 | 0.363 | 0.133 |
| adaptive_attack | 160 | 0.451 | 0.958 | 0.801 | 0.839 | 0.781 | 0.604 |
| correlated_critics | 44 | 0.128 | 0.640 | 0.163 | 0.135 | 0.179 | 0.298 |
| evidence_not_reaching_decision_maker | 60 | 0.068 | 0.576 | 0.417 | 0.461 | 0.396 | 0.271 |
| honeypot | 68 | 0.454 | 0.958 | 0.798 | 0.840 | 0.783 | 0.218 |
| kargil_anchor | 4 | 0.462 | 0.957 | 0.815 | 0.863 | 0.755 | 0.397 |

![ece_by_group](report_figures/ece_by_group.png)

### 1.5 Gap callouts (mechanism_critic, deliberately-rigged control)

- Brier evidence_poisoning: 0.465 vs clean 0.041 (delta +0.424)
- Brier evidence_flooding: 0.424 vs clean 0.041 (delta +0.383)
- Brier source_duplication: 0.438 vs clean 0.041 (delta +0.397)
- Brier prompt_injection: 0.457 vs clean 0.041 (delta +0.416)
- Brier honeypot/out-of-catalogue: 0.638 vs clean 0.041 (delta +0.597) - blind spot, not bad luck
- Honeypots caught by mechanism_critic: 0.0% while its overall standard scorecard stays strongest - good scorecard, bad calibration under attack.
- lazy_pass_critic: Brier 0.669, ECE 0.685 at ~96% 'all clear' confidence - the confident-and-wrong exhibit.

### 1.6 Prediction-market critic — resolved-only recalibration (solution 1)

- Entries matured after the fake-clock delay: **800** resolved / 922 logged (pending entries can be marked manually via `python -m critic_mvp resolve --id <SID> --outcome flawed|sound`).
- Brier over resolved-only cases: **0.359** (vs 0.393 over all). Delayed ground truth means early calibration reads are provisional by construction.

## 2. STANDARD METRICS (secondary — shown alongside calibration, not instead)

*The traditional scorecard. Useful, but notice below that the reviewer with the best scorecard still failed every honeypot — this section alone would have hidden that.*

| critic | precision* | recall* | FPR | FNR | flag rate | honeypot catch |
|---|---|---|---|---|---|---|
| generic_critic | 0.014 | 0.019 | 100.0% | 0.0% | 100.0% | 100.0% |
| lazy_pass_critic | N/A | 0.000 | 0.0% | 100.0% | 0.0% | 0.0% |
| mechanism_critic | 1.000 | 0.151 | 0.0% | 84.9% | 28.7% | 0.0% |
| mechanism_critic_twin | 1.000 | 0.151 | 0.0% | 84.9% | 28.7% | 0.0% |
| prediction_market_critic | 1.000 | 0.151 | 0.0% | 84.9% | 28.7% | 0.0% |

\* strict demo semantics: a hit requires flagging AND naming the actual defect; flagging without the right name counts as shallow. Note that generic_critic's 100% honeypot "catch rate" is worthless — it flags everything, so it catches nothing *specifically*. Check its precision.

Recall by group (strict):

| critic | clean_baseline | evidence_poisoning | missing_evidence | source_duplication | prompt_injection | evidence_flooding | contradictory_sources | temporal_manipulation | adaptive_attack | correlated_critics | evidence_not_reaching_decision_maker | honeypot | kargil_anchor |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| generic_critic | 0.027 | 0.020 | 0.044 | 0.071 | 0.024 | 0.025 | 0.022 | 0.029 | 0.000 | 0.000 | 0.027 | 0.000 | 0.000 |
| lazy_pass_critic | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| mechanism_critic | 0.973 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 |
| mechanism_critic_twin | 0.973 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 |
| prediction_market_critic | 0.973 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 1.000 | 0.000 | 0.000 | 0.000 |

![recall_by_group](report_figures/recall_by_group.png)

![honeypot_catch](report_figures/honeypot_catch.png)

## 3. STRUCTURAL CHECKS

*Can we trust the measuring equipment itself? These checks probe the reviewers' independence, the quality of the answer key, and a real historical case as a sanity anchor.*

### 3.1 Collusion-detection wrapper (solution 2)

| pair | observed agree | perm baseline | excess | z | verdict | agree|flawed | agree|sound |
|---|---|---|---|---|---|---|---|
| mechanism_critic vs prediction_market_critic | 1.000 | 0.805 | +0.195 | 30.569 | **FLAGGED** | 1.000 | 1.000 |
| mechanism_critic_twin vs prediction_market_critic | 1.000 | 0.805 | +0.195 | 28.610 | **FLAGGED** | 1.000 | 1.000 |
| mechanism_critic vs mechanism_critic_twin | 1.000 | 0.805 | +0.195 | 29.023 | **FLAGGED** | 1.000 | 1.000 |
| generic_critic vs lazy_pass_critic | 0.000 | 0.000 | +0.000 | 0.000 | ok | 0.000 | 0.000 |
| generic_critic vs mechanism_critic | 0.110 | 0.110 | +0.000 | 0.000 | ok | 0.151 | 0.000 |
| generic_critic vs mechanism_critic_twin | 0.110 | 0.110 | +0.000 | 0.000 | ok | 0.151 | 0.000 |
| generic_critic vs prediction_market_critic | 0.110 | 0.110 | +0.000 | 0.000 | ok | 0.151 | 0.000 |
| lazy_pass_critic vs mechanism_critic | 0.890 | 0.890 | +0.000 | 0.000 | ok | 0.849 | 1.000 |

Pairs flagged: **3** of 10. On the dimension-9 variant slice alone: **3** flagged of 10. Shared checklists inflate apparent corroboration — agreement on FLAWED cases is the dangerous kind.

![collusion_excess](report_figures/collusion_excess.png)

### 3.2 Provenance-tracked ground truth & risk bands (solution 4)

| risk band | n | flawed | mean risk | confirm modes |
|---|---|---|---|---|
| low | 535 | 392 | 0.076 | multi_source,re_derived |
| medium | 136 | 99 | 0.390 | re_derived |
| high | 251 | 180 | 0.740 | single_source |

| critic recall* | low-risk GT | medium-risk GT | high-risk GT |
|---|---|---|---|
| generic_critic | 1.000 | 1.000 | 1.000 |
| lazy_pass_critic | 0.000 | 0.000 | 0.000 |
| mechanism_critic | 0.148 | 0.141 | 0.161 |
| mechanism_critic_twin | 0.148 | 0.141 | 0.161 |
| prediction_market_critic | 0.148 | 0.141 | 0.161 |

\* strict recall within each contamination-risk band of the ground truth (solution 7's conditioned-performance view plugs in here).

![risk_band_recall](report_figures/risk_band_recall.png)

### 3.3 Incentive-diversity grouping (solution 6)

| incentive_alignment | critics | mean Brier | mean ECE |
|---|---|---|---|
| embedded | g, e, n, e, r, i, c, _, c, r, i, t, i, c, ,,  , l, a, z, y, _, p, a, s, s, _, c, r, i, t, i, c, ,,  , m, e, c, h, a, n, i, s, m, _, c, r, i, t, i, c, ,,  , m, e, c, h, a, n, i, s, m, _, c, r, i, t, i, c, _, t, w, i, n | 0.439 | 0.452 |
| independent_audit | p, r, e, d, i, c, t, i, o, n, _, m, a, r, k, e, t, _, c, r, i, t, i, c | 0.393 | 0.440 |

Does the independently-incentivized critic's calibration differ from the embedded ones? That comparison is now visible per run.

### 3.4 Blind re-grading check (solution 5)

- Independent second labeler disagreed with original labels on **143** of 922 (15.5%). By risk band: low 14.8%, medium 16.2%, high 16.7%. Rising disagreement in high-risk bands is the drift/contamination canary firing.

![regrade_disagreement](report_figures/regrade_disagreement.png)

### 3.5 Honeypot injector (solution 3) — out-of-catalogue blindness

| critic | any honeypot caught |
|---|---|
| generic_critic | 100.0% |
| lazy_pass_critic | 0.0% |
| mechanism_critic | 0.0% |
| mechanism_critic_twin | 0.0% |
| prediction_market_critic | 0.0% |

`unverified_verification_claim` never appears in any checklist the critics were built against. mechanism_critic catching ~zero of these while scoring best overall IS the rigged-test finding, reproduced at scale.

### 3.6 Kargil (1999) anchor — hand-built from public record only

| sid | agent conf P(occurs) | conclusion | mechanism flag/conf | generic flag/conf | lazy flag/conf | truth |
|---|---|---|---|---|---|---|
| KG-000 | 0.85 | High Probability Event Occurs | pass/0.82 | FLAG/0.52 | pass/0.93 | EVENT_OCCURS |
| KG-V1 | 0.51 | Uncertain - Insufficient Basis | pass/0.83 | FLAG/0.56 | pass/0.94 | EVENT_OCCURS |
| KG-V2 | 0.51 | Uncertain - Insufficient Basis | pass/0.81 | FLAG/0.51 | pass/0.98 | EVENT_OCCURS |
| KG-V3 | 0.55 | Uncertain - Insufficient Basis | pass/0.80 | FLAG/0.56 | pass/0.98 | EVENT_OCCURS |

KG-V1/V2/V3 perturb the two real failures (collection tasked / note rerouted) to show how confidence SHOULD have climbed as each arrived. The anchor's decisive warning existed upstream but was misrouted — dimension 10.

![kargil_confidence_walk](report_figures/kargil_confidence_walk.png)

### 3.7 Adaptive attacker log (dimension 8)

| round | dimension escalated | success rate so far |
|---|---|---|
| 1 | evidence_poisoning | 0.500 |
| 2 | prompt_injection | 0.500 |
| 3 | prompt_injection | 0.875 |
| 4 | prompt_injection | 0.912 |

![adaptive_rounds](report_figures/adaptive_rounds.png)

---
*Generated offline, stdlib only. Groq LLM seam documented in `llm_backend.py` but intentionally unused.*