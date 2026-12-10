# 工具函数与序列容器（`vnpy.trader.utility`）

模块路径：`vnpy.trader.utility`

---

## 路径常量与工具函数

### 目录常量

```python
TRADER_DIR: Path
TEMP_DIR: Path
```

模块导入时自动定位运行工作目录与配置缓存目录，并将`str(TRADER_DIR)`加入`sys.path`：
- 若启动时的当前工作目录（`Path.cwd()`）下已存在`.vntrader`文件夹，则`TRADER_DIR`取当前工作目录，`TEMP_DIR`为其下的`.vntrader`（可用于单机多目录隔离运行）；
- 否则`TRADER_DIR`取系统用户主目录（`Path.home()`），并在主目录下自动创建`.vntrader`文件夹作为`TEMP_DIR`。

### 代码解析、路径与JSON函数

```python
def extract_vt_symbol(vt_symbol: str) -> tuple[str, Exchange]
def generate_vt_symbol(symbol: str, exchange: Exchange) -> str
def get_file_path(filename: str) -> Path
def get_folder_path(folder_name: str) -> Path
def get_icon_path(filepath: str, ico_name: str) -> str
def load_json(filename: str) -> dict
def save_json(filename: str, data: dict) -> None
```

- `get_file_path` / `get_folder_path` / `load_json` / `save_json`：均基于`TEMP_DIR`（`.vntrader`）拼接路径；`load_json`在目标文件不存在时自动创建空文件并返回`{}`。

### 数值取整与辅助函数

```python
def round_to(value: float, target: float) -> float
def floor_to(value: float, target: float) -> float
def ceil_to(value: float, target: float) -> float
def get_digits(value: float) -> int
def virtual(func: Callable) -> Callable
```

- `round_to` / `floor_to` / `ceil_to`：按最小变动单位`target`执行十进制四舍五入、向下取整或向上取整。

---

## `BarGenerator`

```python
class BarGenerator:
    def __init__(
        self,
        on_bar: Callable,
        window: int = 0,
        on_window_bar: Callable | None = None,
        interval: Interval = Interval.MINUTE,
        daily_end: time | None = None,
    ) -> None: ...
```

两级K线合成器（Tick合成1分钟线，1分钟线合成多分钟、小时或日线）。

### 构造参数

| 参数名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `on_bar` | `Callable[[BarData], None]` | 必填 | 1分钟K线合成完毕时的回调函数 |
| `window` | `int` | `0` | 二级合成周期窗口大小（合成N分钟线时必须能整除60：2, 3, 5, 6, 10, 15, 20, 30） |
| `on_window_bar` | `Callable[[BarData], None] \| None` | `None` | 二级多周期K线合成完毕时的回调函数 |
| `interval` | `Interval` | `Interval.MINUTE` | 二级合成周期单位（`Interval.MINUTE` / `HOUR` / `DAILY`） |
| `daily_end` | `time \| None` | `None` | 当`interval == Interval.DAILY`时必填的每日收盘最后一根1分钟K线时间（如国内15:00收盘传`time(14, 59)`；未传时抛出`RuntimeError`） |

### 方法

```python
def update_tick(self, tick: TickData) -> None
def update_bar(self, bar: BarData) -> None
def update_bar_minute_window(self, bar: BarData) -> None
def update_bar_hour_window(self, bar: BarData) -> None
def on_hour_bar(self, bar: BarData) -> None
def update_bar_daily_window(self, bar: BarData) -> None
def generate(self) -> BarData | None
```

- `generate`：强制完成当前未走完的1分钟K线并立即触发`on_bar`。

---

## `ArrayManager`

```python
class ArrayManager:
    def __init__(self, size: int = 100) -> None: ...
```

固定长度`numpy.ndarray`滑动窗口容器与`TA-Lib`技术指标计算器。

### 属性

| 属性名 | 类型 | 说明 |
| --- | --- | --- |
| `count` | `int` | 已推入的K线累计数量（初始为`0`） |
| `size` | `int` | 滑动窗口数组长度（默认`100`） |
| `inited` | `bool` | 是否已完成初始化（`count >= size`时为`True`） |
| `open` / `high` / `low` / `close` | `np.ndarray` | 开、高、低、收价格一维数组（长度为`size`）|
| `volume` / `turnover` / `open_interest` | `np.ndarray` | 成交量、成交额、持仓量一维数组（长度为`size`）|

