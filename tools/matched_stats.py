"""Clearance statistics from result files written by evaluate.py or dynamic_evaluate.py.

Usage: python tools/matched_stats.py results/x.json [ppo_label=results/y.json ...]
A labelled file adds only its "ppo" entry, under that label. All files must come from
the same scenario, seed and episode count. Confidence intervals: percentile bootstrap
of the mean, 10,000 resamples, generator seed 0. Tests: two-sided Wilcoxon signed-rank,
zero differences dropped. r is the matched-pairs rank-biserial correlation.
"""

import json
import sys

import numpy as np
from scipy import stats

RESAMPLES = 10_000


def bootstrap_ci(cleared):
    idx = np.random.default_rng(0).integers(0, len(cleared), (RESAMPLES, len(cleared)))
    return np.percentile(cleared[idx].mean(axis=1), [2.5, 97.5])


def compare(a, b):
    """Return W, p and rank-biserial r for paired samples a and b."""
    diff = (a - b)[a != b]
    if len(diff) == 0:
        return 0.0, 1.0, 0.0
    w, p = stats.wilcoxon(diff)
    ranks = stats.rankdata(np.abs(diff))
    return w, p, float(np.sum(ranks * np.sign(diff)) / ranks.sum())


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        results = json.load(f)
    for arg in sys.argv[2:]:
        label, path = arg.split("=", 1)
        with open(path, encoding="utf-8") as f:
            results[label] = json.load(f)["ppo"]

    cleared = {name: np.array(m["all_cleared"]) for name, m in results.items()}
    for name, c in cleared.items():
        m = results[name]
        lo, hi = bootstrap_ci(c)
        print(
            f"{name:<17} n={len(c)} cleared {c.mean():.2f} +- {c.std():.2f} CI [{lo:.2f}, {hi:.2f}] "
            f"dV {m['avg_delta_v']:.1f} +- {m['std_delta_v']:.1f} fuel/target {m['fuel_per_target']:.1f}"
        )
    names = list(cleared)
    for i, base in enumerate(names):
        for name in names[i + 1:]:
            w, p, r = compare(cleared[name], cleared[base])
            print(f"{name} vs {base}: W={w:.1f} p={p:.2g} r={r:+.2f}")


if __name__ == "__main__":
    main()
