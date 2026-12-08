q"""Tests for SkyChart's VizieR endpoint configuration."""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import astropy.units as u
from astropy.coordinates import SkyCoord

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.reports.report_pdf import make_sky_chart_image


class TestSkyChart(unittest.TestCase):
    @patch("app.utils.skychart.HAS_ASTROQUERY", True)
    @patch(
        "app.utils.skychart.load_api_urls",
        return_value={"vizier": "https://mirror.example.org"},
    )
    @patch("app.utils.skychart.Vizier")
    def test_uses_configured_vizier_server(self, vizier_class, _load_api_urls):
        vizier_class.return_value.query_region.return_value = []
        data = SimpleNamespace(
            name="SN test",
            coordinates=SkyCoord(12 * u.deg, 34 * u.deg, frame="icrs"),
        )

        self.assertIsNone(make_sky_chart_image(data))

        vizier_class.assert_called_once_with(
            columns=["RAJ2000", "DEJ2000", "Gmag"],
            column_filters={"Gmag": "<17.0"},
            row_limit=5000,
            vizier_server="mirror.example.org",
        )


if __name__ == "__main__":
    unittest.main()
