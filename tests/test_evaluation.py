"""Tests for evaluation seeding, dynamic noise and the corrected plane-change option."""

from __future__ import annotations

import math
import sys

import pytest

from simulation import dynamic_evaluate, evaluate
from simulation import scenario as scenario_module
from simulation import test_real_data as real_data
from simulation.dynamic_evaluate import DynamicOrbitDebrisEnv
from simulation.orbit_env import OrbitDebrisEnv
from simulation.scenario import default_scenario

MODEL = "results/models/ppo_debris.zip"
EPISODES = 2


def scenarios_per_policy(module, monkeypatch, tmp_path, *flags):
    """Run the CLI and return the target sets each of the five policies was given."""
    seen = []

    def recording(**kwargs):
        scenario = default_scenario(**kwargs)
        seen.append((scenario.start_raan_deg, scenario.targets))
        return scenario

    monkeypatch.setattr(scenario_module, "resolve_scenario_generator", lambda _: recording)
    monkeypatch.setattr(module, "resolve_scenario_generator", lambda _: recording, raising=False)
    monkeypatch.setattr(sys, "argv", [
        "prog", "--episodes", str(EPISODES), "--targets", "4", "--fuel", "12000",
        "--model-path", MODEL, "--output", str(tmp_path / "out.json"), *flags,
    ])
    module.main()
    per_policy = 2 * EPISODES  # the environment builds one scenario on init and one on reset
    assert len(seen) == 5 * per_policy
    return [seen[i:i + per_policy] for i in range(0, len(seen), per_policy)]


@pytest.mark.parametrize("module", [evaluate, dynamic_evaluate])
class TestPolicySeeding:
    def test_every_policy_sees_the_same_scenarios(self, module, monkeypatch, tmp_path):
        first, *others = scenarios_per_policy(module, monkeypatch, tmp_path)
        assert all(other == first for other in others)

    def test_flag_restores_offset_seeds(self, module, monkeypatch, tmp_path):
        first, *others = scenarios_per_policy(
            module, monkeypatch, tmp_path, "--unmatched-seeds"
        )
        assert all(other != first for other in others)


def test_drift_std_controls_sma_noise():
    def sma_after_step(**kwargs):
        env = DynamicOrbitDebrisEnv(
            default_scenario, seed=1, target_count=4, fuel_budget=20000.0,
            replacement_prob=0.0, **kwargs,
        )
        env.reset(seed=1)
        before = [t.sma_km for t in env._targets]
        env.step(0)
        return [t.sma_km - b for t, b in zip(env._targets, before)][1:]

    assert sma_after_step(drift_std=0.0) == pytest.approx([-0.05] * 3)
    assert sma_after_step() == sma_after_step(drift_std=0.02)
    assert sma_after_step(drift_std=0.05) != sma_after_step()


class TestCorrectedApoapsis:
    # Orbit 1 has the larger apoapsis (7700 km), orbit 2 the larger semi-major axis.
    ORBITS = (7000.0, 0.1, 50.0, 0.0, 0.0, 7200.0, 0.0, 60.0, 0.0, 0.0)

    def test_uses_the_semi_major_axis_of_the_apoapsis_orbit(self):
        mu = 398600.4418
        chord = 2 * math.sin(math.radians(10.0) / 2) * 1000.0
        expected = chord * (
            math.sqrt(mu * (2 / 7700.0 - 1 / 7000.0)) - math.sqrt(mu * (2 / 7700.0 - 1 / 7200.0))
        )
        default = OrbitDebrisEnv._delta_v_cost(*self.ORBITS)
        corrected = OrbitDebrisEnv._delta_v_cost(*self.ORBITS, corrected_apoapsis=True)
        assert corrected - default == pytest.approx(expected)

    def test_option_reaches_the_instance_and_is_off_by_default(self):
        corrected = OrbitDebrisEnv._delta_v_cost(*self.ORBITS, corrected_apoapsis=True)
        assert OrbitDebrisEnv()._delta_v_cost(*self.ORBITS) != corrected
        assert OrbitDebrisEnv(corrected_apoapsis=True)._delta_v_cost(*self.ORBITS) == corrected


def test_real_data_script_flies_a_catalog_mission():
    info = real_data.test_on_real_data("data/Data_For_Test.json", MODEL)
    assert info["total_targets"] == 8
    assert info["cleared"] >= 1
