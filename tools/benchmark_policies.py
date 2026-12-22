"""Median time per decision of each policy on identical Iridium-Cosmos states.

Usage: python tools/benchmark_policies.py [targets] [states]
Each state is the start of a mission (all targets active), which is the most
expensive state for the search policies. Prints only; writes no file.
"""

import sys
import time
from pathlib import Path

import numpy as np
from sb3_contrib import MaskablePPO

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from simulation.orbit_env import OrbitDebrisEnv
from simulation.policies import (
    branch_and_bound_policy,
    nearest_neighbor_policy,
    risk_weighted_policy,
)


def main():
    targets = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    states = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    model = MaskablePPO.load("results/models/ppo_debris.zip", device="cpu")

    def ppo(env):
        # The observation and mask are part of the decision, as the cost scan is for greedy.
        return model.predict(
            env._build_observation(), deterministic=True, action_masks=env.action_masks()
        )

    policies = {
        "nearest": nearest_neighbor_policy,
        "risk_weighted": risk_weighted_policy,
        "branch_and_bound": branch_and_bound_policy,
        "ppo": ppo,
    }
    timings = {name: [] for name in policies}
    for seed in range(states):
        env = OrbitDebrisEnv(seed=seed, target_count=targets, fuel_budget=12000.0)
        env.reset(seed=seed)
        for name, policy in policies.items():
            start = time.perf_counter()
            policy(env)
            timings[name].append((time.perf_counter() - start) * 1e6)
    for name, t in timings.items():
        print(f"{name:<17} median {np.median(t):9.1f} us  p95 {np.percentile(t, 95):9.1f} us")


if __name__ == "__main__":
    main()
