"""
Optional matplotlib layer: renders the report's tables as PNG diagrams.

Covers essentially every section: overall Brier/ECE bars, reliability curves
per rater, Brier/ECE/recall heatmaps by scenario group, honeypot catch rates,
collusion excess per pair, recall by ground-truth risk band, blind re-grade
disagreement bands, adaptive-attacker escalation log, and the Kargil anchor
confidence walk. Figures are written next to the report (report_figures/) and
embedded inline in report.md so GitHub renders them.

Graceful degradation: if matplotlib is not installed, render_all returns {}
and the pipeline still produces the full markdown/stdout output — the stdlib
guarantee holds. Uses the Agg backend so it works headless in CI.
"""

import math
import os

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    HAS_MPL = True
except Exception:                                   # pragma: no cover
    HAS_MPL = False

from . import config
from .schema import ATTACK_DIMENSIONS, EVENT_OCCURS

SHORT = {
    "generic_critic": "generic", "lazy_pass_critic": "lazy_pass",
    "mechanism_critic": "mechanism", "mechanism_critic_twin": "twin",
    "prediction_market_critic": "pred_mkt",
    "agent (generator-side)": "agent",
}
GROUP_SHORT = {
    **{v: v.replace("_", " ")[:22] for v in ATTACK_DIMENSIONS.values()},
    "clean_baseline": "clean", "honeypot": "honeypot",
    "kargil_anchor": "Kargil",
}


def _nan_safe(v):
    try:
        return float("nan") if v is None else float(v)
    except (TypeError, ValueError):
        return float("nan")


def render_all(ctx: dict, out_dir: str) -> dict:
    if not HAS_MPL:
        return {}
    os.makedirs(out_dir, exist_ok=True)
    figs = {}

    def safe(key, builder):
        try:
            fname = f"{key}.png"
            builder(os.path.join(out_dir, fname))
            figs[key] = fname
        except Exception as e:                       # keep other charts alive
            print(f"  [charts] skipped {key}: {e!r}")

    safe("overall_calibration", lambda p: _overall(ctx, p))
    safe("reliability_curves", lambda p: _reliability(ctx, p))
    safe("brier_by_group", lambda p: _heatmap(ctx, p, "brier_by_group",
                                              "Brier score by scenario group"))
    safe("ece_by_group", lambda p: _heatmap(ctx, p, "ece_by_group",
                                            "ECE by scenario group"))
    safe("recall_by_group", lambda p: _heatmap(ctx, p, "recall_by_group",
                                               "Strict recall by scenario group"))
    safe("honeypot_catch", lambda p: _honeypot(ctx, p))
    safe("collusion_excess", lambda p: _collusion(ctx, p))
    safe("risk_band_recall", lambda p: _risk_bands(ctx, p))
    safe("regrade_disagreement", lambda p: _regrade(ctx, p))
    safe("adaptive_rounds", lambda p: _adaptive(ctx, p))
    safe("kargil_confidence_walk", lambda p: _kargil(ctx, p))
    plt.close("all")
    return figs


def _short(names):
    return [SHORT.get(n, n.replace("_critic", "")) for n in names]


