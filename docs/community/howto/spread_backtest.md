# 价差策略回测与优化

下面以[backtesting.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/spread_backtesting/backtesting.ipynb)为例，介绍如何构造`SpreadData`价差对象，并使用`vnpy_spreadtrading`的`BacktestingEngine`执行价差策略回测与参数优化。

## 加载组件

```python
from vnpy.trader.optimize import OptimizationSetting
from vnpy_spreadtrading.backtesting import BacktestingEngine
from vnpy_spreadtrading.strategies.statistical_arbitrage_strategy import (
    StatisticalArbitrageStrategy
)
from vnpy_spreadtrading.base import LegData, SpreadData
from datetime import datetime
```

## 定义价差对象（`SpreadData`）

价差回测前需要先定义由各条腿（`LegData`）组成的`SpreadData`：

```python
spread = SpreadData(
    name="IF-Spread",
    legs=[LegData("IF2611.CFFEX"), LegData("IF2612.CFFEX")],
    variable_symbols={"A": "IF2611.CFFEX", "B": "IF2612.CFFEX"},
    variable_directions={"A": 1, "B": -1},
    price_formula="A-B",
    trading_multipliers={"IF2611.CFFEX": 1, "IF2612.CFFEX": 1},
    active_symbol="IF2611.CFFEX",
    min_volume=1,
    compile_formula=False                          # 回测时不编译公式，compile_formula传False，从而支持多进程优化
)
```

- `variable_symbols`与`price_formula`：定义公式变量与对应的合约代码，并指定价差价格计算公式（如`"A-B"`）。
- `active_symbol`：指定主动腿合约代码。
- `compile_formula=False`：回测时不预编译公式，以支持后续的多进程参数优化。

---

## 执行单次回测

在默认的K线回测模式（`BacktestingMode.BAR`）下，引擎会分别读取数据库中各条腿的K线数据，并按`price_formula`合成价差K线；若采用Tick回测模式（`BacktestingMode.TICK`），则直接读取数据库中录制的`IF-Spread.LOCAL`价差Tick数据：

```python
engine = BacktestingEngine()
engine.set_parameters(
    spread=spread,
    interval="1m",
    start=datetime(2026, 6, 10),
    end=datetime(2026, 11, 10),
    rate=0,
    slippage=0,
    size=300,
    pricetick=0.2,
    capital=1_000_000,
)
engine.add_strategy(StatisticalArbitrageStrategy, {})

engine.load_data()
engine.run_backtesting()
df = engine.calculate_result()
engine.calculate_statistics()
engine.show_chart()

# 打印成交记录
for trade in engine.trades.values():
    print(trade)
```

示例将`rate`和`slippage`设为`0`便于快速验证策略逻辑；评估实际表现时，应结合品种费率与盘口情况填入合理的手续费率和滑点，避免高频策略在忽略成本时出现虚高收益。

---

## 配置参数优化空间

通过`OptimizationSetting`指定优化目标与待搜索的参数范围：

```python
setting = OptimizationSetting()
setting.set_target("sharpe_ratio")
setting.add_parameter("boll_window", 10, 30, 1)
setting.add_parameter("boll_dev", 1, 3, 1)
```

- `set_target`：设置优化目标，可传入`calculate_statistics()`返回字典中的任意数值指标字段（例如`"sharpe_ratio"`、`"total_return"`、`"return_drawdown_ratio"`），完整字段列表见[回测与实盘同构机制及撮合规则](../concepts/backtest_and_livetrading.md)。
- `add_parameter`：依次传入参数名、起始值`start`、结束值`end`和步进`step`。若只想固定某个参数值，可仅传入参数名和固定值，如`setting.add_parameter("boll_dev", 2)`。

---

## 执行多进程参数优化

价差回测引擎同样提供遗传算法（`run_ga_optimization`）与穷举算法（`run_bf_optimization`）两种多进程优化，按目标指标从高到低返回`(参数字典, 目标指标数值, 统计指标字典)`三元组列表：

```python
# 遗传算法优化
engine.run_ga_optimization(setting)

# 穷举算法优化
engine.run_bf_optimization(setting)
```

- `max_workers`与`output`：`max_workers`限制并行进程数（默认`None`）；`output`控制是否打印每组结果（默认`True`）。
- 遗传算法参数：价差回测仅可配置`max_workers`、`ngen`（默认`30`，族群大小默认为`100`）和`output`参数。
- 穷举与遗传算法机制、参数含义与限制及多进程运行注意事项见[回测与实盘同构机制及撮合规则](../concepts/backtest_and_livetrading.md)。
