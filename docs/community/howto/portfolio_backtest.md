# 组合策略回测与优化

下面以[backtesting_demo.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/portfolio_backtesting/backtesting_demo.ipynb)为例，介绍如何使用`vnpy_portfoliostrategy`的`BacktestingEngine`对多合约组合策略进行历史回测与参数优化。

## 加载组件与组合策略

```python
from datetime import datetime

from vnpy_portfoliostrategy import BacktestingEngine
from vnpy.trader.constant import Interval
from vnpy.trader.optimize import OptimizationSetting

from vnpy_portfoliostrategy.strategies.pair_trading_strategy import PairTradingStrategy
```

## 设置多合约回测参数

与单标的CTA回测不同，组合策略回测需要传入合约列表`vt_symbols`，且手续费率`rates`、滑点`slippages`、合约乘数`sizes`、最小价格跳动`priceticks`均以字典形式按合约分别指定：

```python
engine = BacktestingEngine()
engine.set_parameters(
    vt_symbols=["y888.DCE", "p888.DCE"],
    interval=Interval.MINUTE,
    start=datetime(2026, 1, 1),
    end=datetime(2026, 4, 30),
    rates={
        "y888.DCE": 0/10000,
        "p888.DCE": 0/10000
    },
    slippages={
        "y888.DCE": 0,
        "p888.DCE": 0
    },
    sizes={
        "y888.DCE": 10,
        "p888.DCE": 10
    },
    priceticks={
        "y888.DCE": 1,
        "p888.DCE": 1
    },
    capital=1_000_000,
)

setting = {
    "boll_window": 20,
    "boll_dev": 1,
}
engine.add_strategy(PairTradingStrategy, setting)
```

- 示例中的`y888.DCE`、`p888.DCE`为米筐连续合约代码，仅用于示范，实际使用时请根据需求自行调整。
- 交易成本设置：示例将`rates`和`slippages`设为`0`便于快速验证策略逻辑；评估实际表现时，应结合各品种费率与盘口情况填入合理的手续费率和滑点，避免高频策略在忽略成本时出现虚高收益。

---

## 执行回测与查看结果

```python
engine.load_data()
engine.run_backtesting()
df = engine.calculate_result()
engine.calculate_statistics()
engine.show_chart()
```

回测时，引擎会按时间截面将同一时刻有数据的合约K线打包成`bars: dict[str, BarData]`字典，统一推送给策略的`on_bars`回调。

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

组合回测引擎同样提供遗传算法（`run_ga_optimization`）与穷举算法（`run_bf_optimization`）两种多进程优化，按目标指标从高到低返回`(参数字符串, 目标指标数值, 统计指标字典)`三元组列表：

```python
# 遗传算法优化
engine.run_ga_optimization(setting)

# 穷举算法优化
engine.run_bf_optimization(setting)
```

- `max_workers`与`output`：`max_workers`限制并行进程数（默认`None`）；`output`控制是否打印每组结果（默认`True`）。
- 遗传算法参数：组合回测仅可配置`max_workers`、`ngen`（默认`30`，族群大小默认为`100`）和`output`参数。
- 穷举与遗传算法机制、参数含义与限制及多进程运行注意事项见[回测与实盘同构机制及撮合规则](../concepts/backtest_and_livetrading.md)。
