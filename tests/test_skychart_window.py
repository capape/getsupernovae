from types import SimpleNamespace
from unittest.mock import Mock, patch

import customtkinter as ctk

from app.ui.skychart_window import SkyChartWindow


def test_sky_chart_window_rasterizes_svg_at_minimum_width_and_resizes():
    svg_data = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480" '
        b'viewBox="0 0 640 480"><circle cx="320" cy="240" r="20"/></svg>'
    )
    window = Mock()

    with patch(
        "app.ui.skychart_window.ctk.CTkToplevel", return_value=window
    ), patch("app.ui.skychart_window.ctk.CTkImage") as image, patch(
        "app.ui.skychart_window.ctk.CTkLabel"
    ) as label:
        chart_window = SkyChartWindow(Mock(), "SkyChart", svg_data)

        assert image.call_args.kwargs["size"] == (1024, 768)
        window.resizable.assert_called_once_with(True, True)
        window.minsize.assert_called_once_with(1040, 784)

        window.winfo_width.return_value = 1516
        window.winfo_height.return_value = 1016
        chart_window._schedule_resize(SimpleNamespace(widget=window))
        resize_callback = window.after.call_args.args[1]
        resize_callback()

    assert image.call_args.kwargs["size"][0] == 1333
    assert image.call_args.kwargs["size"][1] == 1000
    label.return_value.configure.assert_called_once_with(image=image.return_value)
