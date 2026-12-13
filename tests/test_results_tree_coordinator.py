from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, call, patch
from urllib.parse import parse_qs, urlparse

import astropy.units as u
from astropy.coordinates import Angle, SkyCoord
from astropy.time import Time
import customtkinter as ctk
from PIL import Image

from app.coordinators.results_tree_coordinator import ResultsTreeCoordinator
from app.models.snmodels import AxCordInTime, Supernova, Visibility


def _make_find_stars_coordinator(get_search_fov_degrees=None):
    tree = Mock()
    tree.selection.return_value = ["row"]
    supernova = SimpleNamespace(
        coordinates=SkyCoord(ra=1 * u.hourangle, dec=2 * u.deg)
    )
    return ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={"row": supernova},
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=Mock(),
        get_search_fov_degrees=get_search_fov_degrees,
    )


def _find_stars_criteria(coordinator):
    api_urls = {"simbad": "https://simbad.example/query"}
    with patch(
        "app.coordinators.results_tree_coordinator.load_api_urls",
        return_value=api_urls,
    ), patch(
        "app.coordinators.results_tree_coordinator.webbrowser.open"
    ) as open_browser:
        coordinator.find_stars_in_simbad()
    url = open_browser.call_args.args[0]
    return parse_qs(urlparse(url).query)["Criteria"][0]


def test_find_stars_uses_profile_horizontal_and_vertical_fov():
    coordinator = _make_find_stars_coordinator(lambda: (1.0, 0.5))

    criteria = _find_stars_criteria(coordinator)

    assert "region(box," in criteria
    assert ",60m 30m)" in criteria


def test_find_stars_uses_existing_search_extent_without_profile():
    coordinator = _make_find_stars_coordinator()

    criteria = _find_stars_criteria(coordinator)

    assert ",30m 30m)" in criteria


def test_open_dss_image_uses_stsci_host_and_selected_fov():
    coordinates = SkyCoord(ra=12.5 * u.deg, dec=-21.25 * u.deg)
    tree = Mock()
    tree.selection.return_value = ("row",)
    coordinator = ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={"row": SimpleNamespace(coordinates=coordinates)},
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=Mock(),
        get_search_fov_degrees=lambda: (0.5, 0.25),
    )

    with patch("app.coordinators.results_tree_coordinator.webbrowser.open") as open_url:
        coordinator.open_dss_image_for_selected_supernova()

    url = open_url.call_args.args[0]
    query = parse_qs(urlparse(url).query)
    assert url.startswith("https://archive.stsci.edu/cgi-bin/dss_search?")
    assert query["r"] == ["00 50 00.00"]
    assert query["d"] == ["-21 15 00.0"]
    assert query["h"] == ["15"]
    assert query["w"] == ["30"]
    assert query["fov"] == ["NONE"]


def test_open_dss_image_reports_missing_coordinates():
    tree = Mock()
    tree.selection.return_value = ("row",)
    show_error = Mock()
    coordinator = ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={"row": SimpleNamespace(coordinates=None)},
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=show_error,
    )

    with patch("app.coordinators.results_tree_coordinator.webbrowser.open") as open_url:
        coordinator.open_dss_image_for_selected_supernova()

    open_url.assert_not_called()
    assert show_error.call_args.args[1] == "Selected supernova has no coordinates."


def test_open_dss_image_reports_browser_failure():
    tree = Mock()
    tree.selection.return_value = ("row",)
    show_error = Mock()
    coordinator = ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={
            "row": SimpleNamespace(
                coordinates=SkyCoord(ra=12.5 * u.deg, dec=-21.25 * u.deg)
            )
        },
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=show_error,
    )

    with patch(
        "app.coordinators.results_tree_coordinator.webbrowser.open",
        return_value=False,
    ):
        coordinator.open_dss_image_for_selected_supernova()

    assert show_error.call_args.args[1] == (
        "No browser is available to open the DSS image."
    )


