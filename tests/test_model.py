from run_model import simulate


def test_simulation_is_deterministic():
    first, _, _ = simulate(n_paths=2_000, seed=7)
    second, _, _ = simulate(n_paths=2_000, seed=7)
    assert first == second


def test_probabilities_are_bounded():
    summary, path, _ = simulate(n_paths=2_000, seed=42)
    assert 0 <= summary["probability_any_breach"] <= 1
    assert path["cumulative_any_breach_probability"].between(0, 1).all()
    assert path["cumulative_any_breach_probability"].is_monotonic_increasing
