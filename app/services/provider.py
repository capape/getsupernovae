"""Provider module for fetching supernova data from various sources."""

import ssl
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Protocol
from urllib.parse import urlsplit, urlunsplit

from bs4 import BeautifulSoup

from app.config.snconfig import get_user_config_dir, load_api_urls
from app.config.ui_constants import NETWORK_CONSTANTS
from app.models.dto import SupernovaDTO
from app.services.parsed_supernova_cache import ParsedSupernovaCache
from app.utils.snparser import _parse_row_safe


SNACTIVE_CACHE_TTL_SECONDS = 24 * 60 * 60


class ISupernovaProvider(Protocol):  # pylint: disable=too-few-public-methods
    """Protocol defining the interface for supernova data providers."""

    def fetch(self) -> List[SupernovaDTO]:
        """Fetch supernovae from provider and return list of SupernovaDTO."""


class RochesterProvider:  # pylint: disable=too-few-public-methods
    """Abstract base class for Rochester providers."""

    def parse_html(
        self, html: bytes | str, link_base_url: str = "https://www.rochesterastronomy.org/"
    ) -> List[SupernovaDTO]:
        """Parse HTML content and return list of SupernovaDTO objects."""
        html_str: str
        if isinstance(html, bytes):
            try:
                html_str = html.decode("utf-8")
            except UnicodeDecodeError:
                html_str = html.decode(errors="replace")
        else:
            html_str = html

        soup = BeautifulSoup(html_str, "html.parser")
        rows = soup.find_all("tr")
        result: List[SupernovaDTO] = []
        for row in rows:
            parsed = _parse_row_safe(row, link_base_url=link_base_url)
            if not parsed:
                continue

            sn = SupernovaDTO(
                parsed.get("name", ""),
                parsed.get("last_observed_date"),
                parsed.get("last_observed_date_obj"),
                parsed.get("mag"),
                parsed.get("host"),
                parsed.get("ra"),
                parsed.get("decl"),
                parsed.get("link", "") or "",
                parsed.get("coord"),
                parsed.get("first_observed"),
                parsed.get("max_magnitude"),
                parsed.get("max_magnitude_date"),
                parsed.get("type"),
                parsed.get("max_magnitude_date_obj"),
                parsed.get("first_observed_obj"),
            )
            result.append(sn)

        return result


class FileRochesterProvider(RochesterProvider):
    """Simple adapter that fetches Rochester HTML and parses rows into Supernova objects.

    Methods:
    - fetch(url_or_path): download or read the content and parse rows
    - parse_html(html): parse and return list of Supernova
    """

    def __init__(self, source: str, timeout: int = 20) -> None:
        self.timeout = timeout
        self.source = source

    def fetch(self) -> List[SupernovaDTO]:
        """Fetch supernova data from the source file."""
        # support local file paths and URLs
        with open(self.source, "rb") as fh:
            html = fh.read()

        return self.parse_html(html)


class NetworkRochesterProvider(RochesterProvider):
    """Network adapter that fetches Rochester HTML and returns parsed Supernovas
    and raw HTML rows. It uses `RochesterProvider.parse_html` to parse content.
    """

    def __init__(
        self,
        timeout: int = 20,
        force_download: bool = False,
        cache_path: Optional[Path] = None,
        source: Optional[str] = None,
    ) -> None:
        self.timeout = timeout
        self.force_download = force_download
        self._source_override = source
        self.cache_path = cache_path or (
            Path(get_user_config_dir()) / "cache" / "snactive.html"
        )
        self.parsed_cache = ParsedSupernovaCache(self.cache_path)

    @property
    def source(self) -> str:
        """Return the override or the currently configured Rochester endpoint."""
        return self._source_override or load_api_urls()["rochester"]

    @source.setter
    def source(self, value: str | None) -> None:
        self._source_override = value

    @property
    def downloaded_at(self) -> datetime:
        """Return the local time when the cached Rochester HTML was last written."""
        return datetime.fromtimestamp(self.cache_path.stat().st_mtime).astimezone()

    def _cache_is_fresh(self) -> bool:
        """Return whether the cached file was downloaded within the last 24 hours."""
        try:
            age = time.time() - self.cache_path.stat().st_mtime
        except FileNotFoundError:
            return False
        return 0 <= age < SNACTIVE_CACHE_TTL_SECONDS

    def _link_base_url(self, source: str) -> str:
        """Return the configured source origin for resolving relative links."""
        parsed_source = urlsplit(source)
        if not parsed_source.scheme or not parsed_source.netloc:
            return NETWORK_CONSTANTS.ROCHESTER_BASE_URL
        return urlunsplit((parsed_source.scheme, parsed_source.netloc, "/", "", ""))

    def _download_html(self, source: str) -> None:
        """Download the source HTML and atomically replace the local cache."""
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

        snreq = urllib.request.Request(
            source,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )

        with urllib.request.urlopen(snreq, context=ctx, timeout=self.timeout) as resp:
            html = resp.read()

        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=self.cache_path.parent,
                prefix=f".{self.cache_path.name}.",
                delete=False,
            ) as cache_file:
                temporary_path = Path(cache_file.name)
                cache_file.write(html)
            temporary_path.replace(self.cache_path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def fetch(self) -> List[SupernovaDTO]:
        """Read a valid cached file or download it and reuse parsed results by content."""
        source = self.source
        if self.force_download or not self._cache_is_fresh():
            self._download_html(source)
        html = self.cache_path.read_bytes()
        source_digest = self.parsed_cache.digest(html)
        link_base_url = self._link_base_url(source)
        cached_supernovae = self.parsed_cache.load(source_digest, link_base_url)
        if cached_supernovae is not None:
            return cached_supernovae

        supernovae = self.parse_html(html, link_base_url=link_base_url)
        self.parsed_cache.save(source_digest, supernovae, link_base_url)
        return supernovae


