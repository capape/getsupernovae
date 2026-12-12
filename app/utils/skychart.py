"""Sky chart generation module for supernova reports."""

import math
from functools import lru_cache

import astropy.units as u
from astropy.table import Row, Table
from astropy.coordinates import SkyCoord

from app.models.galaxy import Galaxy
from app.reports.plotutils import save_matplotlib_figure
from app.services.galaxy_provider import OpenNGCGalaxyProvider
from app.services.gaia_query_service import (
    GaiaQueryService,
    get_default_gaia_query_service,
)
from app.utils.logger import setup_module_logger

# Module logger: ensure a simple stderr StreamHandler so exceptions are visible
logger = setup_module_logger(__name__)

_AXIS_FONT_SIZE = 5
_TICK_FONT_SIZE = 3
_SN_MARKER_LINE_WIDTH = 0.6
_HOST_GALAXY_COLOR = "#a7c7e7"


@lru_cache(maxsize=1)
def _get_openngc_provider() -> OpenNGCGalaxyProvider:
    return OpenNGCGalaxyProvider()


def _find_openngc_host_galaxy(host: str | None) -> Galaxy | None:
    if not host or not host.strip():
        return None

    try:
        return _get_openngc_provider().find_by_name(host)
    except OSError:
        logger.exception("failed to find OpenNGC entry for host galaxy %s", host)
        return None


def _add_host_galaxy_outline(ax, galaxy: Galaxy) -> None:
    from matplotlib.patches import Ellipse

    major_axis = galaxy.major_axis_arcmin
    minor_axis = galaxy.minor_axis_arcmin
    if (
        major_axis is None
        or minor_axis is None
        or not math.isfinite(major_axis)
        or not math.isfinite(minor_axis)
        or major_axis <= 0
        or minor_axis <= 0
    ):
        return

    center = galaxy.coordinates.icrs
    position_angle = galaxy.position_angle_deg
    ellipse_angle = (
        90 - position_angle % 180
        if position_angle is not None and math.isfinite(position_angle)
        else 0
    )
    major_radius = major_axis / 120
    minor_radius = minor_axis / 120
    angle_radians = math.radians(ellipse_angle)
    ra_extent = math.hypot(
        major_radius * math.cos(angle_radians),
        minor_radius * math.sin(angle_radians),
    )
    dec_extent = math.hypot(
        major_radius * math.sin(angle_radians),
        minor_radius * math.cos(angle_radians),
    )
    ax.add_patch(
        Ellipse(
            (center.ra.deg, center.dec.deg),
            width=major_axis / 60,
            height=minor_axis / 60,
            angle=ellipse_angle,
            fill=False,
            edgecolor=_HOST_GALAXY_COLOR,
            linewidth=0.8,
            zorder=2,
        )
    )
    ax.annotate(
        galaxy.name,
        xy=(center.ra.deg + ra_extent, center.dec.deg + dec_extent),
        xytext=(2, 2),
        textcoords="offset points",
        fontsize=4,
        color=_HOST_GALAXY_COLOR,
        ha="left",
        va="bottom",
        clip_on=True,
        zorder=4,
    )


def make_sky_chart(
    data,
    fov_deg: float = 0.5,
    mag_limit: float = 17.0,
    fmt: str = "png",
    width_cm: float = 8.0,
    height_cm: float = 6.0,
    dpi: int = 150,
    gaia_query_service: GaiaQueryService | None = None,
    chart_fov_deg: tuple[float, float] | None = None,
):
    """Create a tiny sky chart centered on the supernova."""
    return make_sky_charts(
        [data],
        fov_deg=fov_deg,
        mag_limit=mag_limit,
        fmt=fmt,
        width_cm=width_cm,
        height_cm=height_cm,
        dpi=dpi,
        gaia_query_service=gaia_query_service,
        chart_fov_deg=chart_fov_deg,
    )[0]


def make_sky_charts(
    data_list,
    fov_deg: float = 0.5,
    mag_limit: float = 17.0,
    fmt: str = "png",
    width_cm: float = 8.0,
    height_cm: float = 6.0,
    dpi: int = 150,
    gaia_query_service: GaiaQueryService | None = None,
    chart_fov_deg: tuple[float, float] | None = None,
):
    """Create charts using cached Gaia data, querying missing targets if needed."""
    targets = list(data_list)
    service = gaia_query_service or get_default_gaia_query_service()
    query_fov_deg = (
        max(fov_deg, *chart_fov_deg) if chart_fov_deg is not None else fov_deg
    )
    try:
        chart_results = service.get_stars_for_supernovae(
            targets,
            fov_deg=query_fov_deg,
            magnitude_limit=mag_limit,
        )
    except (OSError, ValueError, TypeError, AttributeError, ImportError):
        logger.exception("failed to obtain Gaia stars for sky charts")
        return [None] * len(targets)

    return [
        _make_sky_chart(
            data,
            chart_result.center,
            chart_result.stars,
            chart_fov_deg or (fov_deg, fov_deg),
            fmt,
            width_cm,
            height_cm,
            dpi,
        )
        if chart_result is not None
        else None
        for data, chart_result in zip(targets, chart_results)
    ]


