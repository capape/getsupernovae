"""Tests for Gaia-backed SkyChart queries."""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import astropy.units as u
from astropy.coordinates import SkyCoord
from astropy.table import Table

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.reports.report_pdf import make_sky_chart_image
from app.utils.skychart import _query_gaia_stars


class TestSkyChart(unittest.TestCase):
    @patch("app.utils.skychart.load_api_urls", return_value={"gaia": "https://gaia.example/"})
    @patch("app.utils.skychart.GaiaClass")
    def test_query_uses_gaia_archive_and_chart_constraints(
        self, gaia_class, _load_api_urls
    ):
        results = Table(names=("ra", "dec", "phot_g_mean_mag"), dtype=("f8", "f8", "f4"))
        gaia = gaia_class.return_value
        gaia.launch_job_async.return_value.get_results.return_value = results

        returned = _query_gaia_stars(
            SkyCoord(12 * u.deg, 34 * u.deg, frame="icrs"),
            radius_deg=0.25,
            mag_limit=17.0,
        )

        self.assertIs(returned, results)
        gaia_class.assert_called_once_with(gaia_tap_server="https://gaia.example/")
        query = gaia.launch_job_async.call_args.args[0]
        self.assertIn("SELECT TOP 5000 ra, dec, phot_g_mean_mag", query)
        self.assertIn("FROM gaiadr3.gaia_source", query)
        self.assertIn(
            "CIRCLE('ICRS', 12.000000000000, 34.000000000000, ",
            query,
        )
        self.assertIn("0.250000000000)", query)
        self.assertIn("phot_g_mean_mag < 17.000000", query)
        self.assertEqual(
            gaia.launch_job_async.call_args.kwargs,
            {"dump_to_file": False, "verbose": False},
        )

    def test_chart_handles_empty_gaia_results(self):
        data = SimpleNamespace(
            name="SN test",
            coordinates=SkyCoord(12, 34, unit="deg"),
        )

        with patch("app.utils.skychart.HAS_ASTROQUERY", True), patch(
            "app.utils.skychart._query_gaia_stars", return_value=Table()
        ) as query:
            self.assertIsNone(make_sky_chart_image(data))

        query.assert_called_once()


if __name__ == "__main__":
    unittest.main()
