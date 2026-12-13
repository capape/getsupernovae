"""Tests for Gaia-backed SkyChart queries."""

from io import BytesIO
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import astropy.units as u
from astropy.coordinates import SkyCoord
from astropy.table import Table
from PIL import Image

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.reports.report_pdf import make_sky_chart_image, make_sky_chart_images
from app.services.gaia_query_service import GaiaQueryResult
from app.ui.visibility_chart_window import VisibilityChartWindow
from app.utils.skychart import (
    _find_openngc_host_galaxy,
    _mag_to_marker_size,
    _render_sky_chart,
    make_sky_charts,
)


class TestSkyChart(unittest.TestCase):
    def test_host_galaxy_lookup_accepts_messier_designation(self):
        galaxy = _find_openngc_host_galaxy("M33")

        self.assertIsNotNone(galaxy)
        self.assertEqual(galaxy.name, "NGC0598")

    def test_on_screen_sky_chart_has_a_minimum_width_of_1024_pixels(self):
        parent = Mock()
        parent.winfo_screenwidth.return_value = 800
        parent.winfo_screenheight.return_value = 800
        image_buffer = BytesIO()
        Image.new("RGB", (1200, 1400), "white").save(image_buffer, format="PNG")

        with patch(
            "app.ui.visibility_chart_window.ctk.CTkToplevel"
        ) as window, patch(
            "app.ui.visibility_chart_window.ctk.CTkImage"
        ) as image, patch("app.ui.visibility_chart_window.ctk.CTkLabel"):
            VisibilityChartWindow(
                parent, "SkyChart", image_buffer.getvalue(), min_width=1024
            )

        self.assertGreaterEqual(image.call_args.kwargs["size"][0], 1024)
        window.return_value.title.assert_called_once_with("SkyChart")

    def test_chart_axes_keep_square_scale_and_small_labels_without_rotating_x_ticks(self):
        import matplotlib.pyplot as plt

        center = SkyCoord(12.3456 * u.deg, 12.3456 * u.deg, frame="icrs")
        stars = Table(
            rows=[(12.3456, 12.3456, 10.0)],
            names=("ra", "dec", "phot_g_mean_mag"),
        )
        data = SimpleNamespace(name="SN test")

        with patch("app.utils.skychart.save_matplotlib_figure", return_value="chart") as save:
            result = _render_sky_chart(data, center, stars, 0.5, "png", 8.0, 6.0, 150)

        figure = save.call_args.args[0]
        try:
            axis = figure.axes[0]
            figure.canvas.draw()
            axes_box = axis.get_window_extent()

            self.assertEqual(result, "chart")
            self.assertAlmostEqual(axes_box.width / axes_box.height, 1.0, places=2)
            self.assertEqual(axis.xaxis.get_major_formatter()(12.3456, 0), "00:49:23")
            self.assertEqual(axis.yaxis.get_major_formatter()(12.3456, 0), "+12:20:44")
            self.assertEqual(axis.xaxis.label.get_fontsize(), 5)
            self.assertEqual(axis.yaxis.label.get_fontsize(), 5)
            self.assertTrue(all(label.get_fontsize() == 3 for label in axis.get_xticklabels()))
            self.assertTrue(all(label.get_rotation() == 0 for label in axis.get_xticklabels()))
            self.assertTrue(all(label.get_fontsize() == 3 for label in axis.get_yticklabels()))
            self.assertEqual(figure.texts[0].get_text(), "FOV: 30′")
            self.assertEqual(figure.texts[0].get_fontsize(), 5)
            self.assertEqual(len(axis.texts), 0)
            star_colors = axis.collections[0].get_facecolors()
            self.assertTrue((star_colors[0] == [0, 0, 0, 1]).all())
            self.assertEqual(axis.collections[0].get_linewidths().tolist(), [0])
            self.assertEqual(axis.collections[1].get_linewidths().tolist(), [0.6])
        finally:
            plt.close(figure)

    def test_chart_draws_host_galaxy_outline_from_catalog_dimensions(self):
        import matplotlib.pyplot as plt

        center = SkyCoord(12 * u.deg, 34 * u.deg, frame="icrs")
        target = SimpleNamespace(name="SN test", host="NGC 1")
        stars = Table(
            rows=[(12.0, 34.0, 10.0)],
            names=("ra", "dec", "phot_g_mean_mag"),
        )
        host_galaxy = SimpleNamespace(
            coordinates=SkyCoord(12.01 * u.deg, 34.02 * u.deg, frame="icrs"),
            major_axis_arcmin=6.0,
            minor_axis_arcmin=3.0,
            position_angle_deg=45.0,
            name="NGC 1",
        )

        with patch(
            "app.utils.skychart._find_openngc_host_galaxy",
            return_value=host_galaxy,
        ) as find_host, patch(
            "app.utils.skychart.save_matplotlib_figure", return_value="chart"
        ) as save:
            result = _render_sky_chart(
                target, center, stars, 0.5, "png", 8.0, 6.0, 150
            )

        figure = save.call_args.args[0]
        try:
            self.assertEqual(result, "chart")
            find_host.assert_called_once_with("NGC 1")
            self.assertEqual(len(figure.axes[0].patches), 1)
            ellipse = figure.axes[0].patches[0]
            self.assertEqual(ellipse.center, (12.01, 34.02))
            self.assertEqual(ellipse.width, 0.1)
            self.assertEqual(ellipse.height, 0.05)
            self.assertEqual(ellipse.angle, 45.0)
            self.assertEqual(ellipse.get_edgecolor(), (167 / 255, 199 / 255, 231 / 255, 1))
            self.assertFalse(ellipse.get_fill())
            self.assertEqual(figure.axes[0].texts[0].get_text(), "NGC 1")
            self.assertEqual(figure.axes[0].texts[0].get_fontsize(), 4)
        finally:
            plt.close(figure)

    def test_rectangular_chart_uses_profile_fov_and_queries_larger_dimension(self):
        import matplotlib.pyplot as plt

        center = SkyCoord(12 * u.deg, 34 * u.deg, frame="icrs")
        target = SimpleNamespace(name="SN test", coordinates=center)
        stars = Table(
            rows=[(12.0, 34.0, 10.0)],
            names=("ra", "dec", "phot_g_mean_mag"),
        )
        service = Mock()
        service.get_stars_for_supernovae.return_value = [
            GaiaQueryResult(center, stars)
        ]

        with patch(
            "app.utils.skychart.save_matplotlib_figure", return_value="chart"
        ) as save:
            result = make_sky_charts(
                [target],
                fov_deg=0.25,
                chart_fov_deg=(0.5, 0.75),
                gaia_query_service=service,
            )

        service.get_stars_for_supernovae.assert_called_once_with(
            [target], fov_deg=0.75, magnitude_limit=17.0
        )
        self.assertEqual(result, ["chart"])
        figure = save.call_args.args[0]
        try:
            axis = figure.axes[0]
            self.assertAlmostEqual(abs(axis.get_xlim()[1] - axis.get_xlim()[0]), 0.5)
            self.assertAlmostEqual(abs(axis.get_ylim()[1] - axis.get_ylim()[0]), 0.75)
            self.assertEqual(figure.texts[0].get_text(), "FOV: 30′ × 45′")
        finally:
            plt.close(figure)

    def test_make_sky_charts_filters_batch_results_per_center(self):
        centers = [
            SkyCoord(0 * u.deg, 0 * u.deg, frame="icrs"),
            SkyCoord(10 * u.deg, 0 * u.deg, frame="icrs"),
        ]
        targets = [
            SimpleNamespace(name="SN one", coordinates=centers[0]),
            SimpleNamespace(name="SN two", coordinates=centers[1]),
        ]
        chart_results = [
            GaiaQueryResult(
                centers[0],
                Table(
                    rows=[(0.0, 0.0, 10.0)],
                    names=("ra", "dec", "phot_g_mean_mag"),
                ),
            ),
            GaiaQueryResult(
                centers[1],
                Table(
                    rows=[(10.0, 0.0, 12.0)],
                    names=("ra", "dec", "phot_g_mean_mag"),
                ),
            ),
        ]
        service = Mock()
        service.get_stars_for_supernovae.return_value = chart_results

        with patch(
            "app.utils.skychart._render_sky_chart",
            side_effect=["chart one", "chart two"],
        ) as render:
            charts = make_sky_charts(targets, gaia_query_service=service)

        self.assertEqual(charts, ["chart one", "chart two"])
        service.get_stars_for_supernovae.assert_called_once_with(
            targets, fov_deg=0.5, magnitude_limit=17.0
        )
        self.assertEqual(render.call_count, 2)

    def test_chart_handles_empty_gaia_results(self):
        center = SkyCoord(12, 34, unit="deg")
        target = SimpleNamespace(name="SN test", coordinates=center)
        empty_result = GaiaQueryResult(
            center,
            Table(names=("ra", "dec", "phot_g_mean_mag"), dtype=("f8", "f8", "f4")),
        )
        service = Mock()
        service.get_stars_for_supernovae.return_value = [empty_result]

        with patch("app.utils.skychart.get_default_gaia_query_service", return_value=service):
            self.assertIsNone(make_sky_chart_image(target))

        service.get_stars_for_supernovae.assert_called_once()

    @patch("app.reports.report_pdf.make_sky_chart", return_value=object())
    def test_sky_chart_fov_is_converted_from_arcminutes_to_degrees(self, make_chart):
        data = SimpleNamespace(name="SN test")

        make_sky_chart_image(data)
        make_chart.assert_called_once_with(data, fov_deg=0.5, fmt="png")

        make_chart.reset_mock()
        make_sky_chart_image(data, fov_arcmin=45.0)
        make_chart.assert_called_once_with(data, fov_deg=0.75, fmt="png")

    @patch("app.reports.report_pdf.make_sky_charts", return_value=["one", "two"])
    def test_sky_chart_images_batch_targets_and_convert_fov(self, make_charts):
        targets = [SimpleNamespace(name="SN one"), SimpleNamespace(name="SN two")]

        images = make_sky_chart_images(targets, fov_arcmin=45.0)

        self.assertEqual(images, ["one", "two"])
        make_charts.assert_called_once_with(targets, fov_deg=0.75, fmt="png")

    def test_sky_chart_star_diameter_decreases_with_magnitude(self):
        sizes = _mag_to_marker_size([0.0, 3.0, 6.0, 9.0, 12.0, 15.0, 18.0])
        diameters = sizes**0.5
        expected_diameters = [2.0, 5 / 3, 4 / 3, 1.0, 2 / 3, 1 / 3, 0.2]

        for actual, expected in zip(diameters.tolist(), expected_diameters):
            self.assertAlmostEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