def _make_sky_chart(
    data,
    center: SkyCoord,
    stars: Table,
    chart_fov_deg: tuple[float, float],
    fmt: str,
    width_cm: float,
    height_cm: float,
    dpi: int,
):
    try:
        if len(stars) == 0:
            logger.info("no stars found for sky chart of %s", getattr(data, "name", None))
            return None

        return _render_sky_chart(
            data, center, stars, chart_fov_deg, fmt, width_cm, height_cm, dpi
        )
    except (OSError, ValueError, TypeError, AttributeError, ImportError):
        logger.exception("failed to generate sky chart for %s", getattr(data, "name", None))
        return None


def _render_sky_chart(
    data,
    center: SkyCoord,
    stars: Table,
    fov_deg: float | tuple[float, float],
    fmt: str,
    width_cm: float,
    height_cm: float,
    dpi: int,
):
    # pylint: disable=import-outside-toplevel  # Heavy imports, lazy load matplotlib
    import matplotlib.pyplot as plt
    from astropy.coordinates import Angle
    from matplotlib.ticker import FuncFormatter

    ra_vals: list[float] = []
    dec_vals: list[float] = []
    for star in stars:
        if not isinstance(star, Row):
            raise TypeError("Sky chart star table returned a non-row entry")
        ra_vals.append(float(str(star["ra"])))
        dec_vals.append(float(str(star["dec"])))
    w_in = width_cm / 2.54
    h_in = height_cm / 2.54
    fig, ax = plt.subplots(figsize=(w_in, h_in), dpi=100)
    if isinstance(fov_deg, tuple):
        fov_width_deg, fov_height_deg = fov_deg
    else:
        fov_width_deg = fov_height_deg = fov_deg
    icrs_center = center.icrs
    if icrs_center is None:
        raise ValueError("Sky chart center could not be converted to ICRS")
    coordinate_text = str(icrs_center.to_string("decimal", precision=15))
    center_ra_text, center_dec_text = coordinate_text.split()
    center_ra = float(center_ra_text)
    center_dec = float(center_dec_text)
    ax.set_xlim(center_ra - fov_width_deg / 2, center_ra + fov_width_deg / 2)
    ax.set_ylim(center_dec - fov_height_deg / 2, center_dec + fov_height_deg / 2)
    ax.set_aspect("equal", adjustable="box")
    ax.scatter(
        ra_vals,
        dec_vals,
        s=_mag_to_marker_size(stars.columns["phot_g_mean_mag"]),
        marker="o",
        facecolors="black",
        edgecolors="none",
        linewidths=0,
    )
    host_galaxy = _find_openngc_host_galaxy(getattr(data, "host", None))
    if host_galaxy is not None:
        _add_host_galaxy_outline(ax, host_galaxy)
    ax.scatter(
        [center_ra],
        [center_dec],
        s=30,
        c="red",
        marker="+",
        linewidths=_SN_MARKER_LINE_WIDTH,
        zorder=3,
    )
    fov_width_arcmin = fov_width_deg * 60
    fov_height_arcmin = fov_height_deg * 60
    fov_label = (
        f"FOV: {fov_width_arcmin:g}′"
        if fov_width_deg == fov_height_deg
        else f"FOV: {fov_width_arcmin:g}′ × {fov_height_arcmin:g}′"
    )

    def ra_formatter(x, _=None):
        try:
            return Angle(x * u.deg).to_string(
                unit=u.hourangle, sep=":", precision=0, fields=3, pad=True
            )
        except (ValueError, TypeError, AttributeError):
            return f"{x:.2f}°"

    def dec_formatter(x, _=None):
        try:
            return Angle(x * u.deg).to_string(
                unit=u.deg, sep=":", precision=0, fields=3, alwayssign=True, pad=True
            )
        except (ValueError, TypeError, AttributeError):
            return f"{x:.2f}°"

    ax.xaxis.set_major_formatter(FuncFormatter(ra_formatter))
    ax.yaxis.set_major_formatter(FuncFormatter(dec_formatter))
    ax.set_xlabel("RA (J2000)", fontsize=_AXIS_FONT_SIZE)
    ax.set_ylabel("Dec (J2000)", fontsize=_AXIS_FONT_SIZE)
    ax.set_title(getattr(data, "name", "SN"), fontsize=8)
    ax.invert_xaxis()
    ax.tick_params(axis="x", rotation=0, labelsize=_TICK_FONT_SIZE)
    ax.tick_params(axis="y", labelsize=_TICK_FONT_SIZE)
    plt.tight_layout(rect=(0.0, 0.07, 1.0, 1.0))
    fig.text(
        0.01,
        0.015,
        fov_label,
        fontsize=_AXIS_FONT_SIZE,
        ha="left",
        va="bottom",
    )
    return save_matplotlib_figure(fig, fmt=fmt, dpi=dpi)


def _mag_to_marker_size(mags):
    try:
        # pylint: disable=import-outside-toplevel  # Lazy load numpy
        import numpy as _np

        arr = _np.array(mags, dtype=float)
        arr = _np.nan_to_num(arr, nan=99.0)
        marker_diameter = 2.0 * (1.0 - (_np.clip(arr, 0, 18) / 18.0))
        minimum_diameter = 0.2
        sizes = _np.maximum(marker_diameter**2, minimum_diameter**2)
        return sizes
    except (ValueError, TypeError, ImportError):
        logger.exception("error computing marker sizes from mags")
        return 4.0