def test_windows_hover_tooltip_shows_details_without_chart_preview():
    sample = AxCordInTime(
        Time("2025-01-03T22:00:00"),
        SimpleNamespace(alt=Angle(35, unit=u.deg), az=Angle(120, unit=u.deg)),
    )
    supernova = Supernova(
        name="SN test",
        last_observed_date=None,
        mag=None,
        host=None,
        ra=None,
        decl=None,
        link=None,
        constellation=None,
        coordinates=None,
        first_observed=None,
        max_magnitude=None,
        max_magnitude_date=None,
        type=None,
        visibility=Visibility(True, [sample]),
    )
    tree = Mock()
    tree.identify_row.return_value = "row"
    chart_renderer = Mock(return_value=b"png image")
    coordinator = ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={"row": supernova},
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=Mock(),
        get_visibility_chart=chart_renderer,
    )

    with patch("app.coordinators.results_tree_coordinator.sys.platform", "win32"), patch.object(
        coordinator, "show_tooltip"
    ) as show_tooltip:
        coordinator.on_motion(SimpleNamespace(y=10, x_root=20, y_root=30))

    chart_renderer.assert_not_called()
    assert show_tooltip.call_args.kwargs["image_data"] is None
    assert "Max altitude: 35.0°" in show_tooltip.call_args.args[2]


def test_non_windows_hover_keeps_chart_preview():
    tree = Mock()
    tree.identify_row.return_value = "row"
    supernova = SimpleNamespace(first_observed="2025-01-03")
    chart_renderer = Mock(return_value=b"png image")
    coordinator = ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={"row": supernova},
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=Mock(),
        get_visibility_chart=chart_renderer,
    )

    with patch("app.coordinators.results_tree_coordinator.sys.platform", "linux"), patch.object(
        coordinator, "show_tooltip"
    ) as show_tooltip:
        coordinator.on_motion(SimpleNamespace(y=10, x_root=20, y_root=30))

    chart_renderer.assert_called_once_with(supernova)
    assert show_tooltip.call_args.kwargs["image_data"] == b"png image"


def test_windows_hover_without_text_details_does_not_render_chart_preview():
    tree = Mock()
    tree.identify_row.return_value = "row"
    chart_renderer = Mock(return_value=b"png image")
    coordinator = ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={"row": SimpleNamespace()},
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=Mock(),
        get_visibility_chart=chart_renderer,
    )

    with patch("app.coordinators.results_tree_coordinator.sys.platform", "win32"), patch.object(
        coordinator, "show_tooltip"
    ) as show_tooltip:
        coordinator.on_motion(SimpleNamespace(y=10, x_root=20, y_root=30))

    chart_renderer.assert_not_called()
    show_tooltip.assert_not_called()


def test_hover_does_not_recreate_tooltip_for_mouse_motion_over_same_row():
    tree = Mock()
    tree.identify_row.return_value = "row"
    coordinator = ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={"row": SimpleNamespace(first_observed="2025-01-03")},
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=Mock(),
    )
    tooltip = Mock()
    tooltip.winfo_screenwidth.return_value = 800
    tooltip.winfo_screenheight.return_value = 600
    tooltip.winfo_reqwidth.return_value = 200
    tooltip.winfo_reqheight.return_value = 100
    event = SimpleNamespace(y=10, x_root=20, y_root=30)

    with patch(
        "app.coordinators.results_tree_coordinator.ctk.CTkToplevel",
        return_value=tooltip,
    ) as toplevel, patch(
        "app.coordinators.results_tree_coordinator.ctk.CTkLabel"
    ), patch("app.coordinators.results_tree_coordinator.ctk.CTkFont"):
        coordinator.on_motion(event)
        coordinator.on_motion(event)

    toplevel.assert_called_once()
    assert coordinator.tooltip_item == "row"


