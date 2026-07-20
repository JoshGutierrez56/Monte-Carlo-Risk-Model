import json

import pytest

from run_model import ModelConfig, load_config, simulate


def test_simulation_is_deterministic():
    first, _, _ = simulate(n_paths=2_000, seed=7)
    second, _, _ = simulate(n_paths=2_000, seed=7)
    assert first == second


def test_probabilities_are_bounded():
    summary, path, _ = simulate(n_paths=2_000, seed=42)
    assert 0 <= summary["probability_any_breach"] <= 1
    assert path["cumulative_any_breach_probability"].between(0, 1).all()
    assert path["cumulative_any_breach_probability"].is_monotonic_increasing


def test_config_file_is_validated(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"noi_vol_q": 0.02, "years": 3}), encoding="utf-8")
    config = load_config(path)
    summary, _, _ = simulate(n_paths=1_000, seed=1, config=config)
    assert summary["years"] == 3
    assert summary["model_config"]["noi_vol_q"] == 0.02


def test_negative_volatility_is_rejected():
    with pytest.raises(ValueError):
        ModelConfig(noi_vol_q=-0.01).validate()
