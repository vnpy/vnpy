# 多因子策略投研教程（`vnpy.alpha`）

下面以[research_workflow_lgb.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/alpha_research/research_workflow_lgb.ipynb)为例，结合内置的截面选股轮动策略`EquityDemoStrategy`（源码位于`vnpy/alpha/strategy/strategies/equity_demo_strategy.py`），介绍使用`vnpy.alpha`完成“数据加载 → 特征计算 → 模型训练 → 预测信号 → 策略回测”全流程的标准做法。

关于`vnpy.alpha`核心组件的设计原理、数据预处理、因子与信号分析以及组合回测等核心概念，请参考[vnpy.alpha多因子投研框架](../concepts/alpha.md)。

---

## 前置条件与数据准备

- 运行环境：Python 3.13，已安装`vnpy`以及多因子投研依赖（可通过`pip install vnpy[alpha]`安装依赖包）。
- 本地行情与成分股数据：本教程以沪深300（`000300.SSE`）历史成分股日线数据为例，运行前需先自行下载数据。可参考仓库同目录下的[download_data_rq.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/alpha_research/download_data_rq.ipynb)（米筐数据服务）或[download_data_xt.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/alpha_research/download_data_xt.ipynb)（迅投数据），将历史行情、指数成分股和合约参数下载并保存到`./lab/csi300`目录的`AlphaLab`工作区中。

> 本示例策略与模型仅用于演示`vnpy.alpha`的投研工作流，不构成任何投资建议。

---

## 1. 准备数据

先创建指向本地数据目录的`AlphaLab`实例，设置本次研究任务的名称、指数代码与时间区间，并加载该时间段内出现过的全部沪深300成分股代码：

```python
import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

# 加载模块
import polars as pl

from vnpy.trader.constant import Interval

from vnpy.alpha import AlphaLab

# 创建数据中心
lab: AlphaLab = AlphaLab("./lab/csi300")

# 设置任务参数
name = "300_lgb"
index_symbol: str = "000300.SSE"
start: str = "2008-01-01"
end: str = "2023-12-31"
interval: Interval = Interval.DAILY
extended_days: int = 100

# 加载所有成分股代码
component_symbols: list[str] = lab.load_component_symbols(index_symbol, start, end)
```

上述数据目录（`./lab/csi300`）并非固定路径，需与此前下载数据时设置的存放目录保持一致；指数代码（`index_symbol`）应与下载时对应，起止时间则需落在已下载数据的范围之内。`name`为自定义的研究任务名称，后续保存和加载数据集、模型及预测信号时均以该名称区分。其中`extended_days = 100`用于在起止日期外额外加载缓冲行情，避免滚动窗口因子和未来收益标签在区间首尾出现缺失。

---

## 2. 特征计算

调用`load_bar_df`函数批量读取成分股行情后，使用内置的`Alpha158`因子数据集定义训练、验证与测试三个时间段，并配置预处理器与历史成分股过滤器：

```python
# 加载模块
from functools import partial

from vnpy.trader.constant import Interval

from vnpy.alpha.dataset import (
    AlphaDataset,
    process_drop_na,
    process_cs_norm
)
from vnpy.alpha.dataset.datasets.alpha_158 import Alpha158

# 加载成分股数据
df: pl.DataFrame = lab.load_bar_df(component_symbols, interval, start, end, extended_days)

# 创建数据集对象
dataset: AlphaDataset = Alpha158(
    df,
    train_period = ("2008-01-01", "2014-12-31"),
    valid_period = ("2015-01-01", "2016-12-31"),
    test_period = ("2017-01-01", "2020-8-31"),
)

# 添加数据预处理器
dataset.add_processor("learn", partial(process_drop_na, names=["label"]))
dataset.add_processor("learn", partial(process_cs_norm, names=["label"], method="zscore"))

# 收集指数成分过滤器
filters: dict[str, list[str]] = lab.load_component_filters(index_symbol, start, end)

# 准备特征和标签数据
dataset.prepare_data(filters, max_workers=6)

# 数据预处理
dataset.process_data()

# 特征表现分析
dataset.show_feature_performance("rsv_5")

# 保存到文件缓存
lab.save_dataset(name, dataset)
```

