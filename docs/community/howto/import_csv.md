# 导入美股分钟线 CSV

[DataManager](../app/data_manager.md#导入数据) 会按所选时区解释 CSV 中的时间。若行情接口返回 UTC 时间，直接去掉末尾的 `Z` 再按本机时区导入，K 线就会偏移。可以统一输出 UTC 时间，在导入时也选择 `UTC`，这样不必手动计算夏令时偏移。

## 生成单个交易日的 CSV

下面以 [SoSoValue](https://sosovalue.com/developer) 的 [V3 分钟线接口](https://sosovalue.com/developer/docs/reference/v3-listing-candles) 为例。先在本机设置环境变量 `SOSO_API_KEY`，密钥需有相应历史行情权限。以下 Python 3.11+ 示例只取 AAPL 一个已结束交易日的常规时段、不复权数据。换用其他行情源时，保留相同的 CSV 表头和时间约定即可。

```python
import csv
import json
import os
from datetime import UTC, datetime
from http.client import HTTPSConnection
from math import isfinite
from urllib.parse import urlencode

day = "2026-06-26"
query = urlencode({
    "interval": "1m", "session": "regular", "adjust": "unadjusted",
    "from": day, "to": day, "order": "asc", "limit": 500,
})
connection = HTTPSConnection("openapi.sosovalue.com", timeout=15)
try:
    connection.request(
        "GET", f"/openapi/v3/listings/AAPL.US/candles?{query}",
        headers={"x-soso-api-key": os.environ["SOSO_API_KEY"]},
    )
    response = connection.getresponse()
    if response.status != 200:
        raise RuntimeError(f"HTTP {response.status}")
    payload = json.load(response)
finally:
    connection.close()

if str(payload["code"]) != "0" or payload.get("warnings"):
    raise ValueError("Check the API response and data permissions")
paging = payload.get("pagination") or {}
if paging.get("next_cursor") or paging.get("has_more"):
    raise ValueError("Incomplete response: shorten the time range")

fields = ("open", "high", "low", "close", "volume")
rows: list[tuple[str, float, float, float, float, float]] = []
for bar in payload["data"]["candles"]:
    if bar.get("provisional"):
        continue
    start = datetime.fromisoformat(bar["bar_start_at"].replace("Z", "+00:00"))
    if start.tzinfo is None or start.second or start.microsecond or bar["trade_date"] != day:
        raise ValueError("Expected a minute start in the requested session")
    stamp = start.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")
    if rows and stamp <= rows[-1][0]:
        raise ValueError("Duplicate or out-of-order minute")
    values = [float(bar[field]) for field in fields]
    open_, high, low, close, volume = values
    if not all(map(isfinite, values)) or volume < 0:
        raise ValueError("Invalid price or volume")
    if not (0 < low <= open_ <= high and low <= close <= high):
        raise ValueError("Invalid OHLC range")
    rows.append((stamp, open_, high, low, close, volume))

if not rows:
    raise ValueError("No completed bars for this session")

with open(f"AAPL_{day}.csv", "x", newline="", encoding="utf-8") as output:
    writer = csv.writer(output)
    writer.writerow(("datetime", *fields))
    writer.writerows(rows)

print(len(rows), rows[0][0], rows[-1][0])
```

## 在 DataManager 中导入

选择生成的文件，合约代码填 `AAPL`，交易所选 `NASDAQ`，周期选 `MINUTE`，时间戳时区选 `UTC`。保留默认时间格式 `%Y-%m-%d %H:%M:%S` 和对应表头，成交额与持仓量两栏留空。

导入前核对行数和首尾时间。例如纽约夏令时 09:30 对应 UTC 13:30，冬令时 09:30 对应 UTC 14:30。脚本以每根 K 线的起始时间为准，跳过未定稿的数据，不会为缺失的分钟补零。导入后可在 `AAPL.NASDAQ` 下查看，注意数据库显示时区可能与 CSV 不同。
