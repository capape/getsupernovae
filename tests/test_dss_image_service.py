"""Tests for formatting DSS image-search URLs."""

from urllib.parse import parse_qs, urlsplit

import astropy.units as u
from astropy.coordinates import SkyCoord
import pytest

from app.services.dss_image_service import DSS_SEARCH_URL, build_dss_image_url


def test_dss_url_uses_formatted_coordinates_and_preserves_search_options():
    coordinates = SkyCoord(
        ra=10.6847083 * u.deg,
        dec=41.26875 * u.deg,
        frame="icrs",
    )

    url = build_dss_image_url(coordinates)

    parsed = urlsplit(url)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == DSS_SEARCH_URL
    assert parse_qs(parsed.query, keep_blank_values=True) == {
        "v": ["poss2ukstu_red"],
        "r": ["00 42 44.33"],
        "d": ["+41 16 07.5"],
        "e": ["J2000"],
        "h": ["17.0"],
        "w": ["23"],
        "f": ["gif"],
        "c": ["none"],
        "fov": ["NONE"],
        "v3": [""],
    }


def test_dss_url_maps_equipment_fov_to_height_and_width_in_arcminutes():
    coordinates = SkyCoord(ra=10 * u.deg, dec=20 * u.deg, frame="icrs")

    url = build_dss_image_url(coordinates, fov_degrees=(0.5, 0.25))

    query = parse_qs(urlsplit(url).query, keep_blank_values=True)
    assert query["h"] == ["15"]
    assert query["w"] == ["30"]
    assert query["fov"] == ["NONE"]


def test_dss_url_rejects_nonpositive_fov_dimensions():
    coordinates = SkyCoord(ra=10 * u.deg, dec=20 * u.deg, frame="icrs")

    with pytest.raises(
        ValueError, match="DSS image dimensions must be finite and positive"
    ):
        build_dss_image_url(coordinates, fov_degrees=(0.5, 0))
