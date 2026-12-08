from unittest.mock import Mock, patch

from app.ui.visibility_chart_window import VisibilityChartWindow


def test_visibility_chart_window_scales_and_displays_png():
    parent = Mock()
    parent.winfo_screenwidth.return_value = 800
    parent.winfo_screenheight.return_value = 800
    window = Mock()
    original_image = Mock()
    original_image.width.return_value = 1200
    original_image.height.return_value = 1400
    scaled_image = Mock()
    original_image.subsample.return_value = scaled_image

    with patch(
        "app.ui.visibility_chart_window.tk.Toplevel", return_value=window
    ), patch(
        "app.ui.visibility_chart_window.tk.PhotoImage", return_value=original_image
    ), patch("app.ui.visibility_chart_window.tk.Label") as label:
        chart_window = VisibilityChartWindow(parent, "Visibility", b"png data")

    window.title.assert_called_once_with("Visibility")
    original_image.subsample.assert_called_once_with(2, 2)
    label.assert_called_once_with(window, image=scaled_image)
    label.return_value.pack.assert_called_once_with()
    assert chart_window.image is scaled_image