这一步的几个关键点如下：

- `Alpha158`内置158个量价技术特征，并默认以未来第1个交易日至第3个交易日收盘价收益率（`ts_delay(close, -3) / ts_delay(close, -1) - 1`）作为预测标签`label`。
- `prepare_data`会启用多进程并行计算因子与标签，再根据`filters`仅保留各交易日当时属于沪深300成分股的样本。`max_workers`可根据本机CPU核心数调整。
- 调用`show_feature_performance`函数，查看`rsv_5`因子的整体表现。
- LightGBM可以直接处理特征中的缺失值，因此本例没有对特征做预处理，只针对训练数据添加了两个标签预处理器：训练时需要有明确的未来收益率作为拟合目标，因此先用`process_drop_na`剔除缺少标签的样本，再用`process_cs_norm`按交易日对未来收益率做截面Z-Score标准化。

预处理完成后，调用`save_dataset`函数将数据集保存到本地，供后续模型训练使用。

---

## 3. 模型训练

从`AlphaLab`读取缓存的数据集后，创建`LgbModel`实例并执行拟合训练，训练完成后查看特征重要性并保存模型：

```python
# 加载模块
import numpy as np

from vnpy.alpha import Segment, AlphaDataset, AlphaModel

from vnpy.alpha.model.models.lgb_model import LgbModel

# 从文件缓存加载
dataset: AlphaDataset = lab.load_dataset(name)

# 创建模型对象
model: AlphaModel = LgbModel(seed=42)

# 使用数据集训练模型
model.fit(dataset)

# 查看模型细节
model.detail()

# 保存模型
lab.save_model(name, model)
```

创建模型时传入指定`seed`参数可固定训练过程中的随机数生成，使相同数据与参数下重复训练得到的模型一致，便于实验复现与对比。`LgbModel.fit`会读取`dataset`的训练集（`Segment.TRAIN`）用于拟合模型，并利用验证集（`Segment.VALID`）配合早停机制（默认`early_stopping_rounds=50`）监控过拟合。训练完成后，`model.detail()`会绘制前50个特征的重要性图表，帮助识别在决策树中分裂次数最多（`split`）以及对降低预测误差贡献最大（`gain`）的因子。

---

## 4. 预测信号

模型训练完成后，在样本外测试集（`Segment.TEST`）上生成截面预测得分，拼成包含`datetime`、`vt_symbol`与`signal`三列的信号表并评估信号表现：

```python
model: AlphaModel = lab.load_model(name)

# 用模型在测试集上预测
pre: np.ndarray = model.predict(dataset, Segment.TEST)

# 加载测试集数据
df_t: pl.DataFrame = dataset.fetch_infer(Segment.TEST)

# 合并预测信号列
df_t = df_t.with_columns(pl.Series(pre).alias("signal"))

# 提取信号数据
signal: pl.DataFrame = df_t["datetime", "vt_symbol", "signal"]

# 检查信号绩效
dataset.show_signal_performance(signal)

# 保存信号数据
lab.save_signal(name, signal)
```

`model.predict`会在测试集（`Segment.TEST`）上输出各样本的预测得分，将其与对应的时间和合约代码组合为信号数据并保存到本地，即可供后续策略回测使用。随后调用`show_signal_performance`函数查看测试集信号的整体表现，各图表与指标的具体解读详见[vnpy.alpha多因子投研框架](../concepts/alpha.md)。

---

## 5. 策略回测

### 策略调仓逻辑

