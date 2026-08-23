"""
critic_mvp — adversarial critic benchmark with calibration-first scoring.

Implements the mitigations from the project brief side by side:
prediction-market critic (1), collusion detection wrapper (2), honeypot
injector (3), provenance-tracked ground truth (4), blind re-grading (5),
incentive-diversity tagging (6). Solution 7 is covered by (4)'s risk bands.
Run `python -m critic_mvp run` to produce report.md.
"""
