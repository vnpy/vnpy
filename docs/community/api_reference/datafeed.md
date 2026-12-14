# 数据服务接口（`vnpy.trader.datafeed`）

模块路径：`vnpy.trader.datafeed`

---

## `BaseDatafeed`

```python
class BaseDatafeed: ...
```

历史数据服务基类（默认空实现`init`返回`False`，查询方法返回`[]`）。

### 方法

```python
def init(self, output: Callable = print) -> bool
def query_bar_history(self, req: HistoryRequest, output: Callable = print) -> list[BarData]
def query_tick_history(self, req: HistoryRequest, output: Callable = print) -> list[TickData]
```

---

## `get_datafeed`

```python
def get_datafeed() -> BaseDatafeed
```

获取全局数据服务单例（未配置或未安装配置的数据服务模块时返回`BaseDatafeed`空实例）。