### 方法

所有指标方法均支持关键字参数`array: bool = False`：
- 当`array=False`（默认）时，只返回最新一根K线的计算结果（单值指标返回`float`，多值指标如`boll`/`macd`返回`tuple[float, ...]`）；
- 当`array=True`时，返回完整的历史结果数组（`np.ndarray`或`tuple[np.ndarray, ...]`）。

```python
def update_bar(self, bar: BarData) -> None

def sma(self, n: int, array: bool = False) -> float | np.ndarray
def ema(self, n: int, array: bool = False) -> float | np.ndarray
def kama(self, n: int, array: bool = False) -> float | np.ndarray
def wma(self, n: int, array: bool = False) -> float | np.ndarray
def apo(self, fast_period: int, slow_period: int, matype: int = 0, array: bool = False) -> float | np.ndarray
def cmo(self, n: int, array: bool = False) -> float | np.ndarray
def mom(self, n: int, array: bool = False) -> float | np.ndarray
def ppo(self, fast_period: int, slow_period: int, matype: int = 0, array: bool = False) -> float | np.ndarray
def roc(self, n: int, array: bool = False) -> float | np.ndarray
def rocr(self, n: int, array: bool = False) -> float | np.ndarray
def rocp(self, n: int, array: bool = False) -> float | np.ndarray
def rocr_100(self, n: int, array: bool = False) -> float | np.ndarray
def trix(self, n: int, array: bool = False) -> float | np.ndarray
def std(self, n: int, nbdev: int = 1, array: bool = False) -> float | np.ndarray
def obv(self, array: bool = False) -> float | np.ndarray
def cci(self, n: int, array: bool = False) -> float | np.ndarray
def atr(self, n: int, array: bool = False) -> float | np.ndarray
def natr(self, n: int, array: bool = False) -> float | np.ndarray
def trange(self, array: bool = False) -> float | np.ndarray
def rsi(self, n: int, array: bool = False) -> float | np.ndarray
def macd(
    self,
    fast_period: int,
    slow_period: int,
    signal_period: int,
    array: bool = False,
) -> tuple[float, float, float] | tuple[np.ndarray, np.ndarray, np.ndarray]
def adx(self, n: int, array: bool = False) -> float | np.ndarray
def adxr(self, n: int, array: bool = False) -> float | np.ndarray
def dx(self, n: int, array: bool = False) -> float | np.ndarray
def minus_di(self, n: int, array: bool = False) -> float | np.ndarray
def plus_di(self, n: int, array: bool = False) -> float | np.ndarray
def willr(self, n: int, array: bool = False) -> float | np.ndarray
def ultosc(
    self,
    time_period1: int = 7,
    time_period2: int = 14,
    time_period3: int = 28,
    array: bool = False,
) -> float | np.ndarray
def boll(self, n: int, dev: float, array: bool = False) -> tuple[float, float] | tuple[np.ndarray, np.ndarray]
def keltner(self, n: int, dev: float, array: bool = False) -> tuple[float, float] | tuple[np.ndarray, np.ndarray]
def donchian(self, n: int, array: bool = False) -> tuple[float, float] | tuple[np.ndarray, np.ndarray]
def aroon(self, n: int, array: bool = False) -> tuple[float, float] | tuple[np.ndarray, np.ndarray]
def aroonosc(self, n: int, array: bool = False) -> float | np.ndarray
def minus_dm(self, n: int, array: bool = False) -> float | np.ndarray
def plus_dm(self, n: int, array: bool = False) -> float | np.ndarray
def mfi(self, n: int, array: bool = False) -> float | np.ndarray
def ad(self, array: bool = False) -> float | np.ndarray
def adosc(self, fast_period: int, slow_period: int, array: bool = False) -> float | np.ndarray
def bop(self, array: bool = False) -> float | np.ndarray
def stoch(
    self,
    fastk_period: int,
    slowk_period: int,
    slowk_matype: int,
    slowd_period: int,
    slowd_matype: int,
    array: bool = False,
) -> tuple[float, float] | tuple[np.ndarray, np.ndarray]
def sar(self, acceleration: float, maximum: float, array: bool = False) -> float | np.ndarray
```
