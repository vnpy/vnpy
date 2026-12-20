# 数据库接口（`vnpy.trader.database`）

模块路径：`vnpy.trader.database`

---

## `DB_TZ`与`convert_tz`

```python
DB_TZ: ZoneInfo
def convert_tz(dt: datetime) -> datetime
```

- `DB_TZ`：数据库时区对象（读取自`SETTINGS["database.timezone"]`）。
- `convert_tz`：将带时区的`datetime`转换至`DB_TZ`并去除时区信息以便写入底层数据库。

---

## `BarOverview`

单合约、单周期K线数据的汇总信息对象（`@dataclass`）。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `symbol` | `str` | `""` | 合约代码 |
| `exchange` | `Exchange \| None` | `None` | 交易所枚举 |
| `interval` | `Interval \| None` | `None` | K线周期枚举 |
| `count` | `int` | `0` | 数据总条数 |
| `start` | `datetime \| None` | `None` | 首条记录时间 |
| `end` | `datetime \| None` | `None` | 末条记录时间 |

---

## `TickOverview`

单合约Tick数据的汇总信息对象（`@dataclass`）。

| 字段名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `symbol` | `str` | `""` | 合约代码 |
| `exchange` | `Exchange \| None` | `None` | 交易所枚举 |
| `count` | `int` | `0` | 数据总条数 |
| `start` | `datetime \| None` | `None` | 首条记录时间 |
| `end` | `datetime \| None` | `None` | 末条记录时间 |

---

## `BaseDatabase`

```python
class BaseDatabase(ABC): ...
```

数据库驱动抽象基类。

### 抽象方法

```python
@abstractmethod
def save_bar_data(self, bars: list[BarData], stream: bool = False) -> bool

@abstractmethod
def save_tick_data(self, ticks: list[TickData], stream: bool = False) -> bool

@abstractmethod
def load_bar_data(
    self,
    symbol: str,
    exchange: Exchange,
    interval: Interval,
    start: datetime,
    end: datetime,
) -> list[BarData]

@abstractmethod
def load_tick_data(
    self,
    symbol: str,
    exchange: Exchange,
    start: datetime,
    end: datetime,
) -> list[TickData]

@abstractmethod
def delete_bar_data(
    self,
    symbol: str,
    exchange: Exchange,
    interval: Interval,
) -> int

@abstractmethod
def delete_tick_data(
    self,
    symbol: str,
    exchange: Exchange,
) -> int

@abstractmethod
def get_bar_overview(self) -> list[BarOverview]

@abstractmethod
def get_tick_overview(self) -> list[TickOverview]
```

- `save_bar_data` / `save_tick_data`：批量写入K线或Tick列表；当`stream=True`（如实盘录制）时仅增量更新汇总表的结束时间与条数，无需重新统计该合约在数据库中的全部记录数。
- `delete_bar_data` / `delete_tick_data`：删除该合约（及周期）下的全部数据并返回删除条数。

---

## `get_database`

```python
def get_database() -> BaseDatabase
```

获取全局数据库单例（未安装所配置的数据库模块时回退加载默认的`vnpy_sqlite`）。
