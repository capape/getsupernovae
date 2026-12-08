"""Window for displaying a generated visibility chart."""

import math
import tkinter as tk


class VisibilityChartWindow:  # pylint: disable=too-few-public-methods
    """Display a PNG visibility chart scaled to fit the screen."""

    def __init__(self, parent: tk.Misc, title: str, image_data: bytes):
        self.window = tk.Toplevel(parent)
        self.window.title(title)
        self.window.resizable(False, False)

        self.image = tk.PhotoImage(master=self.window, data=image_data, format="png")
        max_width = max(1, parent.winfo_screenwidth() - 80)
        max_height = max(1, parent.winfo_screenheight() - 100)
        scale = max(
            1,
            math.ceil(self.image.width() / max_width),
            math.ceil(self.image.height() / max_height),
        )
        if scale > 1:
            self.image = self.image.subsample(scale, scale)

        image_label = tk.Label(self.window, image=self.image)
        image_label.pack()
