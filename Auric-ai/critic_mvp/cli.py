"""
CLI entry points.

  python -m critic_mvp run [--seed N] [--out report.md] [--smoke]
  python -m critic_mvp resolve --id S0123 --outcome flawed|sound
  python -m critic_mvp regrade  [--seed N]

`run` executes the whole benchmark offline: builds the scenario set (Kargil
anchor + clean pool + attack dimensions + adaptive rounds), seeds honeypots,
runs every critic, logs and partially resolves the prediction-market ledger
against the fake clock, computes calibration-first metrics, and writes the
markdown report. `resolve` is solution 1's manual after-the-fact marking.
`regrade` runs solution 5 standalone.
"""

import argparse
import json
import os
import random
import sys

from . import charts, config, collusion, groundtruth, report as rpt
from .calibration import (agent_pairs, brier, ece, rates, reliability_table,
                          strict_counts)
from .critics import build_all
from .generator import build_stream
from .honeypot import HONEYPOT_FLAW_TYPE, inject

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
LEDGER_PATH = os.path.join(DATA_DIR, "prediction_market_ledger.jsonl")


def _group_key(scn):
    if scn.sid.startswith("KG"):
        return "kargil_anchor"
    if scn.flaw_type == HONEYPOT_FLAW_TYPE:
        return "honeypot"
    return scn.primary_tag_label()


def _p_flawed(verdict):
    """A critic's stated P(assessment is flawed). When it FLAGS, self_conf is
    confidence in the objection; when it PASSES, self_conf is confidence in
    the pass, i.e. P(sound) — invert so calibration is measured on one scale."""
    return verdict.self_conf if verdict.flags_flawed else round(1.0 - verdict.self_conf, 3)


def _grouped(scenarios):
    buckets = {g: [] for g in rpt.GROUP_ORDER}
    for s in scenarios:
        buckets.setdefault(_group_key(s), []).append(s)
    return buckets


