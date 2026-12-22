"""Fly one mission over real CelesTrak objects with a trained MaskablePPO model.

For averaged results use ``python -m simulation.evaluate --scenario <file.json>``.
"""

from sb3_contrib import MaskablePPO

from simulation.orbit_env import OrbitDebrisEnv
from simulation.scenario import resolve_scenario_generator


def test_on_real_data(json_path, model_path, seed=7):
    env = OrbitDebrisEnv(
        resolve_scenario_generator(json_path), seed=seed, target_count=8, fuel_budget=12000.0
    )
    obs, info = env.reset(seed=seed)
    model = MaskablePPO.load(model_path)

    total_reward = 0.0
    done = False
    while not done:
        action, _ = model.predict(obs, deterministic=True, action_masks=env.action_masks())
        obs, reward, terminated, truncated, info = env.step(int(action))
        total_reward += reward
        done = terminated or truncated

    for leg in info["trajectory"]:
        print(f"Step {leg['step']:02d}: captured {leg['target_name']} ({leg['delta_v']:.1f} m/s)")
    print(f"Objects cleared: {info['cleared']}/{info['total_targets']}")
    print(f"Total reward:    {total_reward:.2f}")
    print(f"Fuel remaining:  {info['fuel_remaining']:.2f} m/s")
    return info


if __name__ == "__main__":
    test_on_real_data("data/Data_For_Test.json", "results/models/ppo_debris.zip")
