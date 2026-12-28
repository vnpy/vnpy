# 多因子投研（`vnpy.alpha`）

模块路径：`vnpy.alpha`、`vnpy.alpha.lab`、`vnpy.alpha.dataset`、`vnpy.alpha.model`、`vnpy.alpha.strategy`

---

## `AlphaLab`

```python
class AlphaLab:
    def __init__(self, lab_path: str) -> None: ...
```

本地投研数据与实验产物管理中心，初始化时在`lab_path`下自动创建`daily`、`minute`、`component`、`dataset`、`model`、`signal`子目录，首次调用`add_contract_setting`时写入`contract.json`。

### 行情、成分股与合约配置

```python
def save_bar_data(self, bars: list[BarData]) -> None
def load_bar_data(
    self,
    vt_symbol: str,
    interval: Interval | str,
    start: datetime | str,
    end: datetime | str,
) -> list[BarData]
def load_bar_df(
    self,
    vt_symbols: list[str],
    interval: Interval | str,
    start: datetime | str,
    end: datetime | str,
    extended_days: int,
) -> pl.DataFrame | None
def save_component_data(self, index_symbol: str, index_components: dict[str, list[str]]) -> None
def load_component_data(
    self,
    index_symbol: str,
    start: datetime | str,
    end: datetime | str,
) -> dict[datetime, list[str]]
def load_component_symbols(
    self,
    index_symbol: str,
    start: datetime | str,
    end: datetime | str,
) -> list[str]
def load_component_filters(
    self,
    index_symbol: str,
    start: datetime | str,
    end: datetime | str,
) -> dict[str, list[tuple[datetime, datetime]]]
def add_contract_setting(
    self,
    vt_symbol: str,
    long_rate: float,
    short_rate: float,
    size: float,
    pricetick: float,
) -> None
def load_contract_setttings(self) -> dict
```

- `save_bar_data` / `load_bar_data`：仅支持`Interval.DAILY`与`Interval.MINUTE`，按合约保存或读取Parquet文件（重复写入时自动合并、按时间去重并排序）。
- `load_bar_df`：批量加载多合约行情并合并为Polars `DataFrame`，向前扩展`extended_days`天、向后扩展`extended_days // 10`天，自动计算`vwap`、按各合约首日收盘价归一化OHLC并将停牌零值转为`NaN`。
- `load_component_symbols` / `load_component_filters`：分别返回时间段内出现过的全部成分股代码列表，以及每只股票作为成分股的连续起止时间区间字典（供`AlphaDataset.prepare_data`过滤使用）。

### 数据集、模型与信号持久化

```python
def save_dataset(self, name: str, dataset: AlphaDataset) -> None
def load_dataset(self, name: str) -> AlphaDataset | None
def remove_dataset(self, name: str) -> bool
def list_all_datasets(self) -> list[str]

def save_model(self, name: str, model: AlphaModel) -> None
def load_model(self, name: str) -> AlphaModel | None
def remove_model(self, name: str) -> bool
def list_all_models(self) -> list[str]

def save_signal(self, name: str, signal: pl.DataFrame) -> None
def load_signal(self, name: str) -> pl.DataFrame | None
def remove_signal(self, name: str) -> bool
def list_all_signals(self) -> list[str]
```

- 数据集与模型以Pickle文件（`.pkl`）保存，信号以Parquet文件（`.parquet`）保存。

---

## `AlphaDataset`与内置数据集

### `Segment`

```python
class Segment(Enum):
    TRAIN = 1
    VALID = 2
    TEST = 3
```

### `AlphaDataset`

```python
class AlphaDataset:
    def __init__(
        self,
        df: pl.DataFrame,
        train_period: tuple[str, str],
        valid_period: tuple[str, str],
        test_period: tuple[str, str],
        process_type: str = "append",
    ) -> None: ...
```

| 参数名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `df` | `pl.DataFrame` | 必填 | 包含`datetime`、`vt_symbol`及行情列的原始数据表 |
| `train_period` | `tuple[str, str]` | 必填 | 训练集起止日期 |
| `valid_period` | `tuple[str, str]` | 必填 | 验证集起止日期 |
| `test_period` | `tuple[str, str]` | 必填 | 测试集起止日期 |
| `process_type` | `str` | `"append"` | 预处理模式：`"append"`表示`learn`预处理器承接`infer`结果，其余值表示两者独立基于`raw_df`处理 |

#### 核心方法

