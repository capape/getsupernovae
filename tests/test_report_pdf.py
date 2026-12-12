from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

import astropy.units as u
from astropy.coordinates import EarthLocation, SkyCoord
from astropy.table import Table
from astropy.time import Time
import pytest
from reportlab.graphics.shapes import Drawing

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


def test_add_images_preserves_chart_proportions_at_current_row_height():
    settings = report_pdf.PDFSettings()
    canvas = Mock()
    visibility_image = SimpleNamespace(getSize=lambda: (600, 350))
    sky_chart_image = SimpleNamespace(getSize=lambda: (800, 600))
    row_height = 6 * report_pdf.cm

    report_pdf.add_images(
        settings,
        canvas,
        SimpleNamespace(name="SN test"),
        visibility_image,
        sky_chart_image,
        row_height,
        20 * report_pdf.cm,
    )

    visibility_draw, sky_chart_draw = canvas.drawImage.call_args_list
    assert visibility_draw.kwargs["height"] == row_height
    assert sky_chart_draw.kwargs["height"] == row_height
    assert visibility_draw.kwargs["width"] / row_height == pytest.approx(12 / 7)
    assert sky_chart_draw.kwargs["width"] / row_height == pytest.approx(4 / 3)
    assert sky_chart_draw.args[1] > visibility_draw.args[1]


def test_pdf_sky_chart_svg_is_converted_to_a_reportlab_drawing():
    svg_chart = BytesIO(
        b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100">'
        b'<rect x="10" y="10" width="180" height="80" fill="none" '
        b'stroke="#000000"/></svg>'
    )
    target = SimpleNamespace(name="SN test")

    with patch(
        "app.reports.report_pdf.make_sky_charts", return_value=[svg_chart]
    ) as make_charts:
        drawings = report_pdf.make_sky_chart_drawings([target], fov_arcmin=45.0)

    assert len(drawings) == 1
    assert isinstance(drawings[0], Drawing)
    drawing_width, drawing_height = drawings[0].width, drawings[0].height
    assert drawing_width / drawing_height == pytest.approx(2)
    make_charts.assert_called_once_with([target], fov_deg=0.75, fmt="svg")


def test_matplotlib_sky_chart_is_embedded_as_vector_pdf_content():
    from app.utils.skychart import _render_sky_chart

    center = SkyCoord(12 * u.deg, 34 * u.deg, frame="icrs")
    target = SimpleNamespace(name="SN vector test")
    stars = Table(
        rows=[(12.0, 34.0, 10.0)],
        names=("ra", "dec", "phot_g_mean_mag"),
    )
    svg_chart = _render_sky_chart(
        target, center, stars, (0.5, 0.5), "svg", 8.0, 6.0, 150
    )
    drawing = report_pdf._svg_to_reportlab_drawing(svg_chart, target)
    assert isinstance(drawing, Drawing)
    assert drawing.contents

    pdf_buffer = BytesIO()
    canvas = report_pdf.Canvas(
        pdf_buffer, pagesize=(300, 240), pageCompression=0
    )
    report_pdf._draw_pdf_sky_chart(
        canvas, drawing, 10, 10, drawing.width, drawing.height
    )
    canvas.save()

    pdf_data = pdf_buffer.getvalue()
    assert pdf_data.startswith(b"%PDF")
    assert b"/Subtype /Image" not in pdf_data


def test_pdf_sky_chart_drawing_is_rendered_as_vector():
    drawing = Drawing(200, 100)
    canvas = Mock()

    with patch("app.reports.report_pdf.renderPDF.draw") as render:
        report_pdf._draw_pdf_sky_chart(canvas, drawing, 30, 40, 100, 50)

    canvas.translate.assert_called_once_with(30, 40)
    canvas.scale.assert_called_once_with(0.5, 0.5)
    render.assert_called_once_with(drawing, canvas, 0, 0)
    canvas.drawImage.assert_not_called()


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


def test_create_pdf_uses_overview_style_for_each_object_chart(tmp_path):
    canvas = _Canvas()
    site = EarthLocation(lat=41.55 * u.deg, lon=2.09 * u.deg, height=224 * u.m)
    target = SimpleNamespace(name="SN 2025abc")
    observation_start = Time("2025-01-03T20:00:00")
    observation_end = observation_start + 3 * u.hour
    with patch("app.reports.report_pdf.Canvas", return_value=canvas), patch(
        "app.reports.report_pdf._determine_pdf_output_directory", return_value=tmp_path
    ), patch(
        "app.reports.report_pdf._load_visibility_windows",
        return_value={"Test window": {"min_alt": 25}},
    ), patch(
        "app.reports.report_pdf.make_visibility_overview_image",
        return_value=object(),
    ) as make_overview, patch(
        "app.reports.report_pdf.make_sky_chart_drawings", return_value=[None]
    ) as make_sky_chart, patch(
        "app.reports.report_pdf.add_supernova_to_report", return_value=100
    ):
        report_pdf.create_pdf(
            [target],
            from_date="2025-01-01",
            observation_date="2025-01-03",
            magnitude=18,
            site=site,
            visibility_window_name="Test window",
            observation_start=observation_start,
            observation_end=observation_end,
            min_altitude=10,
        )

    assert make_overview.call_count == 2
    target_args, target_kwargs = make_overview.call_args_list[0]
    assert target_args[0] == [target]
    assert target_args[1] is site
    assert target_kwargs["min_altitude"] == 25
    assert target_kwargs["observation_start"] is observation_start
    assert target_kwargs["observation_end"] is observation_end
    assert target_kwargs["show_observation_interval"] is True
    assert target_kwargs["figsize"] == (6.0, 3.5)
    assert target_kwargs["title"] == "SN 2025abc"
    make_sky_chart.assert_not_called()


def test_create_pdf_generates_requested_sky_chart_with_configured_fov(tmp_path):
    canvas = _Canvas()
    site = EarthLocation(lat=41.55 * u.deg, lon=2.09 * u.deg, height=224 * u.m)
    target = SimpleNamespace(name="SN 2025abc")
    with patch("app.reports.report_pdf.Canvas", return_value=canvas), patch(
        "app.reports.report_pdf._determine_pdf_output_directory", return_value=tmp_path
    ), patch(
        "app.reports.report_pdf._load_visibility_windows", return_value={}
    ), patch(
        "app.reports.report_pdf.make_visibility_overview_image", return_value=object()
    ), patch(
        "app.reports.report_pdf.make_sky_chart_drawings",
        return_value=[object(), object()],
    ) as make_sky_chart, patch(
        "app.reports.report_pdf.add_supernova_to_report", return_value=100
    ):
        second_target = SimpleNamespace(name="SN 2025def")
        gaia_query_service = object()
        report_pdf.create_pdf(
            [target, second_target],
            from_date="2025-01-01",
            observation_date="2025-01-03",
            magnitude=18,
            site=site,
            include_sky_chart=True,
            sky_chart_fov_arcmin=45.0,
            gaia_query_service=gaia_query_service,
        )

    make_sky_chart.assert_called_once_with(
        [target, second_target],
        fov_arcmin=45.0,
        gaia_query_service=gaia_query_service,
    )
