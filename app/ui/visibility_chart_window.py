"""Window for displaying a generated visibility chart."""

import math
from io import BytesIO

import customtkinter as ctk
from PIL import Image


class VisibilityChartWindow:  # pylint: disable=too-few-public-methods
    """Display a PNG visibility chart scaled to fit the screen."""

    def __init__(
        self,
        parent: ctk.CTk,
        title: str,
        image_data: bytes,
        min_width: int = 0,
    ):
        self.window = ctk.CTkToplevel(parent)
        self.window.title(title)
        self.window.resizable(False, False)

        image = Image.open(BytesIO(image_data)).convert("RGBA")
        max_width = max(1, parent.winfo_screenwidth() - 80)
        max_height = max(1, parent.winfo_screenheight() - 100)
        if min_width > 0:
            max_width = max(min_width, max_width)
            scale = min(1, max_width / image.width, max_height / image.height)
            scale = max(scale, min_width / image.width)
            if scale != 1:
                image = image.resize(
                    (
                        max(min_width, round(image.width * scale)),
                        max(1, round(image.height * scale)),
                    ),
                    Image.Resampling.LANCZOS,
                )
        else:
            scale = max(
                1,
                math.ceil(image.width / max_width),
                math.ceil(image.height / max_height),
            )
            if scale > 1:
                image = image.resize(
                    (max(1, image.width // scale), max(1, image.height // scale)),
                    Image.Resampling.LANCZOS,
                )
        self.image = ctk.CTkImage(light_image=image, dark_image=image, size=image.size)

        image_label = ctk.CTkLabel(self.window, text="", image=self.image)
        image_label.pack(padx=8, pady=8)