```python
def add_feature(
    self,
    name: str,
    expression: str | pl.expr.expr.Expr | None = None,
    result: pl.DataFrame | None = None,
) -> None
def set_label(self, expression: str) -> None
def add_processor(self, task: str, processor: Callable[[pl.DataFrame], None]) -> None
def prepare_data(self, filters: dict | None = None, max_workers: int | None = None) -> None
def process_data(self) -> None
def fetch_raw(self, segment: Segment) -> pl.DataFrame
def fetch_infer(self, segment: Segment) -> pl.DataFrame
def fetch_learn(self, segment: Segment) -> pl.DataFrame
def show_feature_performance(self, name: str) -> None
def show_signal_performance(self, signal: pl.DataFrame) -> None
```

- `add_feature`：`expression`与`result`二选一；`result`须包含`datetime`、`vt_symbol`与`data`列。
- `add_processor`：`task`为`"infer"`时添加到推理预处理器列表，否则添加到训练预处理器列表。
- `prepare_data`：按表达式数量限制进程数，每个子进程只接收一次输入表。仅有预计算特征时跳过进程池。合并特征并按`filters`筛选成分股区间，生成`raw_df`。
- `show_feature_performance` / `show_signal_performance`：分别对数据集中的单个特征（按`name`指定）或外部传入的预测信号（`signal`）计算绩效指标并绘制交互式图表，展示分组收益、Rank IC、分位换手率与稳定性等指标。

> 注意：`add_feature`与`set_label`支持的字符串因子表达式仅面向本地受信用户自行编写与执行，不应直接执行来自Web请求、开放API、远程配置或其他不可信来源的未校验表达式；如需接收外部输入，应由业务系统先做白名单限制、表达式校验、人工审核或隔离执行。

### 内置数据集类

```python
from vnpy.alpha.dataset.datasets.alpha_158 import Alpha158
from vnpy.alpha.dataset.datasets.alpha_101 import Alpha101
```

两者均继承自`AlphaDataset`，构造参数为`(df, train_period, valid_period, test_period)`，默认均设置未来收益率标签`ts_delay(close, -3) / ts_delay(close, -1) - 1`。其中`Alpha158`内置158个量价因子，`Alpha101`内置82个量价因子。

### 工具函数

```python
def register_functions(functions: list[Callable]) -> None
def to_datetime(arg: datetime | str) -> datetime
```

- `register_functions`：按函数名注册自定义因子算子，供`add_feature`和`set_label`的字符串表达式调用。`prepare_data`使用`spawn`子进程，即使`max_workers=1`也需要将算子定义在子进程可导入的模块顶层。在Notebook中，请将算子写入独立的`.py`文件，导入后再注册。
- `to_datetime`：将`"YYYY-MM-DD"`或`"YYYYMMDD"`字符串转为`datetime`对象。

---

## 数据预处理器（`vnpy.alpha.dataset.processor`）

```python
def process_drop_na(df: pl.DataFrame, names: list[str] | None = None) -> pl.DataFrame
def process_fill_na(df: pl.DataFrame, fill_value: float, fill_label: bool = True) -> pl.DataFrame
def process_cs_fill_na(df: pl.DataFrame, names: list[str] | None = None) -> pl.DataFrame
def process_replace_inf(df: pl.DataFrame) -> pl.DataFrame
def process_drop_feature(df: pl.DataFrame, names: list[str]) -> pl.DataFrame
def process_cs_norm(df: pl.DataFrame, method: str, names: list[str] | None = None) -> pl.DataFrame
def process_cs_rank_norm(df: pl.DataFrame, names: list[str]) -> pl.DataFrame
def process_ts_norm(
    df: pl.DataFrame,
    fit_start_time: datetime | str | None = None,
    fit_end_time: datetime | str | None = None,
    names: list[str] | None = None,
) -> pl.DataFrame
def process_robust_zscore_norm(
    df: pl.DataFrame,
    fit_start_time: datetime | str | None = None,
    fit_end_time: datetime | str | None = None,
    clip_outlier: bool = True,
) -> pl.DataFrame
```

| 函数 | 说明 |
| --- | --- |
| `process_drop_na` | 删除指定列包含缺失值的样本行（默认仅检查特征列，不含标签列；删除缺失标签需显式传入`names=["label"]`） |
| `process_fill_na` | 用固定值`fill_value`填充缺失值（`fill_label=False`时不填充标签列） |
| `process_cs_fill_na` | 按时间截面均值填充指定列的缺失值 |
| `process_replace_inf` | 对前两列以外的每一列（包括标签），用同一时刻的有限值均值替换正负无穷。没有有限值时填入 `null`，原有 NaN 和 `null` 保持不变 |
| `process_drop_feature` | 删除指定名称的特征列 |
| `process_cs_norm` | 按时间截面标准化（`method`支持`"zscore"`与`"robust"`） |
| `process_cs_rank_norm` | 按时间截面逐列排名，并列取平均名次，分母为该列非缺失样本数。NaN 和 `null` 不参与排名 |
| `process_ts_norm` | 基于指定时间段统计均值与标准差，对指定列做时序Z-Score标准化（默认仅处理特征列，不含标签列；处理标签列需显式传入`names=["label"]`） |
| `process_robust_zscore_norm` | 基于指定时间段中位数与MAD做稳健Z-Score标准化，`clip_outlier=True`时截断`[-3, 3]`之外的极值 |

