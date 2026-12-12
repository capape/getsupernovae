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
        image = self._rasterize(min_width)
        self.aspect_ratio = image.width / image.height
        self.image = ctk.CTkImage(light_image=image, dark_image=image, size=image.size)
        self._resize_after_id: Optional[str] = None
        self._rendered_size = image.size

        self.window = ctk.CTkToplevel(parent)
        self.window.title(title)
        self.window.resizable(True, True)
        self.image_label = ctk.CTkLabel(self.window, text="", image=self.image)
        self.image_label.pack(
            fill="both",
            expand=True,
            padx=_WINDOW_PADDING,
            pady=_WINDOW_PADDING,
        )

        minimum_height = math.ceil(min_width / self.aspect_ratio)
        window_width = min_width + 2 * _WINDOW_PADDING
        window_height = minimum_height + 2 * _WINDOW_PADDING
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
        available_width = max(
            self.min_width, self.window.winfo_width() - 2 * _WINDOW_PADDING
        )
        available_height = max(
            1, self.window.winfo_height() - 2 * _WINDOW_PADDING
        )
        width_for_height = math.floor(available_height * self.aspect_ratio)
        image_width = max(self.min_width, min(available_width, width_for_height))
        if image_width == self._rendered_size[0]:
            return

        try:
            image = self._rasterize(image_width)
            self.image = ctk.CTkImage(
                light_image=image,
                dark_image=image,
                size=image.size,
            )
            self.image_label.configure(image=self.image)
            self._rendered_size = image.size
        except (ImportError, OSError, RuntimeError, ValueError, tk.TclError) as error:
            log_exception(logger, f"Failed to resize SkyChart: {error}")