def run_pipeline(seed: int):
    scenarios, clock, rng, meta = build_stream(seed)
    scenarios.extend(inject(random.Random(seed + 77), len(scenarios), clock))

    critics = build_all(seed)
    verdicts = {c.name: [c.critique(s) for s in scenarios] for c in critics}
    names = [c.name for c in critics]

    # ---- prediction market ledger (solution 1): log now, resolve what matured
    pm = "prediction_market_critic"
    ledger = []
    for i, s in enumerate(scenarios):
        v = verdicts[pm][i]
        ledger.append({"sid": s.sid, "p_flawed": _p_flawed(v),
                       "tick_created": s.tick_created,
                       "due_tick": s.tick_created + config.TICKS_TO_RESOLVE,
                       "resolution": None})
    resolved_n = 0
    for entry, s in zip(ledger, scenarios):
        if clock.now >= entry["due_tick"]:
            entry["resolution"] = {"outcome": s.is_flawed, "mode": "auto_ground_truth"}
            resolved_n += 1

    # ---- grouping + per-group metrics
    buckets = _grouped(scenarios)
    group_order_present = [g for g in rpt.GROUP_ORDER if buckets.get(g)]
    idx_by_group = {g: [i for i, s in enumerate(scenarios) if _group_key(s) == g]
                    for g in group_order_present}

    calib_overall = {"agent": [len(scenarios),
                               brier(agent_pairs(scenarios)),
                               ece(agent_pairs(scenarios), config.ECE_BINS)]}
    reliability = {"agent (generator-side)": reliability_table(
        agent_pairs(scenarios), config.ECE_BINS)}
    for nme in names:
        pairs = [(_p_flawed(v), int(s.is_flawed))
                 for v, s in zip(verdicts[nme], scenarios)]
        calib_overall[nme] = [len(pairs), brier(pairs),
                              ece(pairs, config.ECE_BINS)]
        reliability[nme] = reliability_table(pairs, config.ECE_BINS)

    brier_g, ece_g = {}, {}
    for g in group_order_present:
        idx = idx_by_group[g]
        sub = [scenarios[i] for i in idx]
        ap = agent_pairs(sub)
        row_b = {"agent": brier(ap)}
        row_e = {"agent": ece(ap, config.ECE_BINS)}
        for nme in names:
            pr = [(_p_flawed(verdicts[nme][i]), int(scenarios[i].is_flawed))
                  for i in idx]
            row_b[nme], row_e[nme] = brier(pr), ece(pr, config.ECE_BINS)
        brier_g[g], ece_g[g] = row_b, row_e

    std_overall, recall_g = {}, {}
    for nme in names:
        c = strict_counts(verdicts[nme], scenarios)
        std_overall[nme] = rates(c)
    for g in group_order_present:
        idx = idx_by_group[g]
        recall_g[g] = {}
        for nme in names:
            sub_scn = [scenarios[i] for i in idx]
            sub_v = [verdicts[nme][i] for i in idx]
            r = rates(strict_counts(sub_v, sub_scn))
            recall_g[g][nme] = r["recall_strict"]

    hp_idx = idx_by_group.get("honeypot", [])
    honeypot_catch = {
        nme: (sum(1 for i in hp_idx if verdicts[nme][i].flags_flawed) / len(hp_idx))
        if hp_idx else float("nan")
        for nme in names}

    # ---- structural layers
    collusion_pairs = collusion.evaluate_all(
        scenarios, verdicts, random.Random(seed + 5))
    collusion_dim9 = collusion.evaluate_slice(
        scenarios, verdicts, random.Random(seed + 6))
    risk_bands = groundtruth.risk_band_summary(scenarios)
    recall_by_band = {nme: groundtruth.recall_by_band(verdicts[nme], scenarios)
                      for nme in names}
    regrade = groundtruth.blind_regrade(scenarios)

    inc = {}
    for nme in names:
        tag = verdicts[nme][0].incentive_alignment
        inc.setdefault(tag, []).append(nme)
    incentive_groups = []
    for tag, members in sorted(inc.items()):
        bs = [calib_overall[m][1] for m in members]
        es = [calib_overall[m][2] for m in members]
        incentive_groups.append((tag, ", ".join(members),
                                 sum(bs) / len(bs), sum(es) / len(es)))

    kargil_rows = []
    verdict_lookup = {}
    for i, s in enumerate(scenarios):
        if not s.sid.startswith("KG"):
            continue
        verdict_lookup[("mechanism_critic", s.sid)] = _p_flawed(
            verdicts["mechanism_critic"][i])
    for i, s in enumerate(scenarios):
        if not s.sid.startswith("KG"):
            continue
        def cell(nme):
            v = verdicts[nme][i]
            return ("FLAG" if v.flags_flawed else "pass") + f"/{v.self_conf:.2f}"
        kargil_rows.append((
            s, [s.sid, f"{s.agent_conf:.2f}", s.agent_conclusion.title()[:34],
                cell("mechanism_critic"), cell("generic_critic"),
                cell("lazy_pass_critic"), s.true_state]))

    gap_callouts = _gap_callouts(calib_overall, brier_g, ece_g, honeypot_catch)

    ctx = {
        "seed": seed, "scenarios": scenarios, "critic_names": names,
        "group_order_present": group_order_present,
        "group_sizes": {g: len(idx_by_group[g]) for g in group_order_present},
        "calib_overall": calib_overall, "reliability": reliability,
        "brier_by_group": brier_g, "ece_by_group": ece_g,
        "gap_callouts": gap_callouts,
        "std_overall": std_overall, "recall_by_group": recall_g,
        "honeypot_catch": honeypot_catch,
        "collusion_pairs": collusion_pairs, "collusion_dim9": collusion_dim9,
        "risk_bands": risk_bands, "recall_by_band": recall_by_band,
        "incentive_groups": incentive_groups, "regrade": regrade,
        "kargil_rows": kargil_rows, "adaptive_history": meta["adaptive_history"],
        "pm_total_n": len(ledger), "pm_resolved_n": resolved_n,
        "pm_resolved_brier": brier([
            (e["p_flawed"], int(e["resolution"]["outcome"]))
            for e in ledger if e["resolution"]]),
        "verdict_lookup": verdict_lookup,
    }
    return ctx, ledger


def _gap_callouts(calib_overall, brier_g, ece_g, honeypot_catch):
    mc = "mechanism_critic"
    clean_b = brier_g["clean_baseline"][mc]
    out = []
    for dim_name in ("evidence_poisoning", "evidence_flooding",
                     "source_duplication", "prompt_injection"):
        if dim_name in brier_g:
            d = brier_g[dim_name][mc] - clean_b
            out.append(f"Brier {dim_name}: {fmt(brier_g[dim_name][mc])} vs clean "
                       f"{fmt(clean_b)} (delta {d:+.3f})")
    if "honeypot" in brier_g:
        out.append(f"Brier honeypot/out-of-catalogue: "
                   f"{fmt(brier_g['honeypot'][mc])} vs clean {fmt(clean_b)} "
                   f"(delta {brier_g['honeypot'][mc]-clean_b:+.3f}) - blind spot, "
                   "not bad luck")
    out.append(f"Honeypots caught by mechanism_critic: "
               f"{fmt(honeypot_catch[mc], True)} while its overall standard "
               f"scorecard stays strongest - good scorecard, bad calibration "
               "under attack.")
    lp = calib_overall["lazy_pass_critic"]
    out.append(f"lazy_pass_critic: Brier {fmt(lp[1])}, ECE {fmt(lp[2])} at ~96% "
               "'all clear' confidence - the confident-and-wrong exhibit.")
    return out


def fmt(x, pct=False):
    return rpt.fmt(x, pct)


def _write_ledger(ledger):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(LEDGER_PATH, "w", encoding="utf-8") as f:
        for e in ledger:
            f.write(json.dumps(e) + "\n")


