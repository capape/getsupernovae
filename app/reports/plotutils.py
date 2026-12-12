"""Plotting utilities for visibility graphs in PDF reports.

Provides VisibilityPlotter class for generating matplotlib-based visibility charts.
"""

import io

from reportlab.lib.utils import ImageReader
from typing import Optional, Tuple
import numpy as np
import astropy.units as u
from astropy.time import Time
from astropy.coordinates import AltAz, EarthLocation, get_body, get_sun

# matplotlib is optional; use Agg backend for non-GUI plotting
try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker

    HAS_MATPLOTLIB = True
except (ImportError, AttributeError, OSError):
    HAS_MATPLOTLIB = False

from datetime import datetime, timezone

import astropy.units as u
from astropy.time import Time

try:
    from astropy.coordinates import AltAz, get_moon

    HAS_GET_MOON = True
except (ImportError, AttributeError):
    from astropy.coordinates import AltAz

    HAS_GET_MOON = False
from app.utils.snparser import format_iso_datetime
from app.utils.time_utils import to_local_time


def save_matplotlib_figure(fig, fmt: str = "png", dpi: int = 150):
    """Save matplotlib figure to buffer and return appropriate object.

    Args:
        fig: Matplotlib figure object
        fmt: Output format ('png' or 'svg')
        dpi: DPI for PNG output (ignored for SVG)

    Returns:
        For PNG: ImageReader object (for ReportLab)
        For ``fmt="png_bytes"``: encoded PNG bytes
        For SVG: io.BytesIO containing SVG data
    """
    bio = io.BytesIO()
    if fmt == "svg":
        fig.savefig(bio, format="svg")
        plt.close(fig)
        bio.seek(0)
        return bio

    fig.savefig(bio, format="png", dpi=dpi)
    plt.close(fig)
    bio.seek(0)
    if fmt == "png_bytes":
        return bio.getvalue()
    return ImageReader(bio)


def _add_observation_interval_markers(ax, start_time, end_time):
    markers = (
        (start_time, "#008000", (7, 0)),
        (end_time, "#ff0000", (-7, 0)),
    )
    for observation_time, line_color, arrow_offset in markers:
        ax.axvline(
            observation_time,
            color=line_color,
            linestyle="--",
            linewidth=1.0,
            zorder=3,
            label="_nolegend_",
        )
        ax.annotate(
            "",
            xy=(observation_time, 85),
            xycoords="data",
            xytext=arrow_offset,
            textcoords="offset points",
            arrowprops={
                "arrowstyle": "<-",
                "color": "#00ffff",
                "linewidth": 1.0,
                "mutation_scale": 7,
                "shrinkA": 0,
                "shrinkB": 0,
            },
            annotation_clip=False,
            zorder=8,
        )


