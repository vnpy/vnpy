from datetime import datetime

import pytest

from vnpy.trader.constant import Exchange
from vnpy.trader.object import BarData


@pytest.mark.parametrize("item_name", ["candle", "volume"])
def test_chart_paints_partially_exposed_bars(item_name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Compare the exposed part of each item with its full offscreen rendering."""
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("pyqtgraph")
    from vnpy.chart.item import CandleItem, VolumeItem
    from vnpy.chart.manager import BarManager
    from vnpy.trader.ui import QtCore, QtGui, QtWidgets

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    assert app is not None
    bars = [
        BarData(
            gateway_name="TEST",
            symbol="A",
            exchange=Exchange.SSE,
            datetime=datetime(2025, 1, day),
            open_price=2,
            close_price=1,
            high_price=2,
            low_price=1,
            volume=2,
        )
        for day in (1, 2, 3)
    ]
    manager = BarManager()
    manager.update_history(bars)
    item = CandleItem(manager) if item_name == "candle" else VolumeItem(manager)
    item.update_history(bars)

    def render(left: float, right: float) -> QtGui.QImage:
        """Paint only the requested horizontal span into a transparent image."""
        image = QtGui.QImage(120, 90, QtGui.QImage.Format.Format_ARGB32)
        image.fill(0)
        option = QtWidgets.QStyleOptionGraphicsItem()
        option.exposedRect = QtCore.QRectF(left, 0, right - left, 3)
        painter = QtGui.QPainter(image)
        try:
            painter.scale(30, 30)
            painter.setClipRect(option.exposedRect)
            item.paint(painter, option, None)
        finally:
            painter.end()
        return image

    full = render(0, 3)
    assert full.pixelColor(30, 45).alpha() > 0
    assert render(0, 1.2).pixelColor(30, 45) == full.pixelColor(30, 45)
    assert render(0, 0.95).pixelColor(26, 45) == full.pixelColor(26, 45)
    assert render(-1, 4) == full
