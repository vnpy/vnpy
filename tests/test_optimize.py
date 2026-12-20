from vnpy.trader.optimize import OptimizationSetting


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
