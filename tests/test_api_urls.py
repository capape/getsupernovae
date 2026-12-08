"""Tests for persisted third-party API endpoint configuration."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config.snconfig import DEFAULT_API_URLS, load_api_urls, save_api_urls
from app.services.provider import NetworkRochesterProvider
from app.utils.snparser import _parse_row_safe
from bs4 import BeautifulSoup


class TestApiUrls(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp_dir.name) / "api_urls.json")
        self.config_env = patch.dict(
            os.environ, {"GETSUPERNOVAE_CONFIG_DIR": self.temp_dir.name}
        )
        self.config_env.start()

    def tearDown(self):
        self.config_env.stop()
        self.temp_dir.cleanup()

    def test_load_returns_defaults_when_file_is_missing(self):
        self.assertEqual(load_api_urls(self.path), DEFAULT_API_URLS)

    def test_save_and_load_custom_urls(self):
        configured = {
            **DEFAULT_API_URLS,
            "rochester": "https://mirror.example.org/snactive.html",
        }

        save_api_urls(configured, self.path)

        self.assertEqual(load_api_urls(self.path), configured)

    def test_load_fills_missing_or_invalid_values_with_defaults(self):
        with open(self.path, "w", encoding="utf-8") as file:
            json.dump({"simbad": "ftp://invalid.example.org/query"}, file)

        configured = load_api_urls(self.path)

        self.assertEqual(configured["simbad"], DEFAULT_API_URLS["simbad"])
        self.assertEqual(configured["rochester"], DEFAULT_API_URLS["rochester"])

    def test_save_rejects_non_http_urls(self):
        with self.assertRaises(ValueError):
            save_api_urls({**DEFAULT_API_URLS, "rochester": "not a URL"}, self.path)

    def test_network_provider_reads_current_endpoint(self):
        provider = NetworkRochesterProvider()
        custom_urls = {
            **DEFAULT_API_URLS,
            "rochester": "https://mirror.example.org/snactive.html",
        }

        with patch("app.services.provider.load_api_urls", return_value=custom_urls):
            self.assertEqual(provider.source, custom_urls["rochester"])

    def test_parse_row_resolves_links_against_configured_mirror(self):
        row = BeautifulSoup(
            '<tr><td><a href="../object/sn.html">SN</a></td><td>Host</td>'
            "<td>12:34:56</td><td>+12:34:56</td><td></td><td>15.3</td>"
            "<td>2025/12/01</td><td>Ia</td><td></td><td>14.8</td>"
            "<td>2025/12/03</td><td>2025/11/30</td></tr>",
            "html.parser",
        ).find("tr")
        self.assertIsNotNone(row)
        assert row is not None

        parsed = _parse_row_safe(row, link_base_url="https://mirror.example.org/")

        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["link"], "https://mirror.example.org/object/sn.html")


if __name__ == "__main__":
    unittest.main()
