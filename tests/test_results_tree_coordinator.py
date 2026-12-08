from types import SimpleNamespace
from unittest.mock import Mock, patch

import astropy.units as u
from astropy.coordinates import Angle
from astropy.time import Time

from app.coordinators.results_tree_coordinator import ResultsTreeCoordinator
from app.models.snmodels import AxCordInTime, Supernova, Visibility


def test_hover_tooltip_includes_generated_visibility_chart():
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

    with patch.object(coordinator, "show_tooltip") as show_tooltip:
        coordinator.on_motion(SimpleNamespace(y=10, x_root=20, y_root=30))

    chart_renderer.assert_called_once_with(supernova)
    assert show_tooltip.call_args.kwargs["image_data"] == b"png image"
    assert "Max altitude: 35.0°" in show_tooltip.call_args.args[2]
