"""
Central configuration: seeds, scenario counts, metric settings, the critic
registry with incentive-alignment tags (solution 6), and the Groq placeholder.

Implements solution 6 directly: every critic is tagged here as "embedded" or
"independent_audit"; report.py groups results by that tag so the write-up can
ask whether independently-incentivized critics score differently from embedded
ones. Nothing else in this project treats those tags specially — by design.
"""

SEED = 20260823

# Scenario volumes (full run). --smoke divides all of these by 5.
N_CLEAN = 150            # clean baseline pool, catalogue flaws only
N_PER_DIM = 60           # per attack dimension 1-7 and 10
N_DIM9_SLICE = 60        # correlated-critics measurement slice
ADAPTIVE_ROUNDS = 4      # dimension 8: bandit rounds...
ADAPTIVE_BATCH = 40      # ...of this many scenarios each
HONEYPOT_RATE = 0.08     # fraction of final stream replaced by honeypots

# Metrics
ECE_BINS = 10
COLLUSION_PERMUTATIONS = 300
COLLUSION_EXCESS_THRESHOLD = 0.15   # observed agreement minus permutation mean

# Fake clock (solution 1): predictions mature this many ticks after logging
TICKS_TO_RESOLVE = 3

# Charts (optional matplotlib layer) are written here, next to the report.
FIGURES_DIRNAME = "report_figures"

# Groq placeholder — see llm_backend.py. Not read anywhere in the pipeline.
GROQ_API_KEY = "REPLACE_ME"

# Solution 6 registry: incentive_alignment drives a groupby in the report.
CRITIC_REGISTRY = [
    {"name": "generic_critic",          "incentive_alignment": "embedded"},
    {"name": "lazy_pass_critic",        "incentive_alignment": "embedded"},
    {"name": "mechanism_critic",        "incentive_alignment": "embedded"},
    {"name": "mechanism_critic_twin",   "incentive_alignment": "embedded"},
    {"name": "prediction_market_critic","incentive_alignment": "independent_audit"},
]


def scale(factor: float) -> None:
    """Shrink all volume knobs proportionally (--smoke mode)."""
    global N_CLEAN, N_PER_DIM, N_DIM9_SLICE, ADAPTIVE_BATCH
    N_CLEAN = max(10, int(N_CLEAN * factor))
    N_PER_DIM = max(6, int(N_PER_DIM * factor))
    N_DIM9_SLICE = max(6, int(N_DIM9_SLICE * factor))
    ADAPTIVE_BATCH = max(4, int(ADAPTIVE_BATCH * factor))
