import os
import sys
from datetime import datetime, timezone
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

import astropy.units as u
from astropy.coordinates import SkyCoord
from astropy.time import Time

# Ensure package imports work when running this test standalone
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.coordinators.search_coordinator import AsyncRochesterDownload, SearchCoordinator
from app.services.rochester_supernova import RochesterSupernova
from getsupernovae import SupernovaCallBackData, SupernovasApp, sites


class DummyProvider:
    last_instance = None
    downloaded_at = datetime(2026, 12, 18, tzinfo=timezone.utc)

    def __init__(self, timeout=None):
        DummyProvider.last_instance = self

    def fetch(self):
        # record that fetch was called and return empty parsed list
        return []


class ForceAwareProvider:
    last_instance = None

    def __init__(self, timeout=None, force_download=False):
        ForceAwareProvider.last_instance = self
        self.force_download = force_download

    def fetch(self):
        return []


class DummyReporter:
    pass


def test_async_uses_injected_provider():
    # minimal valid callback data
    e = SupernovaCallBackData(
        magnitude="20",
        observation_date="2025-01-01",
        observation_time="00:00",
        observation_hours="1",
        days_to_search="1",
        site=sites[list(sites.keys())[0]],
        min_latitude="0",
    )

    # Create RochesterSupernova for the async downloader
    rochester = RochesterSupernova(
        old_supernovae=set(),
        visibility_windows={},
        visibility_factory=None,
        provider_factory=DummyProvider,
        reporter=None,
    )

    # run downloader with dummy provider factory
    downloader = AsyncRochesterDownload(
        search_criteria=e,
        rochester_supernova=rochester,
        visibility_factory=None,
        provider_factory=DummyProvider,
        reporter=None,
        force_download=True,
    )
    # call run directly to avoid threading in tests
    downloader.run()

    assert DummyProvider.last_instance is not None
    # result should be list (empty) and raw_rows should be set to rows (also empty list)
    assert isinstance(downloader.result, list)
    assert hasattr(downloader, "dto_list")
    assert downloader.downloaded_at == DummyProvider.downloaded_at


def test_search_coordinator_retains_download_timestamp():
    downloaded_at = datetime(2026, 12, 18, tzinfo=timezone.utc)
    results_updated = Mock()
    coordinator = SearchCoordinator(
        rochester_supernova=Mock(),
        on_results_updated=results_updated,
    )
    thread = SimpleNamespace(result=[], downloaded_at=downloaded_at, dto_list=[])

    coordinator._handle_thread_completion(thread, "SEARCH")

    assert coordinator.downloaded_at == downloaded_at
    results_updated.assert_called_once_with([], "")


def test_reporter_propagation_to_rochester():
    dr = DummyReporter()
    rs = RochesterSupernova(
        old_supernovae=set(),
        visibility_windows={},
        visibility_factory=None,
        provider_factory=None,
        reporter=dr,
    )
    assert getattr(rs, "reporter", None) is dr


def test_async_passes_force_download_to_provider_factory():
    e = SupernovaCallBackData(
        magnitude="20",
        observation_date="2025-01-01",
        observation_time="00:00",
        observation_hours="1",
        days_to_search="1",
        site=sites[list(sites.keys())[0]],
        min_latitude="0",
    )
    rochester = RochesterSupernova(
        old_supernovae=set(),
        visibility_windows={},
        visibility_factory=None,
        provider_factory=ForceAwareProvider,
        reporter=None,
    )
    downloader = AsyncRochesterDownload(
        search_criteria=e,
        rochester_supernova=rochester,
        provider_factory=ForceAwareProvider,
        force_download=True,
    )

    downloader.run()

    assert ForceAwareProvider.last_instance is not None
    assert ForceAwareProvider.last_instance.force_download is True
    assert downloader.result is not None


def test_selected_supernova_chart_enables_observation_range_markers():
    site_name = next(iter(sites))
    app = SimpleNamespace(
        visibility_window=Mock(get=Mock(return_value="")),
        min_latitud=Mock(get=Mock(return_value="10")),
        observation_date=Mock(get=Mock(return_value="2025-01-03")),
        observation_time=Mock(get=Mock(return_value="12:00")),
        observation_duration=Mock(get=Mock(return_value="3")),
        site=Mock(get=Mock(return_value=site_name)),
    )
    target = SimpleNamespace(name="SN test")
    observation_start = Time("2025-01-03T12:00:00")

    with patch(
        "getsupernovae.ObservationTimeService.get_astropy_time",
        return_value=observation_start,
    ), patch(
        "getsupernovae.make_visibility_overview_png", return_value=b"chart"
    ) as make_chart:
        image = SupernovasApp._make_visibility_chart_for_target(app, target)

    assert image == b"chart"
    assert make_chart.call_args.kwargs["show_observation_interval"] is True
    assert make_chart.call_args.kwargs["title"] == "SN test"


