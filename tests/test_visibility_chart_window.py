from io import BytesIO
from unittest.mock import Mock, patch

import customtkinter as ctk
from PIL import Image

from app.ui.visibility_chart_window import VisibilityChartWindow


def test_visibility_chart_window_scales_and_displays_png():
    parent = Mock()
    parent.winfo_screenwidth.return_value = 800
    parent.winfo_screenheight.return_value = 800
    window = Mock()
    image_buffer = BytesIO()
    Image.new("RGB", (1200, 1400), "white").save(image_buffer, format="PNG")

    with patch(
        "app.ui.visibility_chart_window.ctk.CTkToplevel", return_value=window
    ), patch("app.ui.visibility_chart_window.ctk.CTkImage") as image, patch(
        "app.ui.visibility_chart_window.ctk.CTkLabel"
    ) as label:
        chart_window = VisibilityChartWindow(parent, "Visibility", image_buffer.getvalue())

    window.title.assert_called_once_with("Visibility")
    assert image.call_args.kwargs["size"] == (600, 700)
    assert image.call_args.kwargs["light_image"].size == (600, 700)
    label.assert_called_once_with(window, text="", image=image.return_value)
    label.return_value.pack.assert_called_once_with(padx=8, pady=8)
    assert chart_window.image is image.return_value
