from datetime import datetime

import pytest

from vnpy.trader.constant import Exchange
from vnpy.trader.object import BarData


def make_bar(day: int, price: float) -> BarData:
    """Build a daily bar with distinct lows, highs and volumes."""
    return BarData(
        gateway_name="TEST",
        symbol="TEST",
        exchange=Exchange.LOCAL,
        datetime=datetime(2024, 1, day),
        low_price=price,
        high_price=price + 1,
        volume=price * 10,
    )


def test_chart_ranges_follow_visible_bars_after_updates() -> None:
    """Check inclusive windows, replacements and backfilled history."""
    pytest.importorskip("pyqtgraph")
    from vnpy.chart.manager import BarManager

    manager: BarManager = BarManager()
    assert manager.get_price_range() == manager.get_volume_range() == (0, 1)

    manager.update_history([make_bar(4, 40), make_bar(2, 20), make_bar(3, 30)])
    assert manager.get_price_range(0, 1) == (20, 31)
    assert manager.get_volume_range(0, 1) == (0, 300)
    assert manager.get_price_range(1, 2) == (30, 41)
    assert manager.get_volume_range(1, 2) == (0, 400)

    manager.update_bar(make_bar(3, 60))
    assert manager.get_price_range(0, 1) == (20, 61)
    assert manager.get_volume_range(0, 1) == (0, 600)
    manager.update_bar(make_bar(5, 50))
    assert manager.get_price_range(2, 99) == (40, 51)
    assert manager.get_volume_range(2, 99) == (0, 500)

    manager.update_history([make_bar(1, 10), make_bar(3, 30)])
    assert manager.get_price_range(0, 1) == (10, 21)
    assert manager.get_volume_range(0, 1) == (0, 200)
    assert manager.get_price_range() == (10, 51)
    assert manager.get_volume_range() == (0, 500)
    assert manager.get_bar(-1) is None
    assert manager.get_bar(5) is None
    assert manager.get_index(datetime(2024, 1, 3)) == 2
    assert manager.get_datetime(2) == datetime(2024, 1, 3)
    manager.get_all_bars().clear()
    assert manager.get_count() == 5
    manager.clear_all()
    assert manager.get_price_range(0, 1) == manager.get_volume_range(0, 1) == (0, 1)