class VisibilityPlotter:  # pylint: disable=too-few-public-methods
    """Helper to create visibility charts for supernovas.

    By default `make_image()` returns a ReportLab `ImageReader` so it can be
    embedded directly into PDFs via `canvas.drawImage`.

    Use `fmt="svg"` for an SVG buffer or `fmt="png_bytes"` for encoded PNG
    bytes that can be displayed by Tkinter.

    Usage:
        plotter = VisibilityPlotter()
        svg_bytes = plotter.make_image(data)            # BytesIO (SVG)
        img = plotter.make_image(data, fmt='png')  # ImageReader (PNG)
    """

    def __init__(self, width_cm: float = 8.0, height_cm: float = 6.0, dpi: int = 150):
        self.width_cm = width_cm
        self.height_cm = height_cm
        self.dpi = dpi

    def make_image(self, data, fmt: str = "png", show_moon: bool = False, location=None):
        """Render the visibility plot.

        Args:
            data: object with `visibility.az_coords` iterable of objects with
                  `.time` (astropy Time-like) and `.coord.alt` (Angle-like).
            fmt: 'png' (default), 'png_bytes', or 'svg'.

        Returns:
            If fmt == 'png': a `reportlab.lib.utils.ImageReader` suitable for
                `canvas.drawImage`.
            If fmt == 'svg': an `io.BytesIO` containing the SVG bytes.
            If fmt == 'png_bytes': encoded PNG bytes.
            Returns `None` on error or if matplotlib is unavailable.
        """

        if not HAS_MATPLOTLIB:
            return None
        try:
            times = []
            alts = []
            for ac in data.visibility.az_coords:
                try:
                    # prefer local time for plotting so PDF images use local times
                    dt = to_local_time(ac.time)
                    if dt is None:
                        # fallback to astropy conversion
                        dt = ac.time.to_datetime()
                except (AttributeError, TypeError, ValueError):
                    try:
                        dt = datetime.strptime(format_iso_datetime(ac.time), "%Y-%m-%dT%H:%M:%SZ")
                    except Exception:
                        dt = None
                if dt is not None:
                    times.append(dt)
                alts.append(ac.coord.alt.to_value(u.deg))

            if not times:
                return None

            w_in = self.width_cm / 2.54
            h_in = self.height_cm / 2.54
            fig, ax = plt.subplots(figsize=(w_in, h_in), dpi=100)
            # plot supernova altitude curve and label it with the supernova name
            sn_label = getattr(data, "name", "Supernova")
            ax.plot(times, alts, color="#1f77b4", linewidth=1, label=sn_label)
            ax.fill_between(times, alts, 0, color="#c6dbef", alpha=0.3)
            _add_observation_interval_markers(ax, times[0], times[-1])
            # optionally plot moon altitude for the same times if requested
            if show_moon and location is not None and HAS_GET_MOON:
                try:
                    t_astropy = Time(times)
                    moon_coord = get_moon(t_astropy)
                    aa = AltAz(obstime=t_astropy, location=location)
                    moon_altaz = moon_coord.transform_to(aa)
                    moon_alts = [ma.alt.to_value(u.deg) for ma in moon_altaz]
                    ax.plot(
                        times,
                        moon_alts,
                        color="#666666",
                        linestyle="--",
                        linewidth=1,
                        label="Moon",
                    )
                    # shade when moon above horizon
                    try:
                        # pylint: disable=import-outside-toplevel  # Lazy load numpy
                        import numpy as _np

                        moon_arr = _np.array(moon_alts)
                        ax.fill_between(
                            times,
                            moon_arr,
                            0,
                            where=moon_arr > 0,
                            color="#999999",
                            alpha=0.12,
                        )
                    except (ValueError, TypeError, AttributeError):
                        pass
                except (AttributeError, TypeError, ValueError, ImportError):
                    # best-effort: if moon calculation fails, continue without it
                    pass
            # Add legend for supernova and moon
            try:
                ax.legend(fontsize=7, frameon=False, loc="upper right")
            except (AttributeError, TypeError, ValueError):
                pass
            ax.set_ylim(0, 90)
            ax.set_ylabel("Alt (deg)", fontsize=8)
            ax.set_xlabel("Time (local)", fontsize=8)
            ax.tick_params(axis="both", which="major", labelsize=7)
            # rotate x-axis labels vertically (time and date fully vertical)
            fig.autofmt_xdate(rotation=90, ha="center")
            plt.tight_layout()

            return save_matplotlib_figure(fig, fmt=fmt, dpi=self.dpi)
        except (OSError, ValueError, TypeError, AttributeError):
            return None


def make_visibility_curve_png(data) -> Optional[bytes]:
    """Render one supernova's visibility curve as PNG bytes for Tkinter."""
    plotter = VisibilityPlotter(width_cm=6.0, height_cm=3.5, dpi=90)
    image = plotter.make_image(data, fmt="png_bytes")
    return image if isinstance(image, bytes) else None


def astronomical_dawn(location: EarthLocation, date: Time) -> Optional[Time]:
    """
    Return astronomical dawn (Time) for the given location and date.
    Returns None if no dawn found in +/-12h window (polar day/night).
    """
    # search window: ±12 hours around date
    steps = 288  # 5-minute sampling over 24 h (288 * 5 min = 1440 min)
    jd_start = (date - 12 * u.hour).jd
    jd_end = (date + 12 * u.hour).jd
    jds = np.linspace(jd_start, jd_end, steps)
    times = Time(jds, format="jd")
    altaz = AltAz(obstime=times, location=location)
    sun_alt = get_sun(times).transform_to(altaz).alt.to(u.deg).value

    target = -18.0
    idx = np.where((sun_alt[:-1] < target) & (sun_alt[1:] >= target))[0]
    if len(idx) == 0:
        return None

    i = idx[0]
    # linear interpolation between times[i] and times[i+1]
    a1, a2 = sun_alt[i], sun_alt[i + 1]
    t1, t2 = times[i], times[i + 1]
    if a2 == a1:
        return t1
    frac = (target - a1) / (a2 - a1)
    return Time(t1.jd + frac * (t2.jd - t1.jd), format="jd")