准备好测试集的预测信号后，需要借助策略模板将每日的预测得分转化为具体的买卖委托。本例使用的是基于`vnpy.alpha`信号策略模板（`AlphaStrategy`）编写的股票截面多头Top-K轮动示例策略`EquityDemoStrategy`（完整源码见[equity_demo_strategy.py](https://github.com/vnpy/vnpy/blob/master/vnpy/alpha/strategy/strategies/equity_demo_strategy.py)）。

策略每次在`on_bars`回调中收到当日各标的的K线数据时，会读取当期模型预测得分从高到低排序，并按以下规则控制持仓与换手：

- 卖出换仓：先清掉已调出指数成分股的持仓；为避免每天把跌出前`top_k`名的持仓全部清掉而产生极高换手率，策略只从当前持仓与前`top_k`名合并后的尾部选出最多`n_drop`只已有持仓计划卖出，并结合最短持有天数过滤掉刚买入不久的标的。
- 买入建仓：将现有可用资金与卖出预计释放的资金合并，按资金使用比例（`cash_ratio`）等权分配给未持仓中得分最高的新标的，按最小交易单位取整后设定目标持仓，最后调用`execute_trading`函数以收盘价附加一定超价比例（`price_add`）统一发单。

### 运行回测与查看超额收益

从`AlphaLab`加载缓存好的预测信号，配置回测引擎并执行回测：

```python
# 加载模块
import importlib
from datetime import datetime

from vnpy.alpha.strategy import BacktestingEngine

import vnpy.alpha.strategy.strategies.equity_demo_strategy as equity_demo_strategy

# 重载策略类
importlib.reload(equity_demo_strategy)
EquityDemoStrategy = equity_demo_strategy.EquityDemoStrategy

# 从文件加载信号数据
signal = lab.load_signal(name)

# 创建回测引擎对象
engine = BacktestingEngine(lab)

# 设置回测参数
engine.set_parameters(
    vt_symbols=component_symbols,
    interval=Interval.DAILY,
    start=datetime(2017, 1, 1),
    end=datetime(2020, 8, 1),
    capital=100000000
)

# 添加策略实例
setting = {"top_k": 30, "n_drop": 3, "hold_thresh": 3}
engine.add_strategy(EquityDemoStrategy, setting, signal)

# 执行回测任务
engine.load_data()
engine.run_backtesting()
engine.calculate_result()
engine.calculate_statistics()
engine.show_chart()

# 显示超额收益分析结果
engine.show_performance(benchmark_symbol=index_symbol)
```

回测完成后，先通过`show_chart`函数查看策略的回测效果，再通过`show_performance`函数以沪深300指数（`000300.SSE`）为基准，对比组合与指数的收益表现、累计超额收益、换手率及超额收益回撤，各图表的具体分析方法详见[vnpy.alpha多因子投研框架](../concepts/alpha.md)。

---

## 更多示例与延伸阅读

仓库`examples/alpha_research/`目录下还提供了同一工作流的其他组合示例，可直接对照切换模型、因子库或撮合方式：

- [research_workflow_lasso.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/alpha_research/research_workflow_lasso.ipynb)：切换为`LassoModel`，演示对推理数据执行缺失值填充（`process_fill_na`）预处理。
- [research_workflow_mlp.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/alpha_research/research_workflow_mlp.ipynb)：切换为基于PyTorch的`MlpModel`，演示对推理数据执行稳健Z-Score标准化（`process_robust_zscore_norm`）与缺失值填充预处理。
- [research_workflow_alpha101.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/alpha_research/research_workflow_alpha101.ipynb)：切换为`Alpha101`因子数据集。
- [research_workflow_lgb_vwap.ipynb](https://github.com/vnpy/vnpy/blob/master/examples/alpha_research/research_workflow_lgb_vwap.ipynb)：演示在`set_parameters`中传入`fill_price="vwap"`按日内成交均价撮合。

核心机制与接口参考：

- [vnpy.alpha多因子投研框架](../concepts/alpha.md)：了解四大组件的架构分工与设计原理。
- [多因子投研API参考](../api_reference/alpha.md)：查阅全部类、函数、内置因子算子与预处理器的完整签名。
