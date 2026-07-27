"""Export a MaskablePPO episode (paper budget: 12,000 m/s) as JSON for Blender animation.

Scans seeds and keeps the most visually interesting episode (most targets cleared).
Run from repo root: .venv\Scripts\python.exe -u <this file> <out.json>
"""
import json
import sys

sys.path.insert(0, ".")

from sb3_contrib import MaskablePPO

from simulation.orbit_env import OrbitDebrisEnv
from simulation.scenario import mission_shakti_scenario

MODEL_PATH = "results/models/ppo_debris_v4.zip"
FUEL_BUDGET = 12000.0
OUT = sys.argv[1] if len(sys.argv) > 1 else "episode.json"

model = MaskablePPO.load(MODEL_PATH)

def run_episode(seed: int) -> dict:
    scenario = mission_shakti_scenario(seed=seed, fuel_budget=FUEL_BUDGET)
    env = OrbitDebrisEnv(scenario_generator=lambda **kw: scenario, seed=seed, max_targets=12)
    obs, _ = env.reset(seed=seed)
    done = False
    info: dict = {}
    while not done:
        action, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
        obs, _, terminated, truncated, info = env.step(int(action))
        done = terminated or truncated

    targets = [{
        "id": t.target_id, "name": t.name, "sma_km": t.sma_km,
        "eccentricity": t.eccentricity, "inclination_deg": t.inclination_deg,
        "raan_deg": t.raan_deg, "arg_periapsis_deg": t.arg_periapsis_deg,
        "true_anomaly_deg": t.true_anomaly_deg, "risk": t.risk,
    } for t in env._targets]
    by_id = {t["id"]: t for t in targets}
    hops = info.get("trajectory", [])
    for h in hops:
        h["to_nu"] = by_id[h["target_id"]]["true_anomaly_deg"]

    return {
        "policy": "MaskablePPO (deterministic, action-masked)",
        "scenario": scenario.name, "seed": seed,
        "start_sma_km": scenario.start_sma_km,
        "start_eccentricity": scenario.start_eccentricity,
        "start_inclination_deg": scenario.start_inclination_deg,
        "start_raan_deg": scenario.start_raan_deg,
        "start_arg_periapsis_deg": scenario.start_arg_periapsis_deg,
        "start_true_anomaly_deg": scenario.start_true_anomaly_deg,
        "fuel_budget": scenario.fuel_budget,
        "targets": targets, "trajectory": hops,
        "total_delta_v": info["total_delta_v"],
        "cleared": info["cleared"], "total_targets": info["total_targets"],
        "fuel_remaining": info["fuel_remaining"],
    }

best = None
for seed in range(40):
    ep = run_episode(seed)
    print(f"seed {seed:2d}: cleared {ep['cleared']}/{ep['total_targets']}  "
          f"dv {ep['total_delta_v']:.0f}  hops {len(ep['trajectory'])}")
    if best is None or ep["cleared"] > best["cleared"]:
        best = ep

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(best, f, indent=2)
print(f"\nBEST: seed {best['seed']} cleared {best['cleared']}/{best['total_targets']} "
      f"dv {best['total_delta_v']:.0f} m/s -> {OUT}")