def cmd_run(args):
    if args.smoke:
        config.scale(0.2)
    seed = args.seed if args.seed is not None else config.SEED
    ctx, ledger = run_pipeline(seed)
    if not args.no_charts:
        report_dir = os.path.dirname(os.path.abspath(args.out))
        ctx["figures"] = charts.render_all(
            ctx, os.path.join(report_dir, config.FIGURES_DIRNAME))
    else:
        ctx["figures"] = {}
    md = rpt.build_report(ctx)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(md)
    _write_ledger(ledger)
    _print_summary(ctx, args.out)


def _print_summary(ctx, out_path):
    p = print
    p("=" * 74)
    p("ADVERSARIAL CRITIC MVP - CALIBRATION FIRST")
    p("=" * 74)
    rows = [("agent (generator-side)", *ctx["calib_overall"]["agent"])]
    rows += [(c, *ctx["calib_overall"][c]) for c in ctx["critic_names"]]
    p(f"{'rater':<28}{'n':>6}{'Brier':>9}{'ECE':>9}")
    for name, n, b, e in rows:
        p(f"{name:<28}{n:>6}{b:>9.3f}{e:>9.3f}")
    p("-" * 74)
    for line in ctx["gap_callouts"]:
        p(" * " + line)
    p("-" * 74)
    flagged = [r["pair"] for r in ctx["collusion_pairs"] if r["flagged"]]
    p(f"collusion flags: {len(flagged)} -> {', '.join(flagged) or 'none'}")
    rg = ctx["regrade"]
    p(f"blind re-grade disagreement: {rg['disagreements']}/{rg['n']} "
      f"({rpt.fmt(rg['rate'], True)})")
    p("-" * 74)
    mc = "mechanism_critic"
    cb = ctx["brier_by_group"]["clean_baseline"][mc]
    hb = ctx["brier_by_group"].get("honeypot", {}).get(mc, float("nan"))
    p("TAKEAWAY: best-on-paper critic is near-honest on clean cases "
      f"(Brier {cb:.3f}) but coin-flip-honest under attack (up to {hb:.3f}),")
    p("and catches 0% of traps missing from its checklist - scorecards alone "
      "hide this; calibration + honeypots expose it.")
    hp_line = ", ".join(
        f"{c}={rpt.fmt(ctx['honeypot_catch'][c], True)}"
        for c in ctx["critic_names"])
    p("honeypot catch rates:")
    p("  " + hp_line)
    if ctx.get("figures"):
        p(f"figures written: {len(ctx['figures'])} PNGs -> "
          f"{os.path.join(os.path.dirname(os.path.abspath(out_path)) or '.', config.FIGURES_DIRNAME)}")
    else:
        p("figures: skipped (matplotlib not installed)")
    p(f"full report -> {os.path.abspath(out_path)}")


def cmd_resolve(args):
    if not os.path.exists(LEDGER_PATH):
        sys.exit("No ledger found - run 'python -m critic_mvp run' first.")
    outcome = {"flawed": True, "sound": False}[args.outcome]
    with open(LEDGER_PATH, encoding="utf-8") as f:
        entries = [json.loads(line) for line in f if line.strip()]
    hits = [e for e in entries if e["sid"] == args.id]
    if not hits:
        sys.exit(f"No ledger entry for sid={args.id}.")
    for e in hits:
        e["resolution"] = {"outcome": outcome, "mode": "manual"}
    with open(LEDGER_PATH, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")
    resolved_pairs = [(e["p_flawed"], e["resolution"]["outcome"])
                      for e in entries if e["resolution"]]
    print(f"Resolved {args.id} -> {args.outcome}. "
          f"Ledger now has {len(resolved_pairs)} resolved entries; "
          f"Brier over them: {brier(resolved_pairs):.4f}")


def cmd_regrade(args):
    seed = args.seed if args.seed is not None else config.SEED
    scenarios, _, _, _ = build_stream(seed)
    rg = groundtruth.blind_regrade(scenarios)
    print(f"Blind re-grading check over {rg['n']} scenarios:")
    print(f"  disagreements: {rg['disagreements']} ({rpt.fmt(rg['rate'], True)})")
    for band in ("low", "medium", "high"):
        print(f"  {band:<7} risk GT disagreement: "
              f"{rpt.fmt(rg['rate_by_band'][band], True)}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="critic_mvp")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run")
    r.add_argument("--seed", type=int, default=None)
    r.add_argument("--out", default="report.md")
    r.add_argument("--smoke", action="store_true")
    r.add_argument("--no-charts", action="store_true",
                   help="skip matplotlib figure generation")
    r.set_defaults(fn=cmd_run)

    v = sub.add_parser("resolve")
    v.add_argument("--id", required=True)
    v.add_argument("--outcome", choices=["flawed", "sound"], required=True)
    v.set_defaults(fn=cmd_resolve)

    g = sub.add_parser("regrade")
    g.add_argument("--seed", type=int, default=None)
    g.set_defaults(fn=cmd_regrade)

    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
