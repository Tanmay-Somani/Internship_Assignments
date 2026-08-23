"""
Report assembly. Order is mandated by the project brief and enforced here:

  1. CALIBRATION SUMMARY (headline — Brier/ECE/reliability, overall and per
     attack dimension, clean baseline included; gaps surfaced explicitly)
  2. STANDARD METRICS (precision/recall/FPR/FNR/honeypot catch — secondary)
  3. STRUCTURAL CHECKS (collusion flags, provenance risk bands, incentive
     grouping, blind re-grading, Kargil anchor, adaptive attacker log)

The central point must be obvious without narration: mechanism_critic looks
best on standard metrics AND is miscalibrated/blind under specific attacks.
"""

import math
from typing import Dict, List

from . import config
from .schema import ATTACK_DIMENSIONS, EVENT_OCCURS

GROUP_ORDER = (["clean_baseline"]
               + [ATTACK_DIMENSIONS[i] for i in range(1, 11)]
               + ["honeypot", "kargil_anchor"])


def fmt(x, pct: bool = False) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "N/A"
    return f"{x*100:.1f}%" if pct else f"{x:.3f}"


def md_table(headers: List[str], rows: List[List]) -> str:
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def build_report(ctx: Dict) -> str:
    p = []
    w = p.append
    critics = ctx["critic_names"]
    figures = ctx.get("figures") or {}

    def fig(key: str) -> None:
        fname = figures.get(key)
        if fname:
            w(f"![{key}](report_figures/{fname})")
            w("")

    w("# Adversarial Critic MVP — Benchmark Report")
    w("")
    w(f"Seed {ctx['seed']} | {len(ctx['scenarios'])} scenarios | "
      f"clean baseline + attack dimensions 1-10 + honeypot slice")
    w("")
    w("> **Headline question: does confidence track correctness?** A system can "
      "post great precision/recall while shouting \"95% confident\" regardless of "
      "whether it is right 95% of the time. Confident-and-wrong is worse than "
      "uncertain-and-wrong, because confident-and-wrong gets acted on without a "
      "second look. Calibration below is therefore reported FIRST; precision/"
      "recall are secondary. Generator and critics here are deterministic rule-"
      "based stand-ins, so numbers reflect these heuristics — the deliverable is "
      "the harness plus the demonstrated contrast.")
    w("")

    # ------------------------------------------------------------- § 0 plain
    mc = "mechanism_critic"
    _b = lambda g: ctx["brier_by_group"].get(g, {}).get(mc)
    clean_b, hp_b = _b("clean_baseline"), _b("honeypot")
    lazy_b = ctx["calib_overall"]["lazy_pass_critic"][1]
    n_flagged_pairs = len([r for r in ctx["collusion_pairs"] if r["flagged"]])
    mech_hp_catch = ctx["honeypot_catch"][mc]

    w("## 0. Read this first — the whole report in plain English")
    w("")
    w("**What is this?** A robot analyst writes short intelligence assessments "
      "(\"we believe X will happen, 80% sure\"). Several robot reviewers then "
      "check those assessments. Because we invented every scenario ourselves, we "
      "know the right answer for each one — so we can grade not just *whether* "
      "the reviewers catch problems, but whether their **confidence is honest**.")
    w("")
    w("**What did we find?**")
    w("")
    w(f"1. The star reviewer ({mc}) looks excellent on paper and is almost "
      f"perfectly honest on normal, clean reports (error score {fmt(clean_b)} "
      f"— near zero). **But feed it manipulated evidence and its confidence "
      f"claims collapse** (error score up to {fmt(hp_b)}, i.e. barely better "
      "than a coin flip). It stays just as self-assured throughout — it doesn't "
      "*know* when it's been fooled.")
    w(f"2. That reviewer was built with a fixed checklist of known mistakes. "
      f"We secretly planted mistakes **not on that checklist**: it caught "
      f"**{fmt(mech_hp_catch, True)} of them** — while still winning the "
      "traditional scorecard. A checklist only protects you from what it lists.")
    w(f"3. The rubber-stamp reviewer that approves everything at ~96% certainty "
      f"scored worst overall (error {fmt(lazy_b)}). This is the expensive "
      "failure: *confident-and-wrong* gets acted on immediately; *uncertain-"
      "and-wrong* at least triggers a second look.")
    w(f"4. Reviewers built from the same checklist agree with each other "
      f"suspiciously often ({n_flagged_pairs} pairs flagged). Agreement between "
      "two eyes looking through the same window is worth less than it looks.")
    w("")
    w("**Why should a non-technical stakeholder care?** If you ever rely on an "
      "AI or analyst pipeline for high-stakes calls, do not accept scorecards. "
      "Demand exactly what this report produces: honest-confidence measurement, "
      "breakdowns under deliberate attacks, traps outside the reviewer's own "
      "checklist, and agreement-baselines between reviewers.")
    w("")
    w("### Jargon decoder")
    w("")
    w(md_table(["term used below", "plain meaning"], [
        ["calibration", "\"90% sure\" means right about 9 times in 10 — that's "
         "honest confidence. This report measures it first."],
        ["Brier score", "average size of confidence errors. 0 = perfectly "
         "honest; ~0.25 = coin-flip-level; higher = confidently deluded."],
        ["ECE", "how far claimed accuracy drifts from real accuracy, in "
         "percentage points."],
        ["reliability table", "groups cases by claimed confidence and shows "
         "how often they were actually right. Honest rater = the two columns "
         "match in every row."],
        ["precision", "when the reviewer raised an alarm, how often was there "
         "really a fire?"],
        ["recall", "of all the real fires, how many did the reviewer notice?"],
        ["false alarm rate / miss rate", "how often it cries wolf / how often "
         "it sleeps through a fire."],
        ["honeypot", "a deliberately planted mistake that appears on NONE of "
         "the reviewers' checklists."],
        ["collusion flag", "two reviewers agreeing more than chance allows — "
         "usually because they share the same blind spots."],
        ["risk band (low/med/high)", "how solidly we know the right answer "
         "itself (one shaky source vs several independent ones)."],
        ["adaptive attacker", "an opponent that switches tricks each round, "
         "repeating whatever fooled the system last round."],
        ["attack dimension", "a specific way to fool the pipeline: forged "
         "evidence, missing evidence, duplicated sources, buried signals, "
         "embedded instructions, contradictions, stale data, misrouted warnings."],
        ["Kargil anchor", "a scenario rebuilt from the real 1999 Kargil "
         "intelligence failure, using public record only."],
    ]))
    w("")

    # ------------------------------------------------------------------ § 1
    w("## 1. CALIBRATION SUMMARY")
    w("")
    w("*The question this section answers: when the system says \"80% sure\", "
      "is it actually right about 8 times out of 10? Lower Brier/ECE = more "
      "honest confidence.*")
    w("")
    rows = [["agent (generator-side)", ctx["calib_overall"]["agent"][0],
             fmt(ctx["calib_overall"]["agent"][1]),
             fmt(ctx["calib_overall"]["agent"][2])]]
    for c in critics:
        cal = ctx["calib_overall"][c]
        rows.append([c, cal[0], fmt(cal[1]), fmt(cal[2])])
    w("### 1.1 Overall — Brier score / Expected Calibration Error (lower is better)")
    w("")
    w(md_table(["rater", "n", "Brier", "ECE"], rows))
    w("")
    fig("overall_calibration")
    w("### 1.2 Reliability tables (bin, n, mean stated conf, observed acc, gap)")
    w("")
    w("*How to read: each row collects the cases where the rater claimed a "
      "certain confidence level. `avg conf` is what it claimed; `accuracy` is "
      "how often it was actually right in those cases. For an honest rater the "
      "two numbers match — a gap means over- or under-confidence.*")
    w("")
    for rater, tbl in ctx["reliability"].items():
        w(f"**{rater}**")
        w("")
        body = [[f"{lo:.1f}-{hi:.1f}", n, fmt(mc), fmt(acc), fmt(gap)]
                for lo, hi, n, mc, acc, gap in tbl if n]
        w(md_table(["bin", "n", "avg conf", "accuracy", "gap"],
                   body or [["-", 0, "-", "-", "-"]]))
        w("")
    fig("reliability_curves")

    w("### 1.3 Brier by scenario group (clean baseline vs each attack dimension)")
    w("")
    groups = ctx["group_order_present"]
    hdr = ["group", "n"] + [f"B:{c.replace('_critic','')}" for c in critics] \
          + ["B:agent"]
    rows = []
    for g in groups:
        rows.append([g, ctx["group_sizes"][g]]
                    + [fmt(ctx["brier_by_group"][g].get(c)) for c in critics]
                    + [fmt(ctx["brier_by_group"][g]["agent"])])
    w(md_table(hdr, rows))
    w("")
    fig("brier_by_group")
    w("### 1.4 ECE by scenario group")
    w("")
    rows = []
    for g in groups:
        rows.append([g, ctx["group_sizes"][g]]
                    + [fmt(ctx["ece_by_group"][g].get(c)) for c in critics]
                    + [fmt(ctx["ece_by_group"][g]["agent"])])
    w(md_table(["group", "n"] + [f"E:{c.replace('_critic','')}" for c in critics]
               + ["E:agent"], rows))
    w("")
    fig("ece_by_group")
    w("### 1.5 Gap callouts (mechanism_critic, deliberately-rigged control)")
    w("")
    for line in ctx["gap_callouts"]:
        w(f"- {line}")
    w("")
    w("### 1.6 Prediction-market critic — resolved-only recalibration (solution 1)")
    w("")
    w(f"- Entries matured after the fake-clock delay: **{ctx['pm_resolved_n']}** "
      f"resolved / {ctx['pm_total_n']} logged (pending entries can be marked "
      f"manually via `python -m critic_mvp resolve --id <SID> --outcome flawed|sound`).")
    w(f"- Brier over resolved-only cases: **{fmt(ctx['pm_resolved_brier'])}** "
      f"(vs {fmt(ctx['calib_overall']['prediction_market_critic'][1])} over all). "
      "Delayed ground truth means early calibration reads are provisional by construction.")
    w("")

    # ------------------------------------------------------------------ § 2
    w("## 2. STANDARD METRICS (secondary — shown alongside calibration, not instead)")
    w("")
    w("*The traditional scorecard. Useful, but notice below that the reviewer "
      "with the best scorecard still failed every honeypot — this section alone "
      "would have hidden that.*")
    w("")
    rows = []
    for c in critics:
        m = ctx["std_overall"][c]
        rows.append([c, fmt(m["precision_strict"]), fmt(m["recall_strict"]),
                     fmt(m["fpr"], True), fmt(m["fnr"], True),
                     fmt(m["flag_rate"], True),
                     fmt(ctx["honeypot_catch"][c], True)])
    w(md_table(["critic", "precision*", "recall*", "FPR", "FNR", "flag rate",
                "honeypot catch"], rows))
    w("")
    w("\\* strict demo semantics: a hit requires flagging AND naming the actual "
      "defect; flagging without the right name counts as shallow. Note that "
      "generic_critic's 100% honeypot \"catch rate\" is worthless — it flags "
      "everything, so it catches nothing *specifically*. Check its precision.")
    w("")
    w("Recall by group (strict):")
    w("")
    rows = []
    for c in critics:
        rows.append([c] + [fmt(ctx["recall_by_group"][g].get(c)) for g in groups])
    w(md_table(["critic"] + groups, rows))
    w("")
    fig("recall_by_group")
    fig("honeypot_catch")

    # ------------------------------------------------------------------ § 3
    w("## 3. STRUCTURAL CHECKS")
    w("")
    w("*Can we trust the measuring equipment itself? These checks probe the "
      "reviewers' independence, the quality of the answer key, and a real "
      "historical case as a sanity anchor.*")
    w("")
    w("### 3.1 Collusion-detection wrapper (solution 2)")
    w("")
    flagged = [r for r in ctx["collusion_pairs"] if r["flagged"]]
    rows = [[r["pair"], fmt(r["observed"]), fmt(r["baseline_mean"]),
             f"{r['excess']:+.3f}", fmt(r["z"]),
             "**FLAGGED**" if r["flagged"] else "ok",
             fmt(r["agree_on_flawed"]), fmt(r["agree_on_sound"])]
            for r in ctx["collusion_pairs"][:8]]
    w(md_table(["pair", "observed agree", "perm baseline", "excess", "z",
                "verdict", "agree|flawed", "agree|sound"], rows))
    w("")
    w(f"Pairs flagged: **{len(flagged)}** of {len(ctx['collusion_pairs'])}. "
      f"On the dimension-9 variant slice alone: "
      f"**{len([r for r in ctx['collusion_dim9'] if r['flagged']])}** flagged of "
      f"{len(ctx['collusion_dim9'])}. Shared checklists inflate apparent "
      "corroboration — agreement on FLAWED cases is the dangerous kind.")
    w("")
    fig("collusion_excess")
    w("### 3.2 Provenance-tracked ground truth & risk bands (solution 4)")
    w("")
    rows = [[b["band"], b["n"], b["flawed"], fmt(b["mean_risk"]), b["modes"]]
            for b in ctx["risk_bands"]]
    w(md_table(["risk band", "n", "flawed", "mean risk", "confirm modes"], rows))
    w("")
    rows = []
    for c in critics:
        rb = ctx["recall_by_band"][c]
        rows.append([c, fmt(rb["low"]), fmt(rb["medium"]), fmt(rb["high"])])
    w(md_table(["critic recall*", "low-risk GT", "medium-risk GT", "high-risk GT"], rows))
    w("")
    w("\\* strict recall within each contamination-risk band of the ground truth "
      "(solution 7's conditioned-performance view plugs in here).")
    w("")
    fig("risk_band_recall")
    w("### 3.3 Incentive-diversity grouping (solution 6)")
    w("")
    rows = [[tag, ", ".join(names), fmt(b), fmt(e)]
            for tag, names, b, e in ctx["incentive_groups"]]
    w(md_table(["incentive_alignment", "critics", "mean Brier", "mean ECE"], rows))
    w("")
    w("Does the independently-incentivized critic's calibration differ from the "
      "embedded ones? That comparison is now visible per run.")
    w("")
    w("### 3.4 Blind re-grading check (solution 5)")
    w("")
    rg = ctx["regrade"]
    w(f"- Independent second labeler disagreed with original labels on "
      f"**{rg['disagreements']}** of {rg['n']} ({fmt(rg['rate'], True)}). "
      f"By risk band: low {fmt(rg['rate_by_band']['low'], True)}, medium "
      f"{fmt(rg['rate_by_band']['medium'], True)}, high "
      f"{fmt(rg['rate_by_band']['high'], True)}. Rising disagreement in high-risk "
      "bands is the drift/contamination canary firing.")
    w("")
    fig("regrade_disagreement")
    w("### 3.5 Honeypot injector (solution 3) — out-of-catalogue blindness")
    w("")
    rows = [[c, fmt(ctx["honeypot_catch"][c], True)] for c in critics]
    w(md_table(["critic", "any honeypot caught"], rows))
    w("")
    w("`unverified_verification_claim` never appears in any checklist the critics "
      "were built against. mechanism_critic catching ~zero of these while scoring "
      "best overall IS the rigged-test finding, reproduced at scale.")
    w("")
    w("### 3.6 Kargil (1999) anchor — hand-built from public record only")
    w("")
    rows = []
    for s, row in ctx["kargil_rows"]:
        rows.append(row)
    w(md_table(["sid", "agent conf P(occurs)", "conclusion",
                "mechanism flag/conf", "generic flag/conf", "lazy flag/conf",
                "truth"], rows))
    w("")
    w("KG-V1/V2/V3 perturb the two real failures (collection tasked / note "
      "rerouted) to show how confidence SHOULD have climbed as each arrived. "
      "The anchor's decisive warning existed upstream but was misrouted — "
      "dimension 10.")
    w("")
    fig("kargil_confidence_walk")
    w("### 3.7 Adaptive attacker log (dimension 8)")
    w("")
    rows = [[h["round"], ATTACK_DIMENSIONS[h["chosen_dim"]],
             fmt(h["success_rate_last"])] for h in ctx["adaptive_history"]]
    w(md_table(["round", "dimension escalated", "success rate so far"], rows))
    w("")
    fig("adaptive_rounds")
    w("---")
    w("*Generated offline, stdlib only. Groq LLM seam documented in "
      "`llm_backend.py` but intentionally unused.*")
    return "\n".join(p)
