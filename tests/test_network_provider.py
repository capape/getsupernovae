import os
import sys
import tempfile
import time
import unittest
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
