"""Sky chart generation module for supernova reports."""

import logging
import math

import astropy.units as u
from astropy.table import Table

# Try to import astroquery; availability flagged in HAS_ASTROQUERY
try:
    from astroquery.gaia.core import GaiaClass

    HAS_ASTROQUERY = True
except (ImportError, ModuleNotFoundError, AttributeError) as e:
    # Log the import failure so frozen executables expose the root cause
    logging.getLogger(__name__).exception("astroquery.gaia import failed: %s", e)
    HAS_ASTROQUERY = False

from astropy.coordinates import SkyCoord

from app.config.snconfig import load_api_urls
from app.reports.plotutils import save_matplotlib_figure
from app.utils.logger import setup_module_logger

# Module logger: ensure a simple stderr StreamHandler so exceptions are visible
logger = setup_module_logger(__name__)


def make_sky_chart(
    data,
    fov_deg: float = 0.32,
    mag_limit: float = 17.0,
    fmt: str = "png",
    width_cm: float = 8.0,
    height_cm: float = 6.0,
    dpi: int = 150,
):
    """Create a tiny sky chart centered on the supernova.

    Returns a ReportLab ImageReader (PNG) or an io.BytesIO (SVG) depending
    on `fmt`. Returns None on error or when dependencies are missing.
    """
    logger.info(
        "generating sky chart for %s, astroquery=%s",
        getattr(data, "name", None),
        "yes" if HAS_ASTROQUERY else "no",
    )
    center = None
    try:
        if hasattr(data, "coordinates") and data.coordinates is not None:
            center = data.coordinates
        else:
            ra = getattr(data, "ra", None)
            dec = getattr(data, "decl", None) or getattr(data, "dec", None)
            if ra and dec:
                try:
                    center = SkyCoord(ra, dec, frame="icrs", unit=(u.hourangle, u.deg))
                except (ValueError, TypeError, AttributeError):
                    logger.exception(
                        "failed to create SkyCoord for %s", getattr(data, "name", None)
                    )
                    center = None
    except (AttributeError, TypeError):
        logger.exception("error obtaining center coordinates for %s", getattr(data, "name", None))
        center = None

    if center is None:
        logger.info(
            "no valid coordinates for %s; cannot generate sky chart",
            getattr(data, "name", None),
        )
        return None

    if not HAS_ASTROQUERY:
        return None

    try:
        radius = (fov_deg * (2**0.5)) / 2.0
        stars = _query_gaia_stars(center, radius, mag_limit)
        if len(stars) == 0:
            logger.info("no stars found for sky chart of %s", getattr(data, "name", None))
            return None

        # Use absolute coordinates (RA, Dec in degrees) so axis shows real sky coords
        star_coords = SkyCoord(stars["ra"], stars["dec"], unit=(u.deg, u.deg), frame="icrs")
        ra_vals = star_coords.ra.to(u.deg).value
        dec_vals = star_coords.dec.to(u.deg).value

        # pylint: disable=import-outside-toplevel  # Heavy imports, lazy load matplotlib
        import matplotlib.pyplot as plt
        from astropy.coordinates import Angle
        from matplotlib.ticker import FuncFormatter

        w_in = width_cm / 2.54
        h_in = height_cm / 2.54
        fig, ax = plt.subplots(figsize=(w_in, h_in), dpi=100)
        half = fov_deg / 2.0

        center_ra = center.ra.to(u.deg).value
        center_dec = center.dec.to(u.deg).value

        ax.set_xlim(center_ra - half, center_ra + half)
        ax.set_ylim(center_dec - half, center_dec + half)

        ax.scatter(
            ra_vals,
            dec_vals,
            s=_mag_to_marker_size(stars["phot_g_mean_mag"]),
            c="k",
            alpha=0.7,
        )
        ax.scatter([center_ra], [center_dec], s=30, c="red", marker="+", linewidths=1.2)

        def ra_formatter(x, _pos=None):
            try:
                # show hours and minutes only (no seconds)
                return Angle(x * u.deg).to_string(unit=u.hourangle, sep=":", precision=0)
            except (ValueError, TypeError, AttributeError):
                return f"{x:.2f}°"

        def dec_formatter(x, _pos=None):
            try:
                # show degrees and arcminutes only (no seconds)
                return Angle(x * u.deg).to_string(unit=u.deg, sep=":", precision=0, alwayssign=True)
            except (ValueError, TypeError, AttributeError):
                return f"{x:.2f}°"

        ax.xaxis.set_major_formatter(FuncFormatter(ra_formatter))
        ax.yaxis.set_major_formatter(FuncFormatter(dec_formatter))

        ax.set_xlabel("RA (J2000)", fontsize=7)
        ax.set_ylabel("Dec (J2000)", fontsize=7)
        # Title: show only the SN name (no coordinates)
        ax.set_title(getattr(data, "name", "SN"), fontsize=8)
        # show RA increasing to the left as customary in sky charts
        ax.invert_xaxis()
        # rotate x-axis labels vertically and reduce tick font sizes
        ax.tick_params(axis="x", rotation=90, labelsize=6)
        ax.tick_params(axis="y", labelsize=6)
        plt.tight_layout()

        return save_matplotlib_figure(fig, fmt=fmt, dpi=dpi)
    except (OSError, ValueError, TypeError):
        logger.exception("failed to generate sky chart for %s", getattr(data, "name", None))
        return None


def _query_gaia_stars(center: SkyCoord, radius_deg: float, mag_limit: float) -> Table:
    """Fetch Gaia DR3 sources within the chart cone and magnitude limit."""
    center_ra = float(center.ra.to_value(u.deg))
    center_dec = float(center.dec.to_value(u.deg))
    radius = float(radius_deg)
    magnitude_limit = float(mag_limit)
    query_values = (center_ra, center_dec, radius, magnitude_limit)
    if not all(math.isfinite(value) for value in query_values):
        raise ValueError("Gaia query coordinates and limits must be finite numbers")
    if radius <= 0:
        raise ValueError("Gaia query radius must be positive")

    query = f"""SELECT TOP 5000 ra, dec, phot_g_mean_mag
FROM gaiadr3.gaia_source
WHERE 1 = CONTAINS(
    POINT('ICRS', ra, dec),
    CIRCLE('ICRS', {center_ra:.12f}, {center_dec:.12f}, {radius:.12f})
)
AND phot_g_mean_mag < {magnitude_limit:.6f}"""
    gaia = GaiaClass(gaia_tap_server=load_api_urls()["gaia"])
    job = gaia.launch_job_async(query, dump_to_file=False, verbose=False)
    return job.get_results()


def _mag_to_marker_size(mags):
    try:
        # pylint: disable=import-outside-toplevel  # Lazy load numpy
        import numpy as _np

        arr = _np.array(mags, dtype=float)
        arr = _np.nan_to_num(arr, nan=99.0)
        sizes = 30.0 * (1.0 - (_np.clip(arr, 0, 17) / 17.0)) + 2.0
        return sizes
    except (ValueError, TypeError, ImportError):
        logger.exception("error computing marker sizes from mags")
        return 4.0
