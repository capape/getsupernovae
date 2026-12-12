import json
import os
from datetime import timedelta, timezone
from types import SimpleNamespace

import astropy.units as u
import pytest
from astropy.coordinates import EarthLocation, SkyCoord
from astropy.time import Time

import app.reports.plotutils as plotutils
from app.models.galaxy import Galaxy
from app.models.snmodels import AxCordInTime, Supernova, Visibility

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "sample_supernova.json")


def test_visibility_plotter_offline_fixture():
    if not getattr(plotutils, "HAS_MATPLOTLIB", False):
        pytest.skip("matplotlib not available")

    with open(FIXTURE, "r", encoding="utf-8") as f:
        payload = json.load(f)

    az_list = []

    class SimpleCoord:
        def __init__(self, alt):
            self.alt = alt

    for item in payload["visibility"]["az_coords"]:
        t = Time(item["time"])
        coord = SimpleCoord(item["alt"] * u.deg)
        az_list.append(AxCordInTime(t, coord))

    vis = Visibility(True, az_list)

    sn = Supernova(
        name=payload.get("name", "test"),
        last_observed_date=None,
        mag=None,
        host=None,
        ra=None,
        decl=None,
        link=None,
        constellation=None,
        coordinates=None,
        first_observed=None,
        max_magnitude=None,
        max_magnitude_date=None,
        type=None,
        visibility=vis,
    )

    plotter = plotutils.VisibilityPlotter()
    img = plotter.make_image(sn)
    assert img is not None
    png_data = plotutils.make_visibility_curve_png(sn)
    assert png_data.startswith(b"\x89PNG\r\n\x1a\n")


def test_visibility_overview_includes_full_track_moon_and_altitude_limit(monkeypatch):
    if not getattr(plotutils, "HAS_MATPLOTLIB", False):
        pytest.skip("matplotlib not available")

    import matplotlib.dates as mdates

    captured = {}

    def capture_figure(fig, fmt="png", dpi=150):
        captured["figure"] = fig
        return b"\x89PNG\r\n\x1a\n"

    monkeypatch.setattr(plotutils, "save_matplotlib_figure", capture_figure)
    site = EarthLocation(lat=41.55 * u.deg, lon=2.09 * u.deg, height=224 * u.m)
    start = Time("2025-01-03T12:00:00")
    end = start + 24 * u.hour
    supernova = Supernova(
        name="SN test",
        last_observed_date=None,
        mag=None,
        host=None,
        ra=None,
        decl=None,
        link=None,
        constellation=None,
        coordinates=SkyCoord(ra=10 * u.deg, dec=20 * u.deg),
        first_observed=None,
        max_magnitude=None,
        max_magnitude_date=None,
        type=None,
        visibility=Visibility(
            True,
            [
                AxCordInTime(start + 2 * u.hour, SimpleNamespace(alt=30 * u.deg)),
                AxCordInTime(start + 7 * u.hour, SimpleNamespace(alt=40 * u.deg)),
            ],
        ),
    )

    def fixed_local_time(time):
        datetime_utc = time.to_datetime()
        if datetime_utc.tzinfo is None:
            datetime_utc = datetime_utc.replace(tzinfo=timezone.utc)
        return datetime_utc.astimezone(timezone(timedelta(hours=2)))

    monkeypatch.setattr(plotutils, "to_local_time", fixed_local_time)
    png_data = plotutils.make_visibility_overview_png(
        [supernova],
        site,
        min_altitude=30,
        observation_start=start,
        observation_end=end,
        show_observation_interval=True,
        figsize=(6.0, 3.5),
        title="SN test",
    )

    assert png_data == b"\x89PNG\r\n\x1a\n"
    figure = captured["figure"]
    ax = figure.axes[0]
    local_time_axis = figure.axes[1]
    target_line = next(line for line in ax.lines if line.get_label() == "SN test")
    moon_line = next(line for line in ax.lines if line.get_label() == "Moon")
    assert len(target_line.get_xdata()) >= 200
    assert moon_line.get_linestyle() == "--"
    assert moon_line.get_color() == "#ff3030"
    observation_lines = [
        line
        for line in ax.lines
        if line.get_label() == "_nolegend_" and line.get_linestyle() == "--"
    ]
    assert len(observation_lines) == 2
    observation_times = [line.get_xdata()[0] for line in observation_lines]
    assert observation_times == [
        (start + 2 * u.hour).to_datetime(),
        (start + 7 * u.hour).to_datetime(),
    ]
    assert [line.get_color() for line in observation_lines] == ["#008000", "#ff0000"]
    observation_arrows = [
        annotation
        for annotation in ax.texts
        if getattr(annotation, "arrow_patch", None) is not None
    ]
    assert len(observation_arrows) == 2
    assert [annotation.xyann for annotation in observation_arrows] == [(7, 0), (-7, 0)]
    assert all(
        annotation.arrow_patch.get_edgecolor() == (0.0, 1.0, 1.0, 1.0)
        for annotation in observation_arrows
    )
    assert all(annotation.xy[1] == 85 for annotation in observation_arrows)
    assert [annotation.xyann for annotation in observation_arrows] == [(7, 0), (-7, 0)]
    assert ax.get_title() == "SN test"
    assert any(patch.get_hatch() == "////" for patch in ax.patches)
    background_colors = {
        tuple(round(float(channel), 1) for channel in patch.get_facecolor()[:3])
        for patch in ax.patches
    }
    assert (0.0, 0.0, 0.0) in background_colors
    assert (1.0, 1.0, 1.0) in background_colors
    utc_start = start.to_datetime().replace(tzinfo=timezone.utc)
    utc_tick = mdates.date2num(utc_start)
    assert ax.xaxis.get_major_formatter()(utc_tick, 0) == "12:00"
    assert local_time_axis.xaxis.get_major_formatter()(utc_tick, 0) == "14:00"
    assert all(label.get_fontsize() == 6 for label in local_time_axis.get_xticklabels())
    renderer = figure.canvas.get_renderer()
    utc_label_boxes = [
        label.get_window_extent(renderer)
        for label in ax.get_xticklabels()
        if label.get_text()
    ]
    local_label_boxes = [
        label.get_window_extent(renderer)
        for label in local_time_axis.get_xticklabels()
        if label.get_text()
    ]
    assert max(box.y1 for box in local_label_boxes) < min(
        box.y0 for box in utc_label_boxes
    )
    xlabel_box = ax.xaxis.label.get_window_extent(renderer)
    assert (
        xlabel_box.y1 < min(box.y0 for box in local_label_boxes)
        or xlabel_box.y0 > max(box.y1 for box in local_label_boxes)
    )

    plotutils.plt.close(figure)


