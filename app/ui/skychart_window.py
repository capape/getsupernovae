"""Resizable in-app display for SVG SkyCharts."""

import math
import tkinter as tk
from io import BytesIO
from typing import Optional

import customtkinter as ctk
from PIL import Image

from app.utils.logger import get_logger, log_exception

logger = get_logger(__name__)
_WINDOW_PADDING = 8
_RESIZE_DELAY_MS = 80
_CONTROL_BAR_HEIGHT = 40
_ZOOM_STEP = 1.25
_MIN_ZOOM = 0.5
_MAX_ZOOM = 4.0


class SkyChartWindow:  # pylint: disable=too-few-public-methods
    """Rasterize an SVG SkyChart at the size of its resizable window."""

    def __init__(
        self,
        parent: ctk.CTk,
        title: str,
        svg_data: bytes,
        min_width: int = 1024,
    ):
        if min_width < 1:
            raise ValueError("SkyChart minimum width must be positive")

        self.svg_data = svg_data
        self.min_width = min_width
        self.zoom_factor = 1.0
        image = self._rasterize(min_width)
        self._base_image = image
        self.aspect_ratio = image.width / image.height
        self.image = ctk.CTkImage(light_image=image, dark_image=image, size=image.size)
        self._resize_after_id: Optional[str] = None
        self._rendered_size = image.size

        self.window = ctk.CTkToplevel(parent)
        self.window.title(title)
        self.window.resizable(True, True)

        self.controls = ctk.CTkFrame(self.window, fg_color="transparent")
        self.controls.pack(fill="x", padx=_WINDOW_PADDING, pady=(_WINDOW_PADDING, 0))
        self.zoom_out_button = ctk.CTkButton(
            self.controls, text="-", width=32, command=self.zoom_out
        )
        self.zoom_out_button.pack(side="left")
        self.zoom_level = ctk.CTkLabel(self.controls, text="100%", width=48)
        self.zoom_level.pack(side="left", padx=4)
        self.zoom_reset_button = ctk.CTkButton(
            self.controls, text="100%", width=54, command=self.reset_zoom
        )
        self.zoom_reset_button.pack(side="left")
        self.zoom_in_button = ctk.CTkButton(
            self.controls, text="+", width=32, command=self.zoom_in
        )
        self.zoom_in_button.pack(side="left")

        self.chart_container = ctk.CTkFrame(self.window, fg_color="transparent")
        self.chart_container.pack(
            fill="both",
            expand=True,
            padx=_WINDOW_PADDING,
            pady=_WINDOW_PADDING,
        )
        self.image_label = ctk.CTkLabel(self.chart_container, text="", image=self.image)
        self.image_label.pack(
            fill="both",
            expand=True,
        )

        minimum_height = math.ceil(min_width / self.aspect_ratio)
        window_width = min_width + 2 * _WINDOW_PADDING
        window_height = (
            minimum_height + 2 * _WINDOW_PADDING + _CONTROL_BAR_HEIGHT
        )
        self.window.minsize(window_width, window_height)
        self.window.geometry(f"{window_width}x{window_height}")
        self.window.bind("<Configure>", self._schedule_resize)

    def _rasterize(self, width: int) -> Image.Image:
        import cairosvg

        png_data = cairosvg.svg2png(
            bytestring=self.svg_data,
            output_width=width,
        )
        with Image.open(BytesIO(png_data)) as image:
            return image.convert("RGBA")

    def _zoomed_image(self) -> Image.Image:
        width, height = self._base_image.size
        if self.zoom_factor == 1.0:
            return self._base_image

        if self.zoom_factor > 1:
            crop_width = max(1, round(width / self.zoom_factor))
            crop_height = max(1, round(height / self.zoom_factor))
            left = (width - crop_width) // 2
            top = (height - crop_height) // 2
            return self._base_image.crop(
                (left, top, left + crop_width, top + crop_height)
            ).resize(self._base_image.size, Image.Resampling.LANCZOS)

        scaled_size = (
            max(1, round(width * self.zoom_factor)),
            max(1, round(height * self.zoom_factor)),
        )
        scaled_image = self._base_image.resize(scaled_size, Image.Resampling.LANCZOS)
        image = Image.new("RGBA", self._base_image.size, (0, 0, 0, 0))
        image.alpha_composite(
            scaled_image,
            (
                (width - scaled_size[0]) // 2,
                (height - scaled_size[1]) // 2,
            ),
        )
        return image

    def _display_zoomed_image(self) -> None:
        image = self._zoomed_image()
        self.image = ctk.CTkImage(
            light_image=image,
            dark_image=image,
            size=image.size,
        )
        self.image_label.configure(image=self.image)

    def zoom_in(self) -> None:
        self._change_zoom(_ZOOM_STEP)

    def zoom_out(self) -> None:
        self._change_zoom(1 / _ZOOM_STEP)

    def reset_zoom(self) -> None:
        if self.zoom_factor == 1.0:
            return

        self.zoom_factor = 1.0
        self.zoom_level.configure(text="100%")
        self._display_zoomed_image()

    def _change_zoom(self, factor: float) -> None:
        zoom_factor = min(_MAX_ZOOM, max(_MIN_ZOOM, self.zoom_factor * factor))
        if zoom_factor == self.zoom_factor:
            return

        self.zoom_factor = zoom_factor
        self.zoom_level.configure(text=f"{zoom_factor:.0%}")
        self._display_zoomed_image()

    def _schedule_resize(self, event) -> None:
        if event.widget is not self.window:
            return

        if self._resize_after_id is not None:
            try:
                self.window.after_cancel(self._resize_after_id)
            except tk.TclError:
                self._resize_after_id = None
                return

        self._resize_after_id = self.window.after(
            _RESIZE_DELAY_MS, self._resize_chart
        )

    def _resize_chart(self) -> None:
        self._resize_after_id = None
        available_width = max(self.min_width, self.chart_container.winfo_width())
        available_height = max(1, self.chart_container.winfo_height())
        width_for_height = math.floor(available_height * self.aspect_ratio)
        image_width = max(self.min_width, min(available_width, width_for_height))
        if image_width == self._rendered_size[0]:
            return

        try:
            image = self._rasterize(image_width)
            self._base_image = image
            self._rendered_size = image.size
            self._display_zoomed_image()
        except (
            ImportError,
            OSError,
            RuntimeError,
            ValueError,
            tk.TclError,
        ) as error:
            log_exception(logger, f"Failed to resize SkyChart: {error}")