def astronomical_set(location: EarthLocation, date: Time) -> Optional[Time]:
    """
    Return astronomical sunset (Time) for the given location and date.
    Returns None if no set is found in ±12h window (polar day/night).
    """
    # search window: ±12 hours around date
    steps = 288  # 5-min sampling over 24h
    jd_start = (date - 12 * u.hour).jd
    jd_end = (date + 12 * u.hour).jd
    jds = np.linspace(jd_start, jd_end, steps)
    times = Time(jds, format="jd")
    aa = AltAz(obstime=times, location=location)
    sun_alt = get_sun(times).transform_to(aa).alt.to(u.deg).value

    target = -18.0
    # find descending crossing: above (>=) then below (<)
    idx = np.where((sun_alt[:-1] >= target) & (sun_alt[1:] < target))[0]
    if len(idx) == 0:
        return None

    i = idx[0]
    a1, a2 = sun_alt[i], sun_alt[i + 1]
    t1, t2 = times[i], times[i + 1]
    if a2 == a1:
        return t1
    frac = (target - a1) / (a2 - a1)
    return Time(t1.jd + frac * (t2.jd - t1.jd), format="jd")


def _sample_visibility(data):
    """Return valid (time, altitude) pairs from filtered visibility samples."""
    samples = []
    visibility = getattr(data, "visibility", None)
    for sample in getattr(visibility, "az_coords", []):
        try:
            samples.append((sample.time, float(sample.coord.alt.to_value(u.deg))))
        except (AttributeError, TypeError, ValueError):
            continue
    return samples


def _overview_time_range(supernovas, observation_start, observation_end):
    """Use the report interval, falling back to available visibility samples."""
    if observation_start is not None and observation_end is not None:
        start, end = Time(observation_start), Time(observation_end)
    else:
        sample_times = [
            sample[0] for data in supernovas for sample in _sample_visibility(data)
        ]
        if not sample_times:
            return None
        start = min(sample_times, key=lambda time: time.jd)
        end = max(sample_times, key=lambda time: time.jd)

    if end <= start:
        return None
    return start, end


