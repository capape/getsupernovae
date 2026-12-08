from unittest.mock import patch

import astropy.units as u
from astropy.coordinates import EarthLocation

from app.reports import report_pdf


class _TextObject:
    def textLine(self, _text):
        pass

    def setTextOrigin(self, *_args):
        pass

    def setFont(self, *_args):
        pass

    def setLeading(self, *_args):
        pass


class _Canvas:
    def __init__(self):
        self.events = []

    def setPageCompression(self, _enabled):
        pass

    def setFont(self, *_args):
        pass

    def setFillColor(self, *_args):
        pass

    def beginText(self):
        return _TextObject()

    def drawText(self, _text):
        self.events.append("draw_text")

    def showPage(self):
        self.events.append("show_page")

    def drawImage(self, *_args, **_kwargs):
        self.events.append("draw_image")

    def save(self):
        self.events.append("save")


def test_create_pdf_appends_visibility_overview_as_last_page(tmp_path):
    canvas = _Canvas()
    site = EarthLocation(lat=41.55 * u.deg, lon=2.09 * u.deg, height=224 * u.m)
    with patch("app.reports.report_pdf.Canvas", return_value=canvas), patch(
        "app.reports.report_pdf._determine_pdf_output_directory", return_value=tmp_path
    ), patch("app.reports.report_pdf._load_visibility_windows", return_value={}), patch(
        "app.reports.report_pdf.make_visibility_overview_image", return_value=object()
    ) as make_overview:
        report_path = report_pdf.create_pdf(
            [],
            from_date="2025-01-01",
            observation_date="2025-01-03",
            magnitude=18,
            site=site,
        )

    assert report_path.endswith("2025-01-03.pdf")
    assert canvas.events == ["draw_text", "show_page", "draw_image", "save"]
    make_overview.assert_called_once()
