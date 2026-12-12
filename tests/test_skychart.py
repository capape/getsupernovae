"""Tests for Gaia-backed SkyChart queries."""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import astropy.units as u
from astropy.coordinates import SkyCoord
from astropy.table import Table

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.reports.report_pdf import make_sky_chart_image, make_sky_chart_images
from app.services.gaia_query_service import GaiaQueryResult
from app.utils.skychart import _mag_to_marker_size, _render_sky_chart, make_sky_charts


class TestSkyChart(unittest.TestCase):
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
            self.assertTrue(all(label.get_fontsize() == 5 for label in axis.get_xticklabels()))
            self.assertTrue(all(label.get_rotation() == 0 for label in axis.get_xticklabels()))
            self.assertTrue(all(label.get_fontsize() == 5 for label in axis.get_yticklabels()))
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
        expected_diameters = [4.0, 10 / 3, 8 / 3, 2.0, 4 / 3, 2 / 3, 4 / 17]

        for actual, expected in zip(diameters.tolist(), expected_diameters):
            self.assertAlmostEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