---

## 内置因子表达式算子

以下算子可在`AlphaDataset.add_feature`与`set_label`的字符串表达式中直接使用（特征参数均为`DataProxy`）：

### 时序算子（`vnpy.alpha.dataset.ts_function`）

```python
ts_delay(feature, window)            # 滞后window期的值（负数为未来值）
ts_delta(feature, window)            # 当前值与window期前的差值
ts_min(feature, window)              # 滚动窗口最小值
ts_max(feature, window)              # 滚动窗口最大值
ts_argmax(feature, window)           # 滚动窗口最大值位置
ts_argmin(feature, window)           # 滚动窗口最小值位置
ts_rank(feature, window)             # 滚动窗口内当前值的分位排名
ts_sum(feature, window)              # 滚动窗口求和
ts_mean(feature, window)             # 滚动窗口均值
ts_std(feature, window)              # 滚动窗口标准差
ts_product(feature, window)          # 滚动窗口连乘
ts_quantile(feature, window, quantile)  # 滚动窗口分位数
ts_slope(feature, window)            # 滚动窗口线性回归斜率
ts_rsquare(feature, window)          # 滚动窗口线性回归R²
ts_resi(feature, window)             # 滚动窗口线性回归残差
ts_corr(feature1, feature2, window)  # 滚动窗口相关系数
ts_cov(feature1, feature2, window)   # 滚动窗口协方差
ts_decay_linear(feature, window)     # 线性衰减加权平均
ts_less(feature1, feature2)          # 逐元素取较小值
ts_greater(feature1, feature2)       # 逐元素取较大值
ts_log(feature)                      # 自然对数
ts_abs(feature)                      # 绝对值
```

`ts_cov`按`datetime`和`vt_symbol`一一配对，保留第一个特征的行序。每个特征的键必须唯一。按合约在最近`window`行内计算总体协方差（`ddof=0`），只使用两列均为有限值的观测。有效配对不足两组时返回`null`，窗口为1时一组即可。样本充足且任一列为常量时返回0。

### 截面算子（`vnpy.alpha.dataset.cs_function`）

```python
cs_rank(feature)    # 截面百分比排名
cs_mean(feature)    # 截面均值
cs_std(feature)     # 截面标准差
cs_sum(feature)     # 截面求和
cs_scale(feature)   # 按截面绝对值之和缩放
```

### 数学与技术指标算子（`math_function` / `ta_function`）

```python
# vnpy.alpha.dataset.math_function
less(feature1, feature2)                            # 逐元素取较小值
greater(feature1, feature2)                         # 逐元素取较大值
log(feature)                                        # 自然对数
abs(feature)                                        # 绝对值
sign(feature)                                       # 符号函数
pow1(base, exponent)                                # 幂运算（标量指数，兼容负底数）
pow2(base, exponent)                                # 幂运算（特征指数）
quesval(threshold, feature1, feature2, feature3)    # 条件选择（标量阈值）
quesval2(threshold, feature1, feature2, feature3)   # 条件选择（特征阈值）

# vnpy.alpha.dataset.ta_function
ta_rsi(close, window)                               # 按合约计算RSI指标
ta_atr(high, low, close, window)                    # 按合约计算ATR指标
```

---

## `AlphaModel`与内置模型

```python
class AlphaModel(metaclass=ABCMeta):
    @abstractmethod
    def fit(self, dataset: AlphaDataset) -> None: ...

    @abstractmethod
    def predict(self, dataset: AlphaDataset, segment: Segment) -> np.ndarray: ...

    def detail(self) -> Any: ...
```

### `LassoModel`

```python
from vnpy.alpha.model.models.lasso_model import LassoModel

class LassoModel(AlphaModel):
    def __init__(
        self,
        alpha: float = 0.0005,
        max_iter: int = 1000,
        random_state: int | None = None,
    ) -> None: ...
```

基于`scikit-learn`的L1正则线性回归模型。

### `LgbModel`

```python
from vnpy.alpha.model.models.lgb_model import LgbModel

class LgbModel(AlphaModel):
    def __init__(
        self,
        learning_rate: float = 0.1,
        num_leaves: int = 31,
        num_boost_round: int = 1000,
        early_stopping_rounds: int = 50,
        log_evaluation_period: int = 1,
        seed: int | None = None,
    ) -> None: ...
```