def test_visibility_plotter_draws_observation_markers(monkeypatch):
    if not getattr(plotutils, "HAS_MATPLOTLIB", False):
        pytest.skip("matplotlib not available")

    captured = {}

    def capture_figure(fig, fmt="png", dpi=150):
        captured["figure"] = fig
        return b"\x89PNG\r\n\x1a\n"

    monkeypatch.setattr(plotutils, "save_matplotlib_figure", capture_figure)
    start = Time("2025-01-03T12:00:00")
    target = Supernova(
        name="SN app",
        last_observed_date=None,
        mag=None,
        host=None,
        ra=None,
        decl=None,
        link=None,
        constellation=None,
        coordinates=None,
        first_observed=None,
        max_magnitude=None,
        max_magnitude_date=None,
        type=None,
        visibility=Visibility(
            True,
            [
                AxCordInTime(
                    start,
                    SimpleNamespace(alt=30 * u.deg),
                ),
                AxCordInTime(
                    start + 2 * u.hour,
                    SimpleNamespace(alt=45 * u.deg),
                ),
            ],
        ),
    )

    image = plotutils.VisibilityPlotter().make_image(target)

    assert image.startswith(b"\x89PNG\r\n\x1a\n")
    figure = captured["figure"]
    axis = figure.axes[0]
    observation_lines = [
        line
        for line in axis.lines
        if line.get_label() == "_nolegend_" and line.get_linestyle() == "--"
    ]
    assert [line.get_color() for line in observation_lines] == ["#008000", "#ff0000"]
    annotations = [
        annotation
        for annotation in axis.texts
        if getattr(annotation, "arrow_patch", None) is not None
    ]
    assert len(annotations) == 2
    assert [annotation.xy[1] for annotation in annotations] == [85, 85]
    assert [annotation.xyann for annotation in annotations] == [(7, 0), (-7, 0)]
    assert all(
        annotation.arrow_patch.get_edgecolor() == (0.0, 1.0, 1.0, 1.0)
        for annotation in annotations
    )
    plotutils.plt.close(figure)


def test_visibility_overview_style_renders_one_galaxy_in_landscape(monkeypatch):
    if not getattr(plotutils, "HAS_MATPLOTLIB", False):
        pytest.skip("matplotlib not available")

    captured = {}

    def capture_figure(fig, fmt="png", dpi=150):
        captured["figure"] = fig
        return b"\x89PNG\r\n\x1a\n"

    monkeypatch.setattr(plotutils, "save_matplotlib_figure", capture_figure)
    target = Galaxy(
        name="M 31",
        magnitude=3.4,
        major_axis_arcmin=190.0,
        minor_axis_arcmin=60.0,
        morphology="Spiral",
        hubble_type="Sb",
        constellation="Andromeda",
        coordinates=SkyCoord(ra=10 * u.deg, dec=41 * u.deg),
        source="SIMBAD",
        visibility=Visibility(True, []),
    )
    site = EarthLocation(lat=41.55 * u.deg, lon=2.09 * u.deg)
    start = Time("2025-01-03T12:00:00")
    end = start + 3 * u.hour

    png_data = plotutils.make_visibility_overview_png(
        [target],
        site,
        min_altitude=30,
        observation_start=start,
        observation_end=end,
        figsize=(6.0, 3.5),
        title="M 31",
    )

    assert png_data == b"\x89PNG\r\n\x1a\n"
    figure = captured["figure"]
    assert tuple(figure.get_size_inches()) == (6.0, 3.5)
    axis = figure.axes[0]
    target_line = next(line for line in axis.lines if line.get_label() == "M 31")
    moon_line = next(line for line in axis.lines if line.get_label() == "Moon")
    assert target_line.get_color() == "#0072B2"
    assert moon_line.get_color() == "#ff3030"
    assert axis.get_title() == "M 31"
    assert any(patch.get_hatch() == "////" for patch in axis.patches)

    plotutils.plt.close(figure)
