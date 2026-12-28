from datetime import datetime

import pytest

from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.object import BarData
from vnpy.trader.utility import BarGenerator


def minute(dt: datetime, price: float, volume: float) -> BarData:
    """Build a minute bar with distinct opening and closing prices."""
    return BarData(
        gateway_name="FAKE",
        symbol="rb2410",
        exchange=Exchange.SHFE,
        interval=Interval.MINUTE,
        datetime=dt,
        open_price=price,
        high_price=price + 2,
        low_price=price - 1,
        close_price=price + 1,
        volume=volume,
        turnover=volume * price,
        open_interest=price + 10,
    )


@pytest.mark.parametrize("end", [datetime(2024, 1, 2, 11, 59), datetime(2024, 1, 3, 9, 59)])
def test_hour_bar_after_gap_ending_at_59(end: datetime) -> None:
    """The last minute of a later hour must not be added to an earlier hour."""
    finished: list[BarData] = []
    generator = BarGenerator(finished.append, 1, finished.append, Interval.HOUR)
    generator.update_bar(minute(datetime(2024, 1, 2, 9, 42), 100, 2))
    generator.update_bar(minute(end, 110, 3))

    assert [b.datetime for b in finished] == [datetime(2024, 1, 2, 9), end.replace(minute=0)]
    assert [(b.open_price, b.close_price, b.volume) for b in finished] == [(100, 101, 2), (110, 111, 3)]
    assert [(b.high_price, b.low_price, b.turnover, b.open_interest) for b in finished] == [
        (102, 99, 200, 110),
        (112, 109, 330, 120),
    ]


def test_hour_bar_at_59_completes_without_a_later_minute() -> None:
    """A one-minute hour can start and finish on the same update."""
    finished: list[BarData] = []
    generator = BarGenerator(finished.append, 1, finished.append, Interval.HOUR)
    generator.update_bar(minute(datetime(2024, 1, 2, 9, 59), 100, 1))
    assert [b.datetime for b in finished] == [datetime(2024, 1, 2, 9)]


def test_hour_bar_across_days_with_same_clock_hour() -> None:
    """A missing session end cannot merge two dates into one bar."""
    finished: list[BarData] = []
    generator = BarGenerator(finished.append, 1, finished.append, Interval.HOUR)
    generator.update_bar(minute(datetime(2024, 1, 2, 9, 45), 100, 1))
    generator.update_bar(minute(datetime(2024, 1, 3, 9, 30), 110, 2))
    generator.update_bar(minute(datetime(2024, 1, 3, 9, 59), 120, 3))
    assert [(b.datetime, b.open_price, b.close_price, b.volume) for b in finished] == [
        (datetime(2024, 1, 2, 9), 100, 101, 1),
        (datetime(2024, 1, 3, 9), 110, 121, 5),
    ]
