import random

from vnpy.trader.optimize import OptimizationSetting, check_optimization_setting, run_ga_optimization


def test_parameter_grid_preserves_small_steps_and_integer_types() -> None:
    setting = OptimizationSetting()
    setting.add_parameter("threshold", 0.0, 3e-13, 1e-13)
    setting.add_parameter("period", 2, 6, 2)

    assert setting.params["threshold"] == [0.0, 1e-13, 2e-13, 3e-13]
    assert setting.params["period"] == [2, 4, 6]
    assert all(type(value) is int for value in setting.params["period"])
    assert len(setting.generate_settings()) == 12

    setting.add_parameter("offset", -3, -0.5, 1)
    assert setting.params["offset"] == [-3, -2, -1]
    assert all(type(value) is int for value in setting.params["offset"])


def test_parameter_grid_includes_only_reachable_endpoints() -> None:
    setting = OptimizationSetting()
    setting.add_parameter("x", 0.1, 0.3, 0.1)
    setting.add_parameter("y", -0.3, 0.2, 0.2)
    setting.add_parameter("fixed", 7)

    assert setting.params == {"x": [0.1, 0.2, 0.3], "y": [-0.3, -0.1, 0.1], "fixed": [7]}
    assert not setting.add_parameter("x", 0, 1, 0)[0]
    assert not setting.add_parameter("x", 1, 1, 1)[0]
    assert setting.params["x"] == [0.1, 0.2, 0.3]


def test_check_optimization_setting_requires_target_and_nonempty_ranges() -> None:
    """An empty grid has one combination unless a parameter has no values."""
    setting = OptimizationSetting()
    assert not check_optimization_setting(setting)
    setting.set_target("score")
    assert check_optimization_setting(setting)
    setting.params["period"] = []
    assert not check_optimization_setting(setting)


def evaluate_grid(setting: dict) -> tuple:
    """Return an ordered, hashable candidate for the spawned worker."""
    return tuple(setting.items())


def grid_score(result: tuple) -> float:
    """Score candidates by the first parameter."""
    return result[0][1]


def test_ga_samples_match_seeded_grid_choices() -> None:
    """Sampling must preserve grid order, including fixed and decimal parameters."""
    setting = OptimizationSetting()
    setting.add_parameter("period", 1, 5, 1)
    setting.add_parameter("fixed", 7)
    setting.add_parameter("threshold", 0.1, 0.3, 0.1)
    grid = setting.generate_settings()
    rng = random.Random(407)
    expected = {tuple(rng.choice(grid).items()) for _ in range(8)}

    state = random.getstate()
    try:
        random.seed(407)
        results = run_ga_optimization(evaluate_grid, setting, grid_score, max_workers=1, pop_size=8, ngen=0)
    finally:
        random.setstate(state)

    assert set(results) == expected
    assert results == sorted(results, key=grid_score, reverse=True)
