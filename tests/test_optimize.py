from vnpy.trader.optimize import OptimizationSetting, check_optimization_setting


def test_empty_optimization_setting_generates_no_settings() -> None:
    setting = OptimizationSetting()
    assert setting.generate_settings() == []

    # Invalid parameter additions should keep the generated space empty.
    assert not setting.add_parameter("period", 5, 5, 1)[0]
    assert not setting.add_parameter("period", 1, 5, 0)[0]
    assert setting.generate_settings() == []


def test_check_optimization_setting_rejects_empty_params_and_missing_target() -> None:
    empty_setting = OptimizationSetting()
    empty_setting.set_target("sharpe_ratio")
    messages: list[str] = []
    assert check_optimization_setting(empty_setting, output=messages.append) is False
    assert len(messages) == 1

    no_target_setting = OptimizationSetting()
    no_target_setting.add_parameter("period", 10)
    no_target_messages: list[str] = []
    assert check_optimization_setting(no_target_setting, output=no_target_messages.append) is False
    assert len(no_target_messages) == 1

    no_target_setting.set_target("sharpe_ratio")
    valid_messages: list[str] = []
    assert check_optimization_setting(no_target_setting, output=valid_messages.append) is True
    assert valid_messages == []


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
