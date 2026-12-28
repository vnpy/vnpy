import random

import pytest

from vnpy.trader import optimize
from vnpy.trader.optimize import OptimizationSetting, run_ga_optimization


def _evaluate_setting(setting: dict) -> tuple[dict, float]:
    return setting, float(sum(setting.values()))


def _score_result(result: tuple) -> float:
    return float(result[1])


def _noop_output(_: str) -> None:
    return None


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


def test_ga_optimization_handles_single_parameter_crossover(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    setting = OptimizationSetting()
    setting.add_parameter("x", 1, 5, 1)
    setting.set_target("score")

    cx_calls = 0
    original_cx = optimize.tools.cxTwoPoint

    def spy_cx(ind1: list, ind2: list) -> tuple[list, list]:
        nonlocal cx_calls
        cx_calls += 1
        return original_cx(ind1, ind2)

    monkeypatch.setattr(optimize.tools, "cxTwoPoint", spy_cx)

    state = random.getstate()
    try:
        random.seed(42)
        results = run_ga_optimization(
            _evaluate_setting,
            setting,
            _score_result,
            max_workers=1,
            pop_size=6,
            ngen=2,
            cxpb=1.0,
            mutpb=0.0,
            output=_noop_output,
        )
    finally:
        random.setstate(state)

    assert cx_calls == 0
    assert results
    assert results == sorted(results, key=_score_result, reverse=True)
    assert all(set(item[0].keys()) == {"x"} for item in results)


def test_ga_optimization_handles_single_fixed_parameter() -> None:
    setting = OptimizationSetting()
    setting.add_parameter("x", 7)
    setting.set_target("score")

    state = random.getstate()
    try:
        random.seed(42)
        results = run_ga_optimization(
            _evaluate_setting,
            setting,
            _score_result,
            max_workers=1,
            pop_size=4,
            ngen=2,
            cxpb=1.0,
            mutpb=0.0,
            output=_noop_output,
        )
    finally:
        random.setstate(state)

    assert results == [({"x": 7}, 7.0)]


def test_ga_optimization_still_runs_multi_parameter_crossover(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    setting = OptimizationSetting()
    setting.add_parameter("x", 1, 3, 1)
    setting.add_parameter("y", 10, 30, 10)
    setting.set_target("score")

    cx_calls = 0
    original_cx = optimize.tools.cxTwoPoint

    def spy_cx(ind1: list, ind2: list) -> tuple[list, list]:
        nonlocal cx_calls
        cx_calls += 1
        return original_cx(ind1, ind2)

    monkeypatch.setattr(optimize.tools, "cxTwoPoint", spy_cx)

    state = random.getstate()
    try:
        random.seed(42)
        results = run_ga_optimization(
            _evaluate_setting,
            setting,
            _score_result,
            max_workers=1,
            pop_size=6,
            ngen=2,
            cxpb=1.0,
            mutpb=0.0,
            output=_noop_output,
        )
    finally:
        random.setstate(state)

    assert cx_calls > 0
    assert results
    assert results == sorted(results, key=_score_result, reverse=True)
    assert all(set(item[0].keys()) == {"x", "y"} for item in results)
