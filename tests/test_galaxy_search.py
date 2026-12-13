"""Tests for galaxy catalog normalization and observing filters."""

import builtins
import importlib.util
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

import astropy.units as u
from astropy.coordinates import EarthLocation, SkyCoord
from astropy.table import Table
from astropy.time import Time

from app.models.galaxy import Galaxy, GalaxySearchCriteria
from app.coordinators.galaxy_search_coordinator import GalaxySearchCoordinator
from app.services.galaxy_distance import (
    catalog_distance_to_mpc,
    distance_mpc_to_mly,
    redshift_distance_mpc,
)
from app.services.galaxy_provider import OpenNGCGalaxyProvider, SimbadGalaxyProvider
from app.services.galaxy_search_service import GalaxySearchService
from app.services.messier_catalog import MESSIER_GALAXY_CROSS_REFERENCES


def test_galaxy_provider_import_does_not_require_pyvo():
    from app.services import galaxy_provider

    original_import = builtins.__import__

    def reject_pyvo_import(name, *args, **kwargs):
        if name == "pyvo" or name.startswith("pyvo."):
            raise AssertionError("PyVO should only load when SIMBAD is queried")
        return original_import(name, *args, **kwargs)

    spec = importlib.util.spec_from_file_location(
        "galaxy_provider_without_pyvo", galaxy_provider.__file__
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    with patch("builtins.__import__", side_effect=reject_pyvo_import):
        spec.loader.exec_module(module)


def build_criteria(**overrides):
    values = {
        "observation_start": Time("2026-12-09 20:00:00"),
        "duration_hours": 3,
        "site": EarthLocation(lat=41 * u.deg, lon=2 * u.deg),
    }
    values.update(overrides)
    return GalaxySearchCriteria(**values)


def build_galaxy(name, magnitude, size, morphology="Spiral"):
    return Galaxy(
        name=name,
        magnitude=magnitude,
        major_axis_arcmin=size,
        minor_axis_arcmin=size / 2 if size is not None else None,
        morphology=morphology,
        hubble_type="Sb",
        constellation="Andromeda",
        coordinates=SkyCoord(ra=1 * u.deg, dec=30 * u.deg),
        source="OpenNGC",
    )


def test_opengc_provider_reads_galaxies_and_skips_non_galaxies(tmp_path):
    catalog = tmp_path / "NGC.csv"
    catalog.write_text(
        "Name;Type;RA;Dec;MajAx;MinAx;PosAng;V-Mag;Hubble;Redshift;Identifiers;Common names\n"
        "NGC0001;G;00:08:27.05;+27:43:03.6;0.98;0.32;45;12.5;Sb;0.02286;"
        "IC 1, PGC 1;Example Galaxy\n"
        "NGC0002;OCl;00:09:00.00;+27:00:00.0;1.0;0.5;0;8.2;;;\n",
        encoding="utf-8",
    )

    provider = OpenNGCGalaxyProvider(catalog)
    galaxies = provider.fetch(build_criteria())

    assert len(galaxies) == 1
    galaxy = galaxies[0]
    assert galaxy.name == "NGC0001"
    assert galaxy.magnitude == 12.5
    assert galaxy.major_axis_arcmin == 0.98
    assert galaxy.minor_axis_arcmin == 0.32
    assert galaxy.position_angle_deg == 45.0
    assert galaxy.morphology == "Spiral"
    assert galaxy.hubble_type == "Sb"
    assert galaxy.constellation == "Pegasus"
    assert galaxy.distance_mpc == 0.02286 * 299792.458 / 70.0
    assert galaxy.distance_source == "redshift"
    assert galaxy.alternative_names == ["IC 1", "PGC 1", "Example Galaxy"]
    assert provider.find_by_name("example-galaxy") is galaxy
    assert provider.find_by_name("Missing Galaxy") is None


def test_opengc_provider_resolves_messier_galaxy_designations():
    provider = OpenNGCGalaxyProvider()

    for messier_number, ngc_name in MESSIER_GALAXY_CROSS_REFERENCES:
        galaxy = provider.find_by_name(f"M{messier_number}")
        assert galaxy is not None
        assert galaxy.name == ngc_name

    messier_33 = provider.find_by_name("Messier 33")
    assert messier_33 is not None
    assert messier_33.name == "NGC0598"


def test_distance_conversions_prefer_catalog_units_and_reject_nonpositive_redshift():
    assert catalog_distance_to_mpc(761, "kpc") == 0.761
    assert catalog_distance_to_mpc(1, "parsec") is None
    assert redshift_distance_mpc(0) is None
    assert redshift_distance_mpc(-0.001) is None
    distance_mpc = redshift_distance_mpc(0.02286)
    assert distance_mpc is not None
    assert distance_mpc == 0.02286 * 299792.458 / 70.0
    assert round(distance_mpc_to_mly(0.761), 2) == 2.48


def test_simbad_provider_uses_configured_filters_and_normalizes_rows():
    class FakeSimbad:
        def __init__(self):
            self.query = None
            self.maxrec = None

        def query_tap(self, query, maxrec):
            self.query = query
            self.maxrec = maxrec
            return Table(
                rows=[
                    (
                        "M 31",
                        10.6847,
                        41.2688,
                        "SA(s)b",
                        199.53,
                        70.79,
                        -0.001,
                        761.0,
                        "kpc",
                        3.44,
                        "NGC 224, M 31, UGC 454",
                    ),
                ],
                names=(
                    "main_id",
                    "ra",
                    "dec",
                    "morph_type",
                    "galdim_majaxis",
                    "galdim_minaxis",
                    "rvz_redshift",
                    "dist",
                    "unit",
                    "V",
                    "alternative_names",
                ),
            )

    client = FakeSimbad()
    provider = SimbadGalaxyProvider(client)
    galaxies = provider.fetch(
        build_criteria(
            min_magnitude=3,
            max_magnitude=15,
            min_size_arcmin=1,
            morphology="Spiral",
            search_simbad=True,
        )
    )

    assert client.maxrec == 10000
    assert client.query is not None
    assert "f.V >= 3" in client.query
    assert "f.V <= 15" in client.query
    assert "b.galdim_majaxis >= 1" in client.query
    assert "b.morph_type LIKE 'S%'" in client.query
    assert "b.rvz_redshift" in client.query
    assert "mesDistance AS d" in client.query
    assert "d.mespos = 1" in client.query
    assert "STRING_AGG(i.id, ', ') AS alternative_names" in client.query
    assert "LEFT JOIN ident AS i ON b.oid = i.oidref" in client.query
    assert client.query.endswith("ORDER BY main_id")
    assert len(galaxies) == 1
    assert galaxies[0].name == "M 31"
    assert galaxies[0].magnitude == 3.44
    assert galaxies[0].morphology == "Spiral"
    assert galaxies[0].hubble_type == "SA(s)b"
    assert galaxies[0].distance_mpc == 0.761
    assert galaxies[0].distance_source == "catalog"
    assert galaxies[0].alternative_names == ["NGC 224", "UGC 454"]


def test_simbad_provider_falls_back_to_positive_redshift():
    galaxy = SimbadGalaxyProvider._to_galaxy(
        {
            "main_id": "M 31",
            "ra": 10.6847,
            "dec": 41.2688,
            "morph_type": "SA(s)b",
            "galdim_majaxis": 199.53,
            "galdim_minaxis": 70.79,
            "rvz_redshift": 0.01,
            "dist": None,
            "unit": None,
            "V": 3.44,
            "alternative_names": None,
        }
    )

    assert galaxy.distance_mpc == 0.01 * 299792.458 / 70.0
    assert galaxy.distance_source == "redshift"


def test_simbad_client_uses_the_configured_mirror_host():
    client = SimpleNamespace()
    with (
        patch("astroquery.simbad.Simbad", return_value=client),
        patch(
            "app.services.galaxy_provider.load_api_urls",
            return_value={
                "simbad": "https://simbad.cfa.harvard.edu/simbad/sim-tap"
            },
        ),
    ):
        created_client = SimbadGalaxyProvider._create_simbad_client()

    assert created_client is client
    assert created_client.server == "simbad.harvard.edu"


def test_galaxy_search_applies_metadata_and_visibility_filters():
    class FakeProvider:
        def fetch(self, _criteria):
            return [
                build_galaxy("NGC 1", 10, 5),
                build_galaxy("NGC 2", 16, 5),
                build_galaxy("NGC 3", 10, 5, "Elliptical"),
            ]

    class FakeVisibility:
        def get_visibility(self, _site, _coord, start, end):
            from app.models.snmodels import AxCordInTime, Visibility

            midpoint = start + (end - start) / 2
            sample = type(
                "AltAzSample",
                (),
                {"alt": 52 * u.deg, "az": 120 * u.deg},
            )()
            return Visibility(True, [AxCordInTime(midpoint, sample)])

    factory_calls = []

    def visibility_factory(min_alt, max_alt, min_az, max_az):
        factory_calls.append((min_alt, max_alt, min_az, max_az))
        return FakeVisibility()

    service = GalaxySearchService(
        visibility_factory,
        openngc_provider=FakeProvider(),
        simbad_provider=FakeProvider(),
    )

    results = service.search(
        build_criteria(max_magnitude=12, morphology="Spiral", min_altitude=20)
    )

    assert [galaxy.name for galaxy in results] == ["NGC 1"]
    assert results[0].altitude == 52
    assert results[0].transit_time is not None
    assert factory_calls == [(20, 90.0, 0.0, 360.0)]


def test_galaxy_search_coordinator_delivers_completion_on_ui_thread():
    class BlockingService:
        started = Event()
        release = Event()

        def search(self, _criteria):
            self.started.set()
            self.release.wait(timeout=2)
            return []

    service = BlockingService()
    scheduled_callbacks = []
    results = []
    progress = []
    search_states = []
    coordinator = GalaxySearchCoordinator(
        service=service,
        on_results_updated=lambda items, error: results.append((items, error)),
        on_progress_start=lambda: progress.append("start"),
        on_progress_end=lambda: progress.append("end"),
        on_search_state_change=search_states.append,
        after_callback=lambda delay, callback: scheduled_callbacks.append((delay, callback)),
    )

    assert coordinator.search_async(build_criteria())
    assert service.started.wait(timeout=1)
    assert scheduled_callbacks[0][0] == 100
    service.release.set()
    thread = coordinator._thread
    assert thread is not None
    thread.join(timeout=2)
    for _delay, callback in scheduled_callbacks:
        callback()

    assert results == [([], "")]
    assert progress == ["start", "end"]
    assert search_states == [True, False]


def test_galaxy_search_criteria_rejects_reversed_size_bounds():
    try:
        build_criteria(min_size_arcmin=5, max_size_arcmin=2)
    except ValueError as error:
        assert "Minimum angular size" in str(error)
    else:
        raise AssertionError("Expected contradictory size bounds to be rejected")
