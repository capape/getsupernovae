"""Build DSS image-search URLs for celestial coordinates."""

import math
from urllib.parse import urlencode

import astropy.units as u
from astropy.coordinates import SkyCoord


DSS_SEARCH_URL = "https://archive.stsci.edu/cgi-bin/dss_search"


def build_dss_image_url(
    coordinates: SkyCoord,
    fov_degrees: tuple[float, float] | None = None,
) -> str:
    """Build a DSS URL, mapping optional horizontal/vertical FOV to image dimensions."""
    right_ascension = coordinates.ra
    declination = coordinates.dec
    if right_ascension is None or declination is None:
        raise ValueError("DSS image coordinates must include right ascension and declination")
    right_ascension = right_ascension.to_string(
        unit=u.hourangle, sep=" ", precision=2, pad=True
    )
    declination = declination.to_string(
        unit=u.deg, sep=" ", precision=1, pad=True, alwayssign=True
    )
    height_arcmin = "17.0"
    width_arcmin = "23"
    if fov_degrees is not None:
        width_degrees, height_degrees = fov_degrees
        height_arcmin = _format_image_dimension(min(height_degrees * 60,120))
        width_arcmin = _format_image_dimension(min(width_degrees * 60,120))

    parameters = (
        ("v", "poss2ukstu_red"),
        ("r", right_ascension),
        ("d", declination),
        ("e", "J2000"),
        ("h", height_arcmin),
        ("w", width_arcmin),
        ("f", "gif"),
        ("c", "none"),
        ("fov", "NONE"),
        ("v3", ""),
    )
    return f"{DSS_SEARCH_URL}?{urlencode(parameters)}"


def _format_image_dimension(size_arcmin: float) -> str:
    """Format one positive DSS image dimension in arcminutes."""
    if not math.isfinite(size_arcmin) or size_arcmin <= 0:
        raise ValueError("DSS image dimensions must be finite and positive")
    return f"{size_arcmin:.2f}".rstrip("0").rstrip(".")
