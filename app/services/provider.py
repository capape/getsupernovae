"""Provider module for fetching supernova data from various sources."""

import ssl
import urllib.request
from typing import List, Protocol

from bs4 import BeautifulSoup

from app.models.dto import SupernovaDTO
from app.utils.snparser import _parse_row_safe


class ISupernovaProvider(Protocol):  # pylint: disable=too-few-public-methods
    """Protocol defining the interface for supernova data providers."""

    def fetch(self) -> List[SupernovaDTO]:
        """Fetch supernovae from provider and return list of SupernovaDTO."""


class RochesterProvider:  # pylint: disable=too-few-public-methods
    """Abstract base class for Rochester providers."""

    def parse_html(self, html: bytes | str) -> List[SupernovaDTO]:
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
            parsed = _parse_row_safe(row)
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

    def __init__(self, timeout: int = 20) -> None:
        self.timeout = timeout
        self.source = "https://www.rochesterastronomy.org/snimages/snactive.html"

    def fetch(self) -> List[SupernovaDTO]:
        """Fetch from `Rochester source` Returns (parsed_list, rows).

        parsed_list: List[Supernova]
        rows: ResultSet of <tr> elements (BeautifulSoup list)
        """
        source = self.source
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

        snreq = urllib.request.Request(
            source,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9"
            }
        )


        with urllib.request.urlopen(snreq, context=ctx, timeout=self.timeout) as resp:
            html = resp.read()

        return self.parse_html(html)


