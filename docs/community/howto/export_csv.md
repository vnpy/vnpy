# 批量导出CSV数据

`DataManager`图形界面每次只能手动导出单个合约的数据。如果需要一次性批量导出本地数据库中多个合约的历史K线，可以通过Python脚本调用`database.get_bar_overview()`与`database.load_bar_data()`来实现。

## 批量导出全部合约K线

以下脚本遍历数据库中已有的全部K线数据汇总（[`BarOverview`](../api_reference/database.md)），按与`DataManager`一致的字段格式与`合约代码_交易所_周期.csv`命名批量导出到指定目录：

```python
import csv
from pathlib import Path

from vnpy.trader.database import BaseDatabase, BarOverview, get_database
from vnpy.trader.object import BarData

FIELDNAMES: list[str] = [
    "symbol",
    "exchange",
    "datetime",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "turnover",
    "open_interest"
]


def save_bars_to_csv(bars: list[BarData], file_path: Path) -> None:
    """将K线列表写入CSV文件"""
    with open(file_path, "w", encoding="utf-8", newline="") as f:
        writer: csv.DictWriter = csv.DictWriter(
            f,
            fieldnames=FIELDNAMES,
            lineterminator="\n"
        )
        writer.writeheader()

        for bar in bars:
            d: dict = {
                "symbol": bar.symbol,
                "exchange": bar.exchange.value,
                "datetime": bar.datetime.strftime("%Y-%m-%d %H:%M:%S"),
                "open": bar.open_price,
                "high": bar.high_price,
                "low": bar.low_price,
                "close": bar.close_price,
                "volume": bar.volume,
                "turnover": bar.turnover,
                "open_interest": bar.open_interest
            }
            writer.writerow(d)


def export_all_bars(output_dir: str) -> None:
    """将数据库中的全部K线数据按合约批量导出为CSV文件"""
    target_path: Path = Path(output_dir)
    target_path.mkdir(parents=True, exist_ok=True)

    database: BaseDatabase = get_database()
    overviews: list[BarOverview] = database.get_bar_overview()

    for overview in overviews:
        bars: list[BarData] = database.load_bar_data(
            symbol=overview.symbol,
            exchange=overview.exchange,
            interval=overview.interval,
            start=overview.start,
            end=overview.end
        )
        if not bars:
            continue

        filename: str = f"{overview.symbol}_{overview.exchange.value}_{overview.interval.value}.csv"
        file_path: Path = target_path / filename
        save_bars_to_csv(bars, file_path)
        print(f"已导出 {len(bars)} 条记录 -> {file_path}")


export_all_bars("exported_bars")
```

---

## 按指定合约列表与时间段导出

若只需导出指定的一批合约与固定时间范围，可复用上面的`save_bars_to_csv`函数，传入`vt_symbols`列表进行批量导出：

```python
from datetime import datetime
from pathlib import Path

from vnpy.trader.constant import Interval
from vnpy.trader.database import BaseDatabase, get_database
from vnpy.trader.object import BarData
from vnpy.trader.utility import extract_vt_symbol


def export_selected_bars(
    vt_symbols: list[str],
    interval: Interval,
    start: datetime,
    end: datetime,
    output_dir: str
) -> None:
    """将指定合约列表在给定时间段内的K线数据批量导出为CSV文件"""
    target_path: Path = Path(output_dir)
    target_path.mkdir(parents=True, exist_ok=True)

    database: BaseDatabase = get_database()

    for vt_symbol in vt_symbols:
        symbol, exchange = extract_vt_symbol(vt_symbol)

        bars: list[BarData] = database.load_bar_data(
            symbol=symbol,
            exchange=exchange,
            interval=interval,
            start=start,
            end=end
        )
        if not bars:
            continue

        file_path: Path = target_path / f"{symbol}_{exchange.value}_{interval.value}.csv"
        save_bars_to_csv(bars, file_path)
        print(f"已导出 {vt_symbol} 共 {len(bars)} 条记录 -> {file_path}")


export_selected_bars(
    vt_symbols=["IF888.CFFEX", "IC888.CFFEX", "IM888.CFFEX"],
    interval=Interval.MINUTE,
    start=datetime(2026, 1, 1),
    end=datetime(2026, 4, 30),
    output_dir="exported_bars"
)
```

示例中的`IF888.CFFEX`、`IC888.CFFEX`、`IM888.CFFEX`为米筐连续合约代码，仅用于示范，实际使用时请根据需求自行调整。
