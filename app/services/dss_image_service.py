"""Build DSS image-search URLs for celestial coordinates."""

from urllib.parse import urlencode

import astropy.units as u
from astropy.coordinates import SkyCoord


DSS_SEARCH_URL = "https://archive.stsci.edu/cgi-bin/dss_search"


def build_dss_image_url(coordinates: SkyCoord) -> str:
    """Build the DSS URL for a coordinate while retaining its configured options."""
    right_ascension = coordinates.ra.to_string(
        unit=u.hourangle, sep=" ", precision=2, pad=True
    )
    declination = coordinates.dec.to_string(
        unit=u.deg, sep=" ", precision=1, pad=True, alwayssign=True
    )
    parameters = (
        ("v", "poss2ukstu_red"),
        ("r", right_ascension),
        ("d", declination),
        ("e", "J2000"),
        ("h", "17.0"),
        ("w", "23"),
        ("f", "gif"),
        ("c", "none"),
        ("fov", "NONE"),
        ("v3", ""),
    )
    return f"{DSS_SEARCH_URL}?{urlencode(parameters)}"