基于`LightGBM`的梯度提升树模型。

### `MlpModel`

```python
from vnpy.alpha.model.models.mlp_model import MlpModel

class MlpModel(AlphaModel):
    def __init__(
        self,
        input_size: int,
        hidden_sizes: tuple[int] = (256,),
        lr: float = 0.001,
        n_epochs: int = 300,
        batch_size: int = 2000,
        early_stop_rounds: int = 50,
        eval_steps: int = 20,
        optimizer: Literal["sgd", "adam"] = "adam",
        weight_decay: float = 0.0,
        device: str = "cpu",
        seed: int | None = None,
    ) -> None: ...
```

基于`PyTorch`的多层感知机模型。

---

## `AlphaStrategy`

```python
class AlphaStrategy(metaclass=ABCMeta):
    def __init__(
        self,
        strategy_engine: BacktestingEngine,
        strategy_name: str,
        vt_symbols: list[str],
        setting: dict,
    ) -> None: ...
```

### 回调函数

```python
@abstractmethod
def on_init(self) -> None
@abstractmethod
def on_bars(self, bars: dict[str, BarData]) -> None
@abstractmethod
def on_trade(self, trade: TradeData) -> None
```

### 信号、持仓与调仓方法

```python
def get_signal(self) -> pl.DataFrame
def get_pos(self, vt_symbol: str) -> float
def get_target(self, vt_symbol: str) -> float
def set_target(self, vt_symbol: str, target: float) -> None
def execute_trading(self, bars: dict[str, BarData], price_add: float) -> None
def buy(self, vt_symbol: str, price: float, volume: float) -> list[str]
def sell(self, vt_symbol: str, price: float, volume: float) -> list[str]
def short(self, vt_symbol: str, price: float, volume: float) -> list[str]
def cover(self, vt_symbol: str, price: float, volume: float) -> list[str]
def send_order(
    self,
    vt_symbol: str,
    direction: Direction,
    offset: Offset,
    price: float,
    volume: float,
) -> list[str]
def cancel_order(self, vt_orderid: str) -> None
def cancel_all(self) -> None
def get_cash_available(self) -> float
def get_holding_value(self) -> float
def get_portfolio_value(self) -> float
def get_cash(self) -> float
def write_log(self, msg: str) -> None
```

- `execute_trading`：先撤销全部活动委托，再针对当期有K线的合约计算目标持仓与当前持仓之差，按`close_price * (1 ± price_add)`自动拆分平仓与开仓委托发出。

---

## `BacktestingEngine`

```python
from vnpy.alpha.strategy import BacktestingEngine

class BacktestingEngine:
    def __init__(self, lab: AlphaLab) -> None: ...
```

### 核心方法

```python
def set_parameters(
    self,
    vt_symbols: list[str],
    interval: Interval,
    start: datetime,
    end: datetime,
    capital: int = 1_000_000,
    risk_free: float = 0,
    annual_days: int = 240,
    fill_price: str = "open",
) -> None
def add_strategy(self, strategy_class: type, setting: dict, signal_df: pl.DataFrame) -> None
def load_data(self) -> None
def run_backtesting(self) -> None
def calculate_result(self) -> pl.DataFrame | None
def calculate_statistics(self) -> dict
def show_chart(self) -> None
def show_performance(self, benchmark_symbol: str) -> None
def get_all_trades(self) -> list[TradeData]
def get_all_orders(self) -> list[OrderData]
def get_all_daily_results(self) -> list[PortfolioDailyResult]
def get_cash_available(self) -> float
def get_holding_value(self) -> float
```

- `fill_price`：撮合成交价模式，默认`"open"`（按开盘价优先限价撮合），设为`"vwap"`时按当根K线`turnover / volume`结算（成交量为0时回退至收盘价）。
- `calculate_statistics`：首日收益和回撤以初始资金为基准。仅有一个交易日时，收益标准差和夏普比率记为 0。没有回撤时，收益回撤比记为 0。
- `show_performance`：传入基准指数本地代码（如`"000300.SSE"`），绘制收益对比（`Return`）、超额收益（`Alpha`）、换手率（`Turnover`）及两张超额收益回撤图（`Alpha Drawdown`和`Alpha Drawdown with Cost`）。
  策略收益和换手率以日初资金为分母，首日使用初始资金。收益曲线按日收益率累加，`Strategy`使用手续费前盈亏，`Strategy with Cost`扣除一次手续费。基准以首个收盘价为起点，首日基准收益为0。超额收益回撤从初始值0开始计算。
