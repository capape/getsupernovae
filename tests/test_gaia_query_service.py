import sqlite3
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

import astropy.units as u
from astropy.coordinates import SkyCoord
from astropy.table import Table

from app.services.gaia_query_service import GaiaQueryService


def _target(name, ra_deg, dec_deg=0.0):
    return SimpleNamespace(
        name=name,
        coordinates=SkyCoord(ra_deg * u.deg, dec_deg * u.deg, frame="icrs"),
    )


def _stars(rows):
    return Table(
        rows=rows,
        names=("ra", "dec", "phot_g_mean_mag"),
        dtype=("f8", "f8", "f8"),
    )


def _configure_gaia(mock_gaia_class, results):
    mock_gaia_class.return_value.launch_job_async.return_value.get_results.return_value = results


@patch(
    "app.services.gaia_query_service.load_api_urls",
    return_value={"gaia": "https://gaia.example/"},
)
@patch("app.services.gaia_query_service.GaiaClass")
def test_query_batches_targets_and_caches_results_by_supernova(
    mock_gaia_class, _load_api_urls, tmp_path
):
    stars = _stars([(0.0, 0.0, 10.0), (10.0, 0.0, 12.0), (180.0, 0.0, 14.0)])
    _configure_gaia(mock_gaia_class, stars)
    cache_path = tmp_path / "cache" / "gaia.sqlite3"
    targets = [_target("SN one", 0), _target("SN two", 10)]
    service = GaiaQueryService(cache_path)

    results = service.get_stars_for_supernovae(targets, fov_deg=0.5)

    assert [result.stars["ra"].tolist() for result in results] == [[0.0], [10.0]]
    assert mock_gaia_class.return_value.launch_job_async.call_count == 1
    query = mock_gaia_class.return_value.launch_job_async.call_args.args[0]
    assert query.count("1 = CONTAINS(") == 2
    assert "CIRCLE('ICRS', 0.000000000000, 0.000000000000" in query
    assert "CIRCLE('ICRS', 10.000000000000, 0.000000000000" in query

    reloaded_service = GaiaQueryService(cache_path)
    cached_results = reloaded_service.get_stars_for_supernovae(targets, fov_deg=0.5)

    assert [result.stars["ra"].tolist() for result in cached_results] == [[0.0], [10.0]]
    assert mock_gaia_class.return_value.launch_job_async.call_count == 1


@patch(
    "app.services.gaia_query_service.load_api_urls",
    return_value={"gaia": "https://gaia.example/"},
)
@patch("app.services.gaia_query_service.GaiaClass")
def test_fov_and_gaia_magnitude_changes_invalidate_cache(
    mock_gaia_class, _load_api_urls, tmp_path
):
    _configure_gaia(mock_gaia_class, _stars([(0.0, 0.0, 10.0)]))
    cache_path = tmp_path / "gaia.sqlite3"
    target = _target("SN one", 0)
    service = GaiaQueryService(cache_path)

    service.get_stars_for_supernovae([target], fov_deg=0.5, magnitude_limit=17.0)
    service.get_stars_for_supernovae([target], fov_deg=0.75, magnitude_limit=17.0)
    service.get_stars_for_supernovae([target], fov_deg=0.75, magnitude_limit=18.0)

    reloaded_service = GaiaQueryService(cache_path)
    reloaded_service.get_stars_for_supernovae(
        [target], fov_deg=0.75, magnitude_limit=18.0
    )

    assert mock_gaia_class.return_value.launch_job_async.call_count == 3


@patch(
    "app.services.gaia_query_service.load_api_urls",
    return_value={"gaia": "https://gaia.example/"},
)
@patch("app.services.gaia_query_service.GaiaClass")
def test_prefetch_runs_in_background_and_cache_miss_waits_for_it(
    mock_gaia_class, _load_api_urls, tmp_path
):
    query_started = threading.Event()
    query_release = threading.Event()
    query_thread_names = []
    gaia = mock_gaia_class.return_value
    job = gaia.launch_job_async.return_value
    job.get_results.return_value = _stars([(0.0, 0.0, 10.0)])

    def wait_for_query(*_args, **_kwargs):
        query_thread_names.append(threading.current_thread().name)
        query_started.set()
        query_release.wait(timeout=5)
        return job

    gaia.launch_job_async.side_effect = wait_for_query
    target = _target("SN one", 0)
    service = GaiaQueryService(tmp_path / "gaia.sqlite3")

    service.prefetch_for_supernovae([target], fov_deg=0.5)
    assert query_started.wait(timeout=2)
    query_release.set()

    results = service.get_stars_for_supernovae([target], fov_deg=0.5)

    assert results[0] is not None
    assert query_thread_names == ["GaiaChartPrefetch"]
    assert gaia.launch_job_async.call_count == 1


@patch(
    "app.services.gaia_query_service.load_api_urls",
    return_value={"gaia": "https://gaia.example/"},
)
@patch("app.services.gaia_query_service.GaiaClass")
def test_cache_expires_after_thirty_days_without_access(
    mock_gaia_class, _load_api_urls, tmp_path
):
    _configure_gaia(mock_gaia_class, _stars([(0.0, 0.0, 10.0)]))
    cache_path = tmp_path / "gaia.sqlite3"
    target = _target("SN one", 0)
    service = GaiaQueryService(cache_path)
    service.get_stars_for_supernovae([target], fov_deg=0.5)

    with sqlite3.connect(cache_path) as connection:
        connection.execute(
            "UPDATE gaia_star_cache SET last_accessed = ? WHERE supernova_name = ?",
            (time.time() - 29 * 24 * 60 * 60, target.name),
        )

    recently_accessed_service = GaiaQueryService(cache_path)
    recently_accessed_service.get_stars_for_supernovae([target], fov_deg=0.5)
    with sqlite3.connect(cache_path) as connection:
        last_accessed = connection.execute(
            "SELECT last_accessed FROM gaia_star_cache WHERE supernova_name = ?",
            (target.name,),
        ).fetchone()[0]
        connection.execute(
            "UPDATE gaia_star_cache SET last_accessed = ? WHERE supernova_name = ?",
            (time.time() - 31 * 24 * 60 * 60, target.name),
        )
    assert last_accessed > time.time() - 1

    expired_service = GaiaQueryService(cache_path)
    with sqlite3.connect(cache_path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM gaia_star_cache WHERE supernova_name = ?",
            (target.name,),
        ).fetchone()[0]

    assert count == 0
    expired_service.get_stars_for_supernovae([target], fov_deg=0.5)
    assert mock_gaia_class.return_value.launch_job_async.call_count == 2
