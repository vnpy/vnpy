# CTA策略回测与优化

下面以[backtesting_demo.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/cta_backtesting/backtesting_demo.ipynb)为例，介绍如何使用`vnpy_ctastrategy`的`BacktestingEngine`对CTA策略进行历史回测与参数优化。

## 加载组件与内置策略

```python
from datetime import datetime

from vnpy.trader.optimize import OptimizationSetting
from vnpy_ctastrategy.backtesting import BacktestingEngine
from vnpy_ctastrategy.strategies.atr_rsi_strategy import AtrRsiStrategy
```

## 单次历史回测

创建`BacktestingEngine`实例，配置回测合约、时间范围及交易成本参数，挂载内置的`AtrRsiStrategy`并运行回测：

```python
engine = BacktestingEngine()
engine.set_parameters(
    vt_symbol="IF888.CFFEX",
    interval="1m",
    start=datetime(2026, 1, 1),
    end=datetime(2026, 4, 30),
    rate=0.3/10000,
    slippage=0.2,
    size=300,
    pricetick=0.2,
    capital=1_000_000,
)
engine.add_strategy(AtrRsiStrategy, {})

engine.load_data()
engine.run_backtesting()
df = engine.calculate_result()
engine.calculate_statistics()
engine.show_chart()
```

- 示例中的`IF888.CFFEX`为米筐连续合约代码，仅用于示范，实际使用时请根据需求自行调整。
- 交易成本设置：开发初期可以先将`rate`和`slippage`设为`0`快速验证策略逻辑；评估实际表现时，应结合品种费率与盘口情况填入合理的手续费率和滑点，避免高频策略在忽略成本时出现虚高收益。
- `add_strategy(AtrRsiStrategy, {})`第二个参数为策略参数字典；传入空字典`{}`时使用策略类定义的默认参数，传入如`{"atr_length": 20}`则覆盖对应参数。
- `show_chart()`使用Plotly绘制账户净值、净值回撤、每日盈亏和盈亏分布四张子图。
- 单次回测完成后，可通过`engine.get_all_trades()`、`engine.get_all_orders()`、`engine.get_all_daily_results()`提取全部成交记录、限价委托和每日盈亏结果，用于自定义分析。

---

## 配置参数优化空间

通过`OptimizationSetting`指定优化目标与待搜索的参数范围：

```python
setting = OptimizationSetting()
setting.set_target("sharpe_ratio")
setting.add_parameter("atr_length", 25, 27, 1)
setting.add_parameter("atr_ma_length", 10, 30, 10)
```

- `set_target`：设置优化目标，可传入`calculate_statistics()`返回字典中的任意数值指标字段（例如`"sharpe_ratio"`、`"ewm_sharpe"`、`"rgr_ratio"`、`"total_return"`、`"return_drawdown_ratio"`），完整字段列表见[回测与实盘同构机制及撮合规则](../concepts/backtest_and_livetrading.md)。
- `add_parameter`：依次传入参数名、起始值`start`、结束值`end`和步进`step`。若只想固定某个参数值，可仅传入参数名和固定值，如`setting.add_parameter("rsi_length", 14)`。

---

## 执行多进程参数优化

CTA回测引擎提供遗传算法（`run_ga_optimization`）与穷举算法（`run_bf_optimization`）两种多进程优化，按目标指标从高到低返回`(参数字典, 目标指标数值, 统计指标字典)`三元组列表：

```python
# 遗传算法优化
engine.run_ga_optimization(setting)

# 穷举算法优化
engine.run_bf_optimization(setting)
```

- `max_workers`与`output`：`max_workers`限制并行进程数（默认`None`）；`output`控制是否打印每组结果（默认`True`）。
- 遗传算法参数：默认`pop_size=100`、`ngen=30`，还可通过`mu`、`lambda_`、`cxpb`、`mutpb`、`indpb`等参数进行调整。
- 穷举与遗传算法机制、参数含义与限制及多进程运行注意事项见[回测与实盘同构机制及撮合规则](../concepts/backtest_and_livetrading.md)。