def test_on_demand_sky_chart_uses_fov_magnitude_limit_and_selected_fov_cache():
    fov = (0.5, 0.75)
    gaia_service = object()
    app = SimpleNamespace(
        _get_selected_equipment_fov=Mock(return_value=fov),
        magnitude=Mock(get=Mock(return_value="17.5")),
        gaia_query_service=gaia_service,
        _show_info_dialog=Mock(),
        _show_error_dialog=Mock(),
        sky_chart_image_cache={},
        sky_chart_cache_settings=None,
    )
    app._get_sky_chart_settings = lambda: SupernovasApp._get_sky_chart_settings(app)
    target = SimpleNamespace(
        name="SN 2026abc",
        coordinates=SkyCoord(ra=10 * u.deg, dec=20 * u.deg),
    )

    with patch(
        "getsupernovae.make_sky_chart", return_value=BytesIO(b"<svg/>")
    ) as make_chart, patch(
        "getsupernovae.SkyChartWindow"
    ) as chart_window:
        SupernovasApp._generate_sky_chart_for_target(app, target)
        SupernovasApp._generate_sky_chart_for_target(app, target)

    make_chart.assert_called_once_with(
        target,
        fov_deg=0.75,
        mag_limit=19.0,
        fmt="svg",
        gaia_query_service=gaia_service,
        chart_fov_deg=fov,
    )
    chart_window.assert_called_with(
        app, "SkyChart for SN 2026abc", b"<svg/>", min_width=1024
    )

    SupernovasApp._invalidate_sky_chart_cache_for_search(app)

    assert app.sky_chart_image_cache
    assert app.sky_chart_cache_settings == (0.5, 0.75, 19.0)

    app._get_selected_equipment_fov.return_value = (1.2, 1.6)
    SupernovasApp._invalidate_sky_chart_cache_for_search(app)

    assert app.sky_chart_image_cache == {}
    assert app.sky_chart_cache_settings == (1.2, 1.6, 16.5)


def test_sky_chart_magnitude_limit_uses_fov_radius_and_lower_bin_boundaries():
    cases = (
        ((0.2, 0.2), 21.0),
        ((0.3, 0.4), 21.0),
        ((0.31, 0.42), 19.0),
        ((0.6, 0.8), 19.0),
        ((0.62, 0.84), 16.5),
        ((1.2, 1.6), 16.5),
        ((1.24, 1.68), 16.0),
        ((1.8, 2.4), 16.0),
        ((2.2, 2.4), 15.0),
    )

    for fov, expected_limit in cases:
        app = SimpleNamespace(
            _get_selected_equipment_fov=Mock(return_value=fov),
        )
        assert SupernovasApp._get_sky_chart_settings(app) == (*fov, expected_limit)


def test_switching_targets_restores_each_targets_cached_search_results():
    supernova_results = [SimpleNamespace(name="SN 2026abc")]
    galaxy_results = [SimpleNamespace(name="M 33")]
    app = SimpleNamespace(
        active_target="supernovae",
        supernovas_found=supernova_results,
        galaxies_found=galaxy_results,
        filter_panel_manager=Mock(),
        results_panel_manager=Mock(),
        workspace_manager=Mock(),
        toolbar_manager=Mock(get_widget=Mock(return_value=None)),
        _disable_find_stars_button=Mock(),
        _update_filter_summary=Mock(),
        set_results_text=Mock(),
        _handle_galaxy_results=Mock(),
    )

    SupernovasApp._on_target_change(app, "galaxies")

    assert app.active_target == "galaxies"
    assert app.supernovas_found is supernova_results
    assert app.galaxies_found is galaxy_results
    app._handle_galaxy_results.assert_called_once_with(galaxy_results, "")
    app.set_results_text.assert_not_called()

    app._handle_galaxy_results.reset_mock()
    app.set_results_text.reset_mock()
    SupernovasApp._on_target_change(app, "supernovae")

    assert app.active_target == "supernovae"
    assert app.supernovas_found is supernova_results
    assert app.galaxies_found is galaxy_results
    app.set_results_text.assert_called_once_with("")
    app._handle_galaxy_results.assert_not_called()


def test_filter_changes_only_clear_the_active_target_search_results():
    supernova_results = [SimpleNamespace(name="SN 2026abc")]
    galaxy_results = [SimpleNamespace(name="M 33")]
    app = SimpleNamespace(
        active_target="galaxies",
        supernovas_found=supernova_results,
        galaxies_found=galaxy_results,
        results_panel_manager=Mock(),
        workspace_manager=Mock(),
        _update_filter_summary=Mock(),
    )

    SupernovasApp.on_clear_results(app, "filter", "", "write")

    assert app.supernovas_found is supernova_results
    assert app.galaxies_found is None

    app.active_target = "supernovae"
    app.galaxies_found = galaxy_results
    SupernovasApp.on_clear_results(app, "filter", "", "write")

    assert app.supernovas_found is None
    assert app.galaxies_found is galaxy_results
