import json
import os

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

    captured = {}

    def capture_figure(fig, fmt="png", dpi=150):
        captured["figure"] = fig
        return b"\x89PNG\r\n\x1a\n"

    monkeypatch.setattr(plotutils, "save_matplotlib_figure", capture_figure)
    site = EarthLocation(lat=41.55 * u.deg, lon=2.09 * u.deg, height=224 * u.m)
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
        visibility=Visibility(True, []),
    )
    start = Time("2025-01-03T12:00:00")
    end = start + 24 * u.hour

    png_data = plotutils.make_visibility_overview_png(
        [supernova],
        site,
        min_altitude=30,
        observation_start=start,
        observation_end=end,
    )

    assert png_data == b"\x89PNG\r\n\x1a\n"
    figure = captured["figure"]
    ax = figure.axes[0]
    target_line = next(line for line in ax.lines if line.get_label() == "SN test")
    moon_line = next(line for line in ax.lines if line.get_label() == "Moon")
    assert len(target_line.get_xdata()) >= 200
    assert moon_line.get_linestyle() == "--"
    assert moon_line.get_color() == "#ff3030"
    assert any(patch.get_hatch() == "////" for patch in ax.patches)
    background_colors = {
        tuple(round(float(channel), 1) for channel in patch.get_facecolor()[:3])
        for patch in ax.patches
    }
    assert (0.0, 0.0, 0.0) in background_colors
    assert (1.0, 1.0, 1.0) in background_colors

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
        title="M 31 visibility",
    )

    assert png_data == b"\x89PNG\r\n\x1a\n"
    figure = captured["figure"]
    assert tuple(figure.get_size_inches()) == (6.0, 3.5)
    axis = figure.axes[0]
    target_line = next(line for line in axis.lines if line.get_label() == "M 31")
    moon_line = next(line for line in axis.lines if line.get_label() == "Moon")
    assert target_line.get_color() == "#0072B2"
    assert moon_line.get_color() == "#ff3030"
    assert axis.get_title() == "M 31 visibility"
    assert any(patch.get_hatch() == "////" for patch in axis.patches)

    plotutils.plt.close(figure)
