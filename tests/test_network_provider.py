import os
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.provider import FileRochesterProvider, NetworkRochesterProvider


class TestNetworkProvider(unittest.TestCase):
    def test_fetch_from_fixture_file(self):
        fixture = os.path.join(os.path.dirname(__file__), "fixtures", "snactive.html")
        provider = FileRochesterProvider(fixture, timeout=5)
        rows = provider.fetch()

        # Expect parsed list and rows to be non-empty and lengths to match
        self.assertIsInstance(rows, list)
        self.assertGreaterEqual(len(rows), 2)

        # Basic checks on first parsed item
        first = rows[0]
        self.assertEqual(first.name, "SN2025abc")
        self.assertEqual(first.host, "NGC 1234")

    def setUp(self):
        self.fixture = Path(__file__).parent / "fixtures" / "snactive.html"
        self.html = self.fixture.read_bytes()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.cache_path = Path(self.temp_dir.name) / "snactive.html"

    def tearDown(self):
        self.temp_dir.cleanup()

    def mock_download(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = self.html

    @patch("app.services.provider.urllib.request.urlopen")
    def test_downloads_and_stores_missing_cache(self, urlopen):
        self.mock_download(urlopen)
        provider = NetworkRochesterProvider(cache_path=self.cache_path)

        rows = provider.fetch()

        self.assertGreaterEqual(len(rows), 2)
        self.assertEqual(self.cache_path.read_bytes(), self.html)
        urlopen.assert_called_once()

    @patch("app.services.provider.urllib.request.urlopen")
    def test_reuses_cache_younger_than_24_hours(self, urlopen):
        self.cache_path.write_bytes(self.html)
        provider = NetworkRochesterProvider(cache_path=self.cache_path)

        rows = provider.fetch()

        self.assertGreaterEqual(len(rows), 2)
        urlopen.assert_not_called()

    def test_downloaded_at_uses_cached_html_modification_time(self):
        self.cache_path.write_bytes(self.html)
        expected_timestamp = time.time() - 60
        os.utime(self.cache_path, (expected_timestamp, expected_timestamp))
        provider = NetworkRochesterProvider(cache_path=self.cache_path)

        self.assertEqual(
            provider.downloaded_at,
            datetime.fromtimestamp(expected_timestamp).astimezone(),
        )

    @patch("app.services.provider.urllib.request.urlopen")
    def test_reuses_parsed_results_for_same_cached_file(self, urlopen):
        self.mock_download(urlopen)
        first_provider = NetworkRochesterProvider(cache_path=self.cache_path)
        with patch.object(first_provider, "parse_html", wraps=first_provider.parse_html) as parse_html:
            first_rows = first_provider.fetch()
        parse_html.assert_called_once_with(
            self.html, link_base_url="https://www.rochesterastronomy.org/"
        )

        second_provider = NetworkRochesterProvider(cache_path=self.cache_path)
        with patch.object(second_provider, "parse_html", wraps=second_provider.parse_html) as parse_html:
            rows = second_provider.fetch()

        urlopen.assert_called_once()
        parse_html.assert_not_called()
        self.assertEqual(len(rows), len(first_rows))
        self.assertEqual(rows[0].name, first_rows[0].name)
        self.assertEqual(rows[0].last_observed_date_obj, first_rows[0].last_observed_date_obj)
        self.assertAlmostEqual(rows[0].coordinates.ra.deg, first_rows[0].coordinates.ra.deg)

    @patch("app.services.provider.urllib.request.urlopen")
    def test_resolves_links_against_configured_source(self, urlopen):
        self.mock_download(urlopen)
        provider = NetworkRochesterProvider(
            cache_path=self.cache_path,
            source="https://mirror.example.org/snactive.html",
        )

        rows = provider.fetch()

        self.assertEqual(
            rows[0].link, "https://mirror.example.org/snimages/sn2025abc.html"
        )

    def test_reparses_when_cached_html_changes(self):
        self.cache_path.write_bytes(self.html)
        provider = NetworkRochesterProvider(cache_path=self.cache_path)
        first_rows = provider.fetch()
        first_cache = provider.parsed_cache.cache_path.read_bytes()

        changed_html = self.html + b"\n<!-- changed content -->"
        self.cache_path.write_bytes(changed_html)
        with patch.object(provider, "parse_html", wraps=provider.parse_html) as parse_html:
            rows = provider.fetch()

        parse_html.assert_called_once_with(
            changed_html, link_base_url="https://www.rochesterastronomy.org/"
        )
        self.assertEqual(len(rows), len(first_rows))
        self.assertNotEqual(provider.parsed_cache.cache_path.read_bytes(), first_cache)

    @patch("app.services.provider.urllib.request.urlopen")
    def test_redownloads_cache_older_than_24_hours(self, urlopen):
        self.cache_path.write_bytes(b"<html>stale</html>")
        old_timestamp = time.time() - (24 * 60 * 60 + 1)
        os.utime(self.cache_path, (old_timestamp, old_timestamp))
        self.mock_download(urlopen)
        provider = NetworkRochesterProvider(cache_path=self.cache_path)

        rows = provider.fetch()

        self.assertGreaterEqual(len(rows), 2)
        self.assertEqual(self.cache_path.read_bytes(), self.html)
        urlopen.assert_called_once()

    @patch("app.services.provider.urllib.request.urlopen")
    def test_force_download_replaces_fresh_cache(self, urlopen):
        self.cache_path.write_bytes(b"<html>fresh but old content</html>")
        old_timestamp = time.time() - 30 * 60
        os.utime(self.cache_path, (old_timestamp, old_timestamp))
        self.mock_download(urlopen)
        provider = NetworkRochesterProvider(
            force_download=True, cache_path=self.cache_path
        )

        rows = provider.fetch()

        self.assertGreaterEqual(len(rows), 2)
        self.assertEqual(self.cache_path.read_bytes(), self.html)
        self.assertGreater(self.cache_path.stat().st_mtime, old_timestamp)
        urlopen.assert_called_once()


if __name__ == "__main__":
    unittest.main()