def test_tooltip_reuses_one_window_across_rows():
    tree = Mock()
    tree.winfo_toplevel.return_value = Mock()
    tree.identify_row.side_effect = ["first", "second"]
    coordinator = ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={
            "first": SimpleNamespace(first_observed="2025-01-03"),
            "second": SimpleNamespace(first_observed="2025-01-04"),
        },
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=Mock(),
    )
    tooltip = Mock()
    tooltip.winfo_screenwidth.return_value = 800
    tooltip.winfo_screenheight.return_value = 600
    tooltip.winfo_reqwidth.return_value = 200
    tooltip.winfo_reqheight.return_value = 100
    first_label = Mock()
    second_label = Mock()
    tooltip.winfo_children.side_effect = [[], [first_label], [], [second_label]]
    event = SimpleNamespace(x_root=10, y_root=20, y=5)

    with patch(
        "app.coordinators.results_tree_coordinator.ctk.CTkToplevel",
        return_value=tooltip,
    ) as toplevel, patch(
        "app.coordinators.results_tree_coordinator.ctk.CTkLabel",
        side_effect=[first_label, second_label],
    ), patch("app.coordinators.results_tree_coordinator.ctk.CTkFont"):
        coordinator.on_motion(event)
        coordinator.on_motion(event)
        coordinator.on_leave()

    toplevel.assert_called_once()
    first_label.destroy.assert_called_once()
    second_label.destroy.assert_called_once()
    tooltip.destroy.assert_not_called()
    assert coordinator.tooltip_window is tooltip
    assert coordinator.tooltip_item is None


def test_tooltip_uses_ctk_window_and_retains_chart_image():
    tree = Mock()
    parent = Mock()
    tree.winfo_toplevel.return_value = parent
    coordinator = ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={},
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=Mock(),
    )
    image_buffer = BytesIO()
    Image.new("RGB", (10, 5), "white").save(image_buffer, format="PNG")
    tooltip = Mock()
    tooltip.winfo_screenwidth.return_value = 800
    tooltip.winfo_screenheight.return_value = 600
    tooltip.winfo_reqwidth.return_value = 500
    tooltip.winfo_reqheight.return_value = 300
    tooltip.winfo_children.return_value = []

    with patch(
        "app.coordinators.results_tree_coordinator.ctk.CTkToplevel",
        return_value=tooltip,
    ), patch(
        "app.coordinators.results_tree_coordinator.ctk.CTkImage"
    ) as image, patch(
        "app.coordinators.results_tree_coordinator.ctk.CTkLabel"
    ), patch("app.coordinators.results_tree_coordinator.ctk.CTkFont"):
        coordinator.show_tooltip(700, 550, "SN details", image_buffer.getvalue())

    image.assert_called_once()
    assert image.call_args.kwargs["size"] == (10, 5)
    assert coordinator.tooltip_image is image.return_value
    tooltip.configure.assert_called_once()
    tooltip.wm_overrideredirect.assert_called_once_with(True)
    tooltip.wm_geometry.assert_called_once_with("+300+300")
    assert tooltip.method_calls.index(call.withdraw()) < tooltip.method_calls.index(
        call.wm_geometry("+300+300")
    )
    assert tooltip.method_calls.index(call.wm_geometry("+300+300")) < (
        tooltip.method_calls.index(call.deiconify())
    )


def test_tooltip_scales_large_chart_before_displaying():
    tree = Mock()
    tree.winfo_toplevel.return_value = Mock()
    coordinator = ResultsTreeCoordinator(
        tree_widget=tree,
        supernova_data={},
        get_dark_mode=lambda: False,
        on_enable_button=Mock(),
        on_disable_button=Mock(),
        on_show_error=Mock(),
    )
    image_buffer = BytesIO()
    Image.new("RGB", (900, 525), "white").save(image_buffer, format="PNG")
    tooltip = Mock()
    tooltip.winfo_screenwidth.return_value = 800
    tooltip.winfo_screenheight.return_value = 600
    tooltip.winfo_reqwidth.return_value = 500
    tooltip.winfo_reqheight.return_value = 300
    tooltip.winfo_children.return_value = []

    with patch(
        "app.coordinators.results_tree_coordinator.ctk.CTkToplevel",
        return_value=tooltip,
    ), patch(
        "app.coordinators.results_tree_coordinator.ctk.CTkImage"
    ) as image, patch(
        "app.coordinators.results_tree_coordinator.ctk.CTkLabel"
    ), patch("app.coordinators.results_tree_coordinator.ctk.CTkFont"):
        coordinator.show_tooltip(10, 20, "SN details", image_buffer.getvalue())

    assert image.call_args.kwargs["size"] == (480, 280)
    tooltip.wm_geometry.assert_called_once_with("+20+30")