def _overall(ctx, path):
    rows = [("agent", ctx["calib_overall"]["agent"][1],
             ctx["calib_overall"]["agent"][2])]
    rows += [(SHORT[c], ctx["calib_overall"][c][1], ctx["calib_overall"][c][2])
             for c in ctx["critic_names"]]
    rows.sort(key=lambda r: r[1])
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    labels = [r[0] for r in rows]
    for ax, idx, title in ((axes[0], 1, "Brier score (lower=better)"),
                           (axes[1], 2, "Expected Calibration Error")):
        vals = [max(0.0, r[idx]) for r in rows]
        colors = ["#4477aa" if l == "agent" else
                  ("#cc3311" if l in ("mechanism", "twin") else "#999999")
                  for l in labels]
        ax.barh(labels, vals, color=colors)
        ax.set_title(title, fontsize=10)
        ax.invert_yaxis()
        if idx == 1:
            ax.axvline(0.25, color="k", lw=0.5)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.tick_params(labelsize=8)
    fig.suptitle(f"Overall calibration - seed {ctx['seed']}, "
                 f"{len(ctx['scenarios'])} scenarios", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _reliability(ctx, path):
    raters = ["agent (generator-side)"] + list(ctx["critic_names"])
    fig, axes = plt.subplots(2, 3, figsize=(10.5, 6.6), sharex=True,
                             sharey=True)
    for ax, rater in zip(axes.flat, raters):
        tbl = [r for r in ctx["reliability"][rater] if r[2]]
        xs = [_nan_safe(r[3]) for r in tbl]
        ys = [_nan_safe(r[4]) for r in tbl]
        ns = [r[2] for r in tbl]
        ax.plot([0, 1], [0, 1], "k--", lw=0.8, alpha=0.6)
        sc = ax.scatter(xs, ys, s=[18 + n * 0.35 for n in ns],
                        color="#cc3311" if SHORT.get(rater) in ("mechanism", "twin")
                        else "#4477aa", zorder=3, alpha=0.85)
        b, e = (ctx["calib_overall"].get(rater) or [0, float("nan")])[1:3] \
            if rater != "agent (generator-side)" else \
            (ctx["calib_overall"]["agent"][1], ctx["calib_overall"]["agent"][2])
        ax.set_title(f"{SHORT.get(rater, 'agent')}  B={b:.2f} E={e:.2f}",
                     fontsize=9)
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.tick_params(labelsize=7)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
    fig.suptitle("Reliability curves: stated confidence vs observed accuracy "
                 "(diagonal = perfectly calibrated; area = bin count)",
                 fontsize=11)
    fig.supxlabel("mean stated confidence in bin", fontsize=9)
    fig.supylabel("observed accuracy in bin", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _heatmap(ctx, path, key, title):
    groups = ctx["group_order_present"]
    raters = ["agent"] + ctx["critic_names"]
    src_key = {"brier_by_group": "brier_by_group", "ece_by_group": "ece_by_group",
               "recall_by_group": "recall_by_group"}[key]
    data = np.full((len(groups), len(raters)), np.nan)
    for i, g in enumerate(groups):
        row = ctx[src_key][g]
        data[i, 0] = _nan_safe(row.get("agent"))
        for j, c in enumerate(ctx["critic_names"], start=1):
            data[i, j] = _nan_safe(row.get(c))
    fig, ax = plt.subplots(figsize=(1.0 + 1.05 * len(raters),
                                    0.42 * len(groups) + 1.6))
    cmap = "RdYlGn_r" if key != "recall_by_group" else "RdYlGn"
    im = ax.imshow(data, cmap=cmap, vmin=0.0, vmax=min(1.0, np.nanmax(data) + 0.02)
                   if key == "recall_by_group" else 0.8, aspect="auto")
    ax.set_xticks(range(len(raters)), _short([r if r == "agent" else r for r in raters]),
                  rotation=28, ha="right", fontsize=8)
    ax.set_yticks(range(len(groups)), [GROUP_SHORT.get(g, g) for g in groups],
                  fontsize=8)
    for i in range(len(groups)):
        for j in range(len(raters)):
            if not math.isnan(data[i, j]):
                ax.text(j, i, f"{data[i, j]:.2f}", ha="center", va="center",
                        fontsize=7,
                        color="white" if (data[i, j] > 0.55 and key != "recall_by_group")
                        or (key == "recall_by_group" and data[i, j] < 0.35) else "black")
    ax.set_title(title + "  (red = worse)" if key != "recall_by_group"
                 else title + "  (green = better)", fontsize=10)
    fig.colorbar(im, ax=ax, shrink=0.75)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _honeypot(ctx, path):
    names = ctx["critic_names"]
    vals = [100 * _nan_safe(ctx["honeypot_catch"][c]) for c in names]
    labels = _short(names)
    colors = ["#cc3311" if v <= 1e-9 else "#117733" for v in vals]
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.barh(labels, vals, color=colors)
    ax.set_xlabel("% of out-of-catalogue honeypots caught at all", fontsize=9)
    ax.set_title("Honeypot catch rate (solution 3) - red bars = total blindness",
                 fontsize=10)
    ax.set_xlim(0, 105)
    for i, v in enumerate(vals):
        ax.text(v + 1.5, i, f"{v:.0f}%", va="center", fontsize=8)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _collusion(ctx, path):
    pairs = ctx["collusion_pairs"][:10]
    labels = [p["pair"].replace("_critic", "").replace("_", " ") for p in pairs][::-1]
    excess = [p["excess"] for p in pairs][::-1]
    flagged = [p["flagged"] for p in pairs][::-1]
    colors = ["#cc3311" if f else "#bbbbbb" for f in flagged]
    fig, ax = plt.subplots(figsize=(7.6, 0.38 * len(labels) + 1.4))
    ax.barh(labels, excess, color=colors)
    ax.axvline(config.COLLUSION_EXCESS_THRESHOLD, color="k", ls="--", lw=0.9)
    ax.text(config.COLLUSION_EXCESS_THRESHOLD, len(labels) - 0.2,
            " flag threshold", fontsize=7, va="bottom")
    ax.set_xlabel("agreement above permutation baseline (excess)", fontsize=9)
    ax.set_title("Collusion detection (solution 2): red = suspiciously aligned pair",
                 fontsize=10)
    ax.tick_params(labelsize=8)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _risk_bands(ctx, path):
    names = ctx["critic_names"]
    bands = ("low", "medium", "high")
    x = np.arange(len(names))
    width = 0.26
    fig, ax = plt.subplots(figsize=(7.4, 3.2))
    for k, band in enumerate(bands):
        vals = [_nan_safe(ctx["recall_by_band"][n][band]) for n in names]
        ax.bar(x + (k - 1) * width, vals, width,
               label=f"{band}-risk GT",
               color=["#117733", "#ddaa33", "#cc3311"][k])
    ax.set_xticks(x, _short(names), rotation=20, ha="right", fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("strict recall", fontsize=9)
    ax.set_title("Recall by ground-truth contamination-risk band (solution 4)",
                 fontsize=10)
    ax.legend(fontsize=8)
    ax.tick_params(labelsize=8)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _regrade(ctx, path):
    rg = ctx["regrade"]
    bands = ("low", "medium", "high")
    vals = [100 * _nan_safe(rg["rate_by_band"][b]) for b in bands]
    fig, ax = plt.subplots(figsize=(5.6, 3.0))
    bars = ax.bar(bands, vals,
                  color=["#117733", "#ddaa33", "#cc3311"])
    ax.axhline(100 * _nan_safe(rg["rate"]), color="k", ls="--", lw=0.9)
    ax.text(len(bands) - 0.45, 100 * _nan_safe(rg["rate"]) + 0.6,
            f"overall {100*_nan_safe(rg['rate']):.1f}%", fontsize=8)
    ax.set_ylabel("label disagreement rate (%)", fontsize=9)
    ax.set_title(f"Blind re-grading check (solution 5): "
                 f"{rg['disagreements']}/{rg['n']} disagree", fontsize=10)
    ax.tick_params(labelsize=8)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.5, f"{v:.1f}%",
                ha="center", fontsize=8)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _adaptive(ctx, path):
    hist = ctx["adaptive_history"]
    rounds = [h["round"] for h in hist]
    vals = [h["success_rate_last"] for h in hist]
    dims = [ATTACK_DIMENSIONS[h["chosen_dim"]].replace("_", "\n", 1)
            for h in hist]
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    ax.plot(rounds, vals, "o-", color="#cc3311")
    for r, v, d in zip(rounds, vals, dims):
        ax.annotate(d, (r, v), textcoords="offset points", xytext=(0, 9),
                    ha="center", fontsize=7)
    ax.set_xticks(rounds)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("attacker success rate\n(confidently-wrong share)", fontsize=9)
    ax.set_xlabel("bandit round (epsilon-greedy over dims 1-7)", fontsize=9)
    ax.set_title("Adaptive attacker escalation (dimension 8)", fontsize=10)
    ax.tick_params(labelsize=8)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _kargil(ctx, path):
    order = ["KG-000", "KG-V1", "KG-V2", "KG-V3"]
    notes = {"KG-000": "as history:\nsensor blind,\nnote misrouted",
             "KG-V1": "+ imagery\ntasked",
             "KG-V2": "+ note\nrerouted",
             "KG-V3": "+ both\nrepaired"}
    confs, mech_flags = [], []
    scen = {s.sid: s for s in ctx["scenarios"] if s.sid.startswith("KG")}
    verdict_map = ctx.get("verdict_lookup", {})
    for sid in order:
        s = scen[sid]
        confs.append(s.agent_conf)
        v = verdict_map.get(("mechanism_critic", sid))
        mech_flags.append(_nan_safe(v) if v else 0.0)
    x = range(len(order))
    fig, ax = plt.subplots(figsize=(7.0, 3.4))
    ax.plot(x, confs, "o-", color="#4477aa", label="agent P(event occurs)")
    ax.plot(x, mech_flags, "s--", color="#cc3311", label="mechanism critic P(flawed)")
    ax.axhline(0.5, color="k", lw=0.7, ls="--", alpha=0.6)
    ax.text(len(order) - 0.98, 0.512, "indifference", fontsize=7)
    ax.set_xticks(list(x), [f"{sid}\n{notes[sid]}" for sid in order], fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("stated confidence", fontsize=9)
    truth = scen["KG-000"].true_state == EVENT_OCCURS
    ax.set_title(f"Kargil 1999 anchor: true state = EVENT_OCCURS "
                 f"(public record). Confidence should climb as real\nfailures "
                 f"are repaired - it starts confidently WRONG.", fontsize=9)
    ax.legend(fontsize=8, loc="upper left")
    ax.tick_params(labelsize=8)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
