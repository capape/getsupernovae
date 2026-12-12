from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.coordinators.report_coordinator import ReportCoordinator


def test_pdf_report_forwards_sky_chart_selection_and_configured_fov():
    target = SimpleNamespace(name="SN 2025abc")
    criteria = SimpleNamespace(
        from_date="2025-01-01",
        observation_date="2025-01-03",
        magnitude=18,
        site=object(),
        min_latitude=20,
        visibility_window_name=None,
        observation_start=None,
        observation_hours=3,
    )
    gaia_query_service = object()
    coordinator = ReportCoordinator(
        has_results=lambda: True,
        get_results=lambda: [target],
        on_search_async=Mock(),
        on_results_text_update=Mock(),
        gaia_query_service=gaia_query_service,
    )

    with patch(
        "app.coordinators.report_coordinator.create_text_as_string",
        return_value="report",
    ), patch(
        "app.coordinators.report_coordinator.load_pdf_settings",
        return_value={"sky_chart_fov_arcmin": 45.0},
    ), patch(
        "app.coordinators.report_coordinator.create_pdf",
        return_value="/tmp/report.pdf",
    ) as create_pdf:
        coordinator.generate_pdf_report(criteria, include_sky_chart=True)

    assert create_pdf.call_args.kwargs["include_sky_chart"] is True
    assert create_pdf.call_args.kwargs["sky_chart_fov_arcmin"] == 45.0
    assert create_pdf.call_args.kwargs["gaia_query_service"] is gaia_query_service
