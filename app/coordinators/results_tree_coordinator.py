"""Results Tree Coordinator - Handles results treeview interactions.

This coordinator manages:
- Column sorting
- Selection change events
- Double-click to open links
- Tooltip display on hover
- SIMBAD star search
- DSS image lookup
"""

import sys
import tkinter as tk
import urllib.parse
import webbrowser
from io import BytesIO
from tkinter import ttk
from typing import Any, Callable, Dict, Optional

import customtkinter as ctk
from PIL import Image

from app.config.snconfig import load_api_urls
from app.config.ui_constants import (
    NETWORK_CONSTANTS,
    THEME_COLORS,
    UI_CONSTANTS,
)
from app.services.dss_image_service import build_dss_image_url
from app.utils.logger import get_logger, log_exception
from app.utils.ui_helpers import get_tree_row_tag

logger = get_logger(__name__)


class ResultsTreeCoordinator:
    """Coordinates all results treeview event handlers and interactions."""

    def __init__(
        self,
        tree_widget: ttk.Treeview,
        supernova_data: Dict[str, Any],
        get_dark_mode: Callable[[], bool],
        on_enable_button: Callable[[str], None],
        on_disable_button: Callable[[str], None],
        on_show_error: Callable[[str, str], None],
        get_visibility_chart: Optional[Callable[[Any], Optional[bytes]]] = None,
        get_search_fov_degrees: Optional[Callable[[], Optional[tuple[float, float]]]] = None,
    ):
        """Initialize the results tree coordinator.

        Args:
            tree_widget: The ttk.Treeview widget
            supernova_data: Dictionary mapping tree item IDs to supernova objects
            get_dark_mode: Function that returns current dark mode state
            on_enable_button: Callback to enable a button by name
            on_disable_button: Callback to disable a button by name
            on_show_error: Callback to show error dialog (title, message)
            get_visibility_chart: Optional renderer for a supernova visibility curve
        """
        self.tree = tree_widget
        self.supernova_data = supernova_data
        self.get_dark_mode = get_dark_mode
        self.on_enable_button = on_enable_button
        self.on_disable_button = on_disable_button
        self.on_show_error = on_show_error
        self.get_visibility_chart = get_visibility_chart
        self.get_search_fov_degrees = get_search_fov_degrees

        # Sorting state
        self._sort_column = None
        self._sort_reverse = False

        # Tooltip state
        self.tooltip_window = None
        self.tooltip_item = None
        self.tooltip_image: Optional[ctk.CTkImage] = None

    def sort_column(self, col: str, is_numeric: bool = False):
        """Sort treeview by column.

        Args:
            col: Column name to sort by
            is_numeric: Whether to use numeric or alphabetic sorting
        """
        try:
            # Toggle sort direction if same column clicked
            if self._sort_column == col:
                self._sort_reverse = not self._sort_reverse
            else:
                self._sort_column = col
                self._sort_reverse = False

            # Get column index
            self.tree["columns"].index(col)

            # Get all items with their values
            items = [(self.tree.set(item, col), item) for item in self.tree.get_children("")]

            # Sort items
            if col == "transit":
                items.sort(
                    key=lambda entry: self._transit_sort_value(entry[1]),
                    reverse=self._sort_reverse,
                )
                items = [entry for entry in items if self._transit_sort_value(entry[1])[0]] + [
                    entry
                    for entry in items
                    if not self._transit_sort_value(entry[1])[0]
                ]
            elif is_numeric:
                # Numeric sort - handle empty values
                def sort_key(x):
                    try:
                        return float(x[0]) if x[0] else float("inf")
                    except (ValueError, TypeError):
                        return float("inf")

                items.sort(key=sort_key, reverse=self._sort_reverse)
            else:
                # Alphabetic sort
                items.sort(
                    key=lambda x: x[0].lower() if x[0] else "",
                    reverse=self._sort_reverse,
                )

            # Rearrange items in sorted order
            for index, (_val, item) in enumerate(items):
                self.tree.move(item, "", index)

                # Reapply alternating row colors and brightness after sorting
                try:
                    if item in self.supernova_data:
                        sn = self.supernova_data[item]
                        tag = get_tree_row_tag(sn, index)
                        self.tree.item(item, tags=(tag,))
                except (AttributeError, tk.TclError, TypeError, KeyError):
                    log_exception(logger, "Failed to re-tag sorted tree row")
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to sort results tree column")

    def _transit_sort_value(self, item: str):
        """Return a sortable transit key, keeping unknown times last."""
        galaxy = self.supernova_data.get(item)
        transit = getattr(galaxy, "transit_time", None)
        if transit is None:
            return False, float("inf")
        try:
            return True, float(transit.jd)
        except (AttributeError, TypeError, ValueError):
            return False, float("inf")

    def on_selection_change(self, _event=None):
        """Enable or disable Find stars button based on tree selection.

        Args:
            _event: Tkinter event (unused)
        """
        try:
            selection = self.tree.selection()
            if selection and len(selection) > 0:
                self.on_enable_button("find_stars")
            else:
                self.on_disable_button("find_stars")
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to update Find Stars button state on selection change")

    def find_stars_in_simbad(self):
        """Query SIMBAD for objects near the selected supernova."""
        # pylint: disable=import-outside-toplevel  # Avoid circular dependency
        from app.i18n import _

        try:
            selection = self.tree.selection()
            if not selection or len(selection) == 0:
                return

            item = selection[0]
            if item not in self.supernova_data:
                return

            sn = self.supernova_data[item]

            # Build SIMBAD query URL for the region around the supernova
            coord = getattr(sn, "coordinates", None)
            if coord is not None:
                ra_str = coord.ra.to_string(unit="hour", sep=":", precision=1)
                dec_str = coord.dec.to_string(unit="degree", sep=":", precision=1, alwayssign=True)
            else:
                ra_str = dec_str = ""

            # SIMBAD coordinate query URL
            try:
                search_extent = NETWORK_CONSTANTS.SIMBAD_SEARCH_RADIUS
                if self.get_search_fov_degrees is not None:
                    fov = self.get_search_fov_degrees()
                    if fov is not None:
                        search_extent = " ".join(
                            self._format_fov_axis(axis) for axis in fov
                        )
                criteria_str = (
                    f"region(box,{ra_str} {dec_str},{search_extent}) & "
                    f"Vmag<{NETWORK_CONSTANTS.SIMBAD_MAX_VMAG} & "
                    f"maintype='{NETWORK_CONSTANTS.SIMBAD_MAIN_TYPE}'"
                )
                criteria_enc = urllib.parse.quote(criteria_str)
            except (AttributeError, TypeError, ValueError):
                log_exception(logger, "Failed to build SIMBAD criteria query")
                criteria_enc = ""

            simbad_url = (
                f"{load_api_urls()['simbad']}?"
                f"Criteria={criteria_enc}&"
                f"OutputMode=LIST&"
                f"maxObject={NETWORK_CONSTANTS.SIMBAD_MAX_OBJECTS}&"
                f"submit=submit+query"
            )

            # Open in browser
            webbrowser.open(simbad_url)

        except (AttributeError, TypeError, ValueError, OSError) as e:
            try:
                self.on_show_error(_("Error"), _("Failed to query SIMBAD: ") + str(e))
            except (AttributeError, TypeError):
                log_exception(logger, "Failed to show SIMBAD error message")

    @staticmethod
    def _format_fov_axis(fov_degrees: float) -> str:
        """Format one angular FOV axis as SIMBAD's arcminute extent."""
        arcminutes = fov_degrees * 60
        if arcminutes <= 0:
            raise ValueError("Field of view must be positive")
        value = f"{arcminutes:.4f}".rstrip("0").rstrip(".")
        return f"{value}m"

    def open_dss_image_for_selected_supernova(self):
        """Open a DSS image centered on the selected supernova."""
        from app.i18n import _

        try:
            selection = self.tree.selection()
            if not selection:
                return

            supernova = self.supernova_data.get(selection[0])
            coordinates = getattr(supernova, "coordinates", None)
            if coordinates is None:
                self.on_show_error(
                    _("Error"), _("Selected supernova has no coordinates.")
                )
                return

            fov_degrees = (
                self.get_search_fov_degrees()
                if self.get_search_fov_degrees is not None
                else None
            )
            dss_url = build_dss_image_url(coordinates, fov_degrees)
            if not webbrowser.open(dss_url):
                self.on_show_error(
                    _("Error"), _("No browser is available to open the DSS image.")
                )
        except (AttributeError, TypeError, ValueError, OSError) as error:
            self.on_show_error(_("Error"), _("Failed to open DSS image: ") + str(error))

    def on_double_click(self, event):
        """Handle double-click on results table to open links.

        Args:
            event: Tkinter event with x, y coordinates
        """
        try:
            region = self.tree.identify("region", event.x, event.y)
            if region != "cell":
                return

            column = self.tree.identify_column(event.x)
            item = self.tree.identify_row(event.y)

            if not item or item not in self.supernova_data:
                return

            sn = self.supernova_data[item]

            # Column #10 is rochester, #11 is tns (1-indexed)
            if column == "#10":  # Rochester
                url = getattr(sn, "rochesterUrl", None) or f"{getattr(sn, 'link', '')}"
                self._open_url(url)
            elif column == "#11":  # TNS
                tns_base_url = load_api_urls()["tns"].rstrip("/") + "/"
                url = (
                    getattr(sn, "tnsUrl", None)
                    or (
                        f"{tns_base_url}"
                        f"{urllib.parse.quote(getattr(sn, 'name', ''))}"
                    )
                )
                self._open_url(url)
        except (AttributeError, tk.TclError, TypeError, KeyError):
            log_exception(logger, "Failed to process results table double click")

    def _open_url(self, url: str):
        """Open URL in default browser.

        Args:
            url: URL to open
        """
        try:
            webbrowser.open(url)
        except (OSError, TypeError, ValueError):
            log_exception(logger, "Failed to open URL")

    def on_motion(self, event):
        """Show tooltip with visibility and discovery info on hover.

        Args:
            event: Tkinter event with x, y coordinates
        """
        try:
            item = self.tree.identify_row(event.y)

            # If we're over a different item or no item, update tooltip
            if item != self.tooltip_item:
                self.hide_tooltip()

                if item and item in self.supernova_data:
                    self.tooltip_item = item
                    sn = self.supernova_data[item]

                    # Build tooltip text with visibility and discovery info
                    tooltip_lines = []

                    # Discovery information
                    first_obs = getattr(sn, "first_observed", None)
                    if first_obs:
                        tooltip_lines.append(f"First observed: {first_obs}")

                    max_mag = getattr(sn, "max_magnitude", None)
                    max_mag_date = getattr(sn, "max_magnitude_date", None)
                    if max_mag:
                        mag_line = f"Max magnitude: {max_mag}"
                        if max_mag_date:
                            mag_line += f" on {max_mag_date}"
                        tooltip_lines.append(mag_line)

                    # Visibility information
                    visibility = getattr(sn, "visibility", None)
                    if visibility:
                        is_visible = getattr(visibility, "visible", False)
                        tooltip_lines.append(f"Visible: {'Yes' if is_visible else 'No'}")

                        # Get altitude/azimuth coordinates if available
                        az_coords = getattr(visibility, "az_coords", None)
                        if az_coords and len(az_coords) > 0:
                            # Show first and last altitudes
                            try:
                                first_coord = az_coords[0]
                                last_coord = az_coords[-1]

                                first_alt = getattr(first_coord, "coord", None)
                                last_alt = getattr(last_coord, "coord", None)

                                if first_alt is not None and hasattr(first_alt, "alt"):
                                    tooltip_lines.append(
                                        f"Start altitude: {first_alt.alt.degree:.1f}°"
                                    )
                                if last_alt is not None and hasattr(last_alt, "alt"):
                                    tooltip_lines.append(
                                        f"End altitude: {last_alt.alt.degree:.1f}°"
                                    )

                                # Find max altitude
                                max_alt = max(
                                    (
                                        getattr(c.coord, "alt", None)
                                        for c in az_coords
                                        if hasattr(c.coord, "alt")
                                    ),
                                    default=None,
                                    key=lambda a: a.degree if a is not None else -999,
                                )
                                if max_alt is not None:
                                    tooltip_lines.append(f"Max altitude: {max_alt.degree:.1f}°")
                            except (AttributeError, TypeError, ValueError):
                                log_exception(logger, "Failed to compute tooltip altitude values")

                    chart_image = None
                    if (
                        self.get_visibility_chart is not None
                        and not sys.platform.startswith("win")
                    ):
                        chart_image = self.get_visibility_chart(sn)

                    if tooltip_lines or chart_image:
                        self.show_tooltip(
                            event.x_root,
                            event.y_root,
                            "\n".join(tooltip_lines),
                            image_data=chart_image,
                        )
        except (AttributeError, tk.TclError, TypeError, KeyError):
            log_exception(logger, "Failed to process results hover tooltip")

    def on_leave(self, _event=None):
        """Hide tooltip when mouse leaves the tree.

        Args:
            _event: Tkinter event (unused)
        """
        self.hide_tooltip()

    def show_tooltip(self, x: int, y: int, text: str, image_data: Optional[bytes] = None):
        """Display tooltip at specified position.

        Args:
            x: X coordinate (root window)
            y: Y coordinate (root window)
            text: Tooltip text to display
            image_data: Optional PNG chart for the hovered supernova
        """
        try:
            if self.tooltip_window is None:
                # Get parent window from tree widget
                parent = self.tree.winfo_toplevel()
                self.tooltip_window = ctk.CTkToplevel(parent)
                self.tooltip_window.wm_overrideredirect(True)

            self.tooltip_window.withdraw()
            self._clear_tooltip_content()

            # Style tooltip based on dark mode
            dark = self.get_dark_mode()
            bg_color = THEME_COLORS.DARK_TOOLTIP_BG if dark else THEME_COLORS.LIGHT_TOOLTIP_BG
            fg_color = THEME_COLORS.DARK_TOOLTIP_FG if dark else THEME_COLORS.LIGHT_TOOLTIP_FG
            self.tooltip_window.configure(fg_color=bg_color)

            label = ctk.CTkLabel(
                self.tooltip_window,
                text=text,
                justify=tk.LEFT,
                anchor=tk.W,
                fg_color=bg_color,
                text_color=fg_color,
                corner_radius=6,
                padx=UI_CONSTANTS.TOOLTIP_PADX,
                pady=UI_CONSTANTS.TOOLTIP_PADY,
                font=ctk.CTkFont(size=13),
            )
            label.pack()
            if image_data:
                chart = Image.open(BytesIO(image_data)).convert("RGBA")
                chart.thumbnail((480, 280), Image.Resampling.LANCZOS)
                self.tooltip_image = ctk.CTkImage(
                    light_image=chart,
                    dark_image=chart,
                    size=chart.size,
                )
                image_label = ctk.CTkLabel(
                    self.tooltip_window,
                    text="",
                    image=self.tooltip_image,
                    fg_color=bg_color,
                )
                image_label.pack()
            self.tooltip_window.update_idletasks()
            screen_width = self.tooltip_window.winfo_screenwidth()
            screen_height = self.tooltip_window.winfo_screenheight()
            tooltip_width = self.tooltip_window.winfo_reqwidth()
            tooltip_height = self.tooltip_window.winfo_reqheight()
            tooltip_x = min(
                x + UI_CONSTANTS.TOOLTIP_OFFSET_X,
                max(0, screen_width - tooltip_width),
            )
            tooltip_y = min(
                y + UI_CONSTANTS.TOOLTIP_OFFSET_Y,
                max(0, screen_height - tooltip_height),
            )
            self.tooltip_window.wm_geometry(f"+{tooltip_x}+{tooltip_y}")
            self.tooltip_window.deiconify()
        except (AttributeError, OSError, tk.TclError, TypeError, ValueError):
            log_exception(logger, "Failed to show tooltip")
            self.hide_tooltip()

    def hide_tooltip(self):
        """Hide tooltip window."""
        try:
            if self.tooltip_window is not None:
                self.tooltip_window.withdraw()
                self._clear_tooltip_content()
            self.tooltip_item = None
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to hide tooltip")

    def _clear_tooltip_content(self):
        """Remove the previous row's widgets while retaining the popup window."""
        if self.tooltip_window is not None:
            for child in self.tooltip_window.winfo_children():
                child.destroy()
        self.tooltip_image = None
