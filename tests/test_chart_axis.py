from datetime import datetime

import pytest

from vnpy.trader.constant import Exchange
from vnpy.trader.object import BarData


def test_chart_axis_shows_time_after_midnight(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only exact midnight should use a date-only label."""
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("pyqtgraph")
    from vnpy.chart import ChartWidget
    from vnpy.trader.ui import QtWidgets

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    assert app is not None
    chart = ChartWidget()
    try:
        chart.add_plot("price")
        chart.update_history([
            BarData(gateway_name="TEST", symbol="A", exchange=Exchange.LOCAL, datetime=dt)
            for dt in (
                datetime(2025, 1, 1, 23, 59),
                datetime(2025, 1, 2),
                datetime(2025, 1, 2, 0, 0, 1),
                datetime(2025, 1, 2, 0, 30),
                datetime(2025, 1, 2, 1),
            )
        ])
        axis = chart.get_plot("price").getAxis("bottom")
        assert axis.tickStrings([0, 1, 2, 3, 4, 5], 1, 1) == [
            "2025-01-01\n23:59:00",
            "2025-01-02",
            "2025-01-02\n00:00:01",
            "2025-01-02\n00:30:00",
            "2025-01-02\n01:00:00",
            "",
        ]
        assert axis.tickStrings([2, 3], 1, 0.5) == ["", ""]
    finally:
        chart.deleteLater()
