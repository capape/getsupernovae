from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.ui.skychart_window import SkyChartWindow


def test_sky_chart_window_rasterizes_svg_at_minimum_width_and_resizes():
    svg_data = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480" '
        b'viewBox="0 0 640 480"><circle cx="320" cy="240" r="20"/></svg>'
    )
    window = Mock()
    controls = Mock()
    chart_container = Mock()
    zoom_label = Mock()
    image_label = Mock()

    with patch(
        "app.ui.skychart_window.ctk.CTkToplevel", return_value=window
    ), patch(
        "app.ui.skychart_window.ctk.CTkFrame",
        side_effect=[controls, chart_container],
    ), patch("app.ui.skychart_window.ctk.CTkButton") as button, patch(
        "app.ui.skychart_window.ctk.CTkImage"
    ) as image, patch(
        "app.ui.skychart_window.ctk.CTkLabel",
        side_effect=[zoom_label, image_label],
    ):
        chart_window = SkyChartWindow(Mock(), "SkyChart", svg_data)

        assert image.call_args.kwargs["size"] == (1024, 768)
        window.resizable.assert_called_once_with(True, True)
        window.minsize.assert_called_once_with(1040, 824)

        chart_container.winfo_width.return_value = 1500
        chart_container.winfo_height.return_value = 1000
        chart_window._schedule_resize(SimpleNamespace(widget=window))
        resize_callback = window.after.call_args.args[1]
        resize_callback()

        assert image.call_args.kwargs["size"] == (1333, 1000)
        base_image = chart_window._base_image
        rasterize = Mock(wraps=chart_window._rasterize)
        chart_window._rasterize = rasterize
        button.call_args_list[2].kwargs["command"]()
        assert chart_window.zoom_factor == 1.25
        assert chart_window._base_image is base_image
        assert chart_window._zoomed_image().size == base_image.size
        rasterize.assert_not_called()

        chart_container.winfo_width.return_value = 1600
        chart_container.winfo_height.return_value = 1200
        chart_window._schedule_resize(SimpleNamespace(widget=window))
        window.after.call_args.args[1]()
        assert chart_window.zoom_factor == 1.25
        assert image.call_args.kwargs["size"] == (1600, 1200)
        rasterize.assert_called_once_with(1600)

        button.call_args_list[0].kwargs["command"]()
        assert chart_window.zoom_factor == 1.0
        button.call_args_list[0].kwargs["command"]()
        assert chart_window.zoom_factor == 0.8
        button.call_args_list[1].kwargs["command"]()
        assert chart_window.zoom_factor == 1.0
        assert chart_window.zoom_level.configure.call_args.kwargs["text"] == "100%"
        rasterize.assert_called_once_with(1600)

    assert image.call_args.kwargs["size"] == (1600, 1200)
    assert button.call_args_list[0].kwargs["text"] == "-"
    assert button.call_args_list[1].kwargs["text"] == "100%"
    assert button.call_args_list[2].kwargs["text"] == "+"
    assert image_label.configure.call_args.kwargs["image"] is image.return_value