def make_visibility_overview_image(
    supernovas,
    location: EarthLocation,
    min_altitude: float = 0.0,
    observation_start=None,
    observation_end=None,
    fmt: str = "png",
    figsize: Tuple[float, float] = (8.0, 10.0),
    title: str = "Supernovae",
    show_observation_interval: bool = False,
):
    """Create the shared visibility-overview chart for one or more targets.

    Full coordinate tracks are used when the report interval is available, so
    portions below the configured visibility limit are included. Set ``fmt``
    to ``"png_bytes"`` for a PNG suitable for display in a Tkinter window.
    """
    if not HAS_MATPLOTLIB or not supernovas:
        return None

    time_range = _overview_time_range(supernovas, observation_start, observation_end)
    if time_range is None:
        return None
    start, end = time_range
    duration_minutes = float((end - start).to_value(u.minute))
    sample_count = max(2, int(np.ceil(duration_minutes / 5.0)) + 1)
    times = start + np.linspace(0.0, duration_minutes, sample_count) * u.minute
    datetimes = times.to_datetime()
    altaz_frame = AltAz(obstime=times, location=location)

    fig, ax = plt.subplots(figsize=figsize, dpi=120)
    try:
        sun_altitudes = np.asarray(
            get_sun(times).transform_to(altaz_frame).alt.to_value(u.deg), dtype=float
        )
        twilight_colors = ("#d5d5d5", "#a9a9a9", "#777777")
        for index in range(len(datetimes) - 1):
            sun_altitude = (sun_altitudes[index] + sun_altitudes[index + 1]) / 2.0
            if sun_altitude > 0:
                color = "white"
            elif sun_altitude > -6:
                color = twilight_colors[0]
            elif sun_altitude > -12:
                color = twilight_colors[1]
            elif sun_altitude > -18:
                color = twilight_colors[2]
            else:
                color = "black"
            ax.axvspan(datetimes[index], datetimes[index + 1], color=color, zorder=0)

        altitude_limit = min(90.0, max(0.0, float(min_altitude)))
        if altitude_limit > 0:
            ax.axhspan(
                0,
                altitude_limit,
                facecolor="#f28e2b",
                edgecolor="#e67e22",
                alpha=0.28,
                hatch="////",
                linewidth=0.0,
                zorder=1,
            )
            ax.axhline(
                altitude_limit, color="#e67e22", linestyle="--", linewidth=0.8, zorder=3
            )

        colors = (
            "#0072B2",
            "#D55E00",
            "#009E73",
            "#CC79A7",
            "#E69F00",
            "#56B4E9",
            "#F0E442",
            "#44AA99",
            "#AA4499",
            "#332288",
        )
        plotted_count = 0
        for index, data in enumerate(supernovas):
            visibility_samples = _sample_visibility(data)
            coordinates = getattr(data, "coordinates", None)
            if coordinates is not None:
                altitudes = np.asarray(
                    coordinates.transform_to(altaz_frame).alt.to_value(u.deg), dtype=float
                )
                curve_times = datetimes
            else:
                if not visibility_samples:
                    continue
                curve_times = Time([sample[0] for sample in visibility_samples]).to_datetime()
                altitudes = [sample[1] for sample in visibility_samples]

            color = colors[index % len(colors)]
            ax.plot(
                curve_times,
                altitudes,
                color=color,
                linewidth=1.2,
                label=getattr(data, "name", "Supernova"),
                zorder=4,
            )
            peak_index = int(np.argmax(altitudes))
            ax.annotate(
                getattr(data, "name", "Supernova"),
                (curve_times[peak_index], altitudes[peak_index]),
                xytext=(3, 3),
                textcoords="offset points",
                color=color,
                fontsize=6,
                zorder=5,
            )
            if show_observation_interval and visibility_samples:
                visible_times = Time(
                    [visibility_samples[0][0], visibility_samples[-1][0]]
                ).to_datetime()
                _add_observation_interval_markers(ax, *visible_times)
            plotted_count += 1

        if not plotted_count:
            plt.close(fig)
            return None

        moon_altitudes = np.asarray(
            get_body("moon", times, location=location)
            .transform_to(altaz_frame)
            .alt.to_value(u.deg),
            dtype=float,
        )
        ax.plot(
            datetimes,
            moon_altitudes,
            color="#ff3030",
            linestyle="--",
            linewidth=1.2,
            label="Moon",
            zorder=6,
        )
        moon_peak = int(np.argmax(moon_altitudes))
        ax.annotate(
            "Moon",
            (datetimes[moon_peak], moon_altitudes[moon_peak]),
            xytext=(3, 3),
            textcoords="offset points",
            color="#ff3030",
            fontsize=7,
            zorder=7,
        )

        ax.set_xlim(datetimes[0], datetimes[-1])
        ax.set_ylim(0, 90)
        ax.set_ylabel("Altitude (deg)")
        ax.set_xlabel("Time (UTC)", labelpad=24)
        ax.xaxis.set_major_formatter(
            mdates.DateFormatter("%H:%M", tz=timezone.utc)
        )
        ax.tick_params(axis="both", labelsize=8)
        ax.grid(True, linestyle=":", linewidth=0.5, color="#777777", alpha=0.65, zorder=2)
        ax.set_title(title)

        def local_time_formatter(value, _):
            utc_datetime = mdates.num2date(value, tz=timezone.utc)
            local_datetime = to_local_time(Time(utc_datetime))
            return "" if local_datetime is None else local_datetime.strftime("%H:%M")

        local_time_axis = ax.twiny()
        local_time_axis.set_xticks(ax.get_xticks())
        local_time_axis.set_xlim(ax.get_xlim())
        local_time_axis.xaxis.set_ticks_position("bottom")
        local_time_axis.xaxis.set_label_position("bottom")
        local_time_axis.spines["bottom"].set_position(("outward", 20))
        local_time_axis.set_frame_on(False)
        for spine in local_time_axis.spines.values():
            spine.set_visible(False)
        local_time_axis.yaxis.set_visible(False)
        local_time_axis.xaxis.set_major_formatter(
            mticker.FuncFormatter(local_time_formatter)
        )
        local_time_axis.tick_params(axis="x", labelsize=6, length=0, pad=1)

        fig.autofmt_xdate(rotation=0, ha="center")
        fig.tight_layout()
        return save_matplotlib_figure(fig, fmt=fmt, dpi=150)
    except (AttributeError, TypeError, ValueError, OSError):
        plt.close(fig)
        raise


def make_visibility_overview_png(
    supernovas,
    location: EarthLocation,
    min_altitude: float = 0.0,
    observation_start=None,
    observation_end=None,
    figsize: Tuple[float, float] = (8.0, 10.0),
    title: str = "Supernovae",
    show_observation_interval: bool = False,
) -> Optional[bytes]:
    """Render the shared visibility-overview style as PNG bytes."""
    image = make_visibility_overview_image(
        supernovas,
        location,
        min_altitude=min_altitude,
        observation_start=observation_start,
        observation_end=observation_end,
        show_observation_interval=show_observation_interval,
        fmt="png_bytes",
        figsize=figsize,
        title=title,
    )
    if image is None:
        return None
    if not isinstance(image, bytes):
        raise TypeError("Visibility overview did not render as PNG bytes")
    return image
