"""Shared discovery workspace shell for the target search panels."""

from io import BytesIO
import tkinter as tk
from typing import Any, Callable, Dict, Optional

import customtkinter as ctk
from PIL import Image

from app.i18n import _
from app.services.galaxy_distance import distance_mpc_to_mly
from app.utils.logger import get_logger, log_exception

logger = get_logger(__name__)

_INSPECTOR_WIDTH = 600
_INSPECTOR_PADDING = 16
_INSPECTOR_CONTENT_WIDTH = _INSPECTOR_WIDTH - 2 * _INSPECTOR_PADDING
_INSPECTOR_TEXT_WRAP_LENGTH = _INSPECTOR_CONTENT_WIDTH - _INSPECTOR_PADDING
_VISIBILITY_THUMBNAIL_SIZE = (640, 480)
_VISIBILITY_THUMBNAIL_DISPLAY_SIZE = (
    _INSPECTOR_CONTENT_WIDTH,
    round(
        _INSPECTOR_CONTENT_WIDTH
        * _VISIBILITY_THUMBNAIL_SIZE[1]
        / _VISIBILITY_THUMBNAIL_SIZE[0]
    ),
)


class DiscoveryWorkspaceManager:
    """Build the workspace header, filter/results columns, and object inspector."""

    def __init__(
        self,
        parent: Any,
        dark_mode: tk.BooleanVar,
        on_dark_mode_toggle: Callable[[], None],
        on_configuration: Callable[[], None],
        get_visibility_chart: Optional[Callable[[Any], Optional[bytes]]] = None,
        on_target_change: Optional[Callable[[str], None]] = None,
        on_open_dss_image: Optional[Callable[[Any], None]] = None,
        on_create_sky_chart: Optional[Callable[[Any], None]] = None,
    ):
        self.parent = parent
        self.dark_mode = dark_mode
        self.on_dark_mode_toggle = on_dark_mode_toggle
        self.on_configuration = on_configuration
        self.get_visibility_chart = get_visibility_chart
        self.on_target_change = on_target_change
        self.on_open_dss_image = on_open_dss_image
        self.on_create_sky_chart = on_create_sky_chart
        self.widgets: Dict[str, Any] = {}
        self.visibility_photo: Optional[ctk.CTkImage] = None
        self.filter_visible = True
        self.compact_mode = False
        self.showing_details = False
        self.selected_supernova: Any = None
        self.selected_galaxy: Any = None
        self.active_target = "supernovae"
        self.filter_frame: Optional[ctk.CTkScrollableFrame] = None
        self.results_frame: Optional[ctk.CTkFrame] = None
        self.inspector_frame: Optional[ctk.CTkFrame] = None

    def build(self) -> None:
        """Create the responsive header and three-column workspace."""
        self.parent.grid_propagate(flag=False)
        self.parent.grid_columnconfigure(0, weight=0)
        self.parent.grid_columnconfigure(1, weight=1)
        self.parent.grid_columnconfigure(2, weight=0)
        self.parent.grid_rowconfigure(1, weight=1)

        self._build_header()
        self._build_workspace_columns()
        self._build_inspector()
        self._style_target_buttons()
        self.parent.bind("<Configure>", self._on_parent_configure, add="+")

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self.parent, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=3, sticky="ew", padx=20, pady=(16, 8))
        header.grid_columnconfigure(0, weight=1)
        self.widgets["header"] = header

        title_frame = ctk.CTkFrame(header, fg_color="transparent")
        title_frame.grid(row=0, column=0, sticky="w")
        self.widgets["workspace_title"] = ctk.CTkLabel(
            title_frame,
            text=_("Discovery workspace"),
            font=ctk.CTkFont(size=22, weight="bold"),
        )
        self.widgets["workspace_title"].grid(row=0, column=0, sticky="w")
        self.widgets["workspace_subtitle"] = ctk.CTkLabel(
            title_frame,
            text=_("Find targets suited to your observing conditions."),
            text_color=("gray40", "gray70"),
        )
        self.widgets["workspace_subtitle"].grid(row=1, column=0, sticky="w", pady=(2, 0))

        targets = ctk.CTkFrame(header, fg_color="transparent")
        targets.grid(row=0, column=1, sticky="e")
        self.widgets["target_supernovae"] = ctk.CTkButton(
            targets,
            text=_("Supernovae"),
            width=112,
            height=32,
            fg_color=("#d9eaff", "#183c60"),
            text_color=("#174b7a", "#dceeff"),
            corner_radius=8,
            command=lambda: self.select_target("supernovae"),
        )
        self.widgets["target_supernovae"].grid(row=0, column=0, padx=(0, 4))
        self.widgets["target_galaxies"] = ctk.CTkButton(
            targets,
            text=_("Galaxies"),
            width=140,
            corner_radius=14,
            command=lambda: self.select_target("galaxies"),
        )
        self.widgets["target_galaxies"].grid(row=0, column=1, padx=(0, 14))
        controls = ctk.CTkFrame(header, fg_color="transparent")
        controls.grid(row=1, column=0, columnspan=2, sticky="e", pady=(8, 0))
        self.widgets["button_configuration"] = ctk.CTkButton(
            controls,
            text=_("Configuration"),
            width=120,
            command=self.on_configuration,
            corner_radius=14,
        )
        self.widgets["button_configuration"].grid(row=0, column=2, padx=(0, 8))
        self.widgets["toggle_dark_mode"] = ctk.CTkCheckBox(
            controls,
            text=_("Dark mode"),
            variable=self.dark_mode,
            command=self.on_dark_mode_toggle,
        )
        self.widgets["toggle_dark_mode"].grid(row=0, column=3, padx=(0, 8))
        self.widgets["button_toggle_filters"] = ctk.CTkButton(
            controls,
            text=_("Hide filters"),
            width=105,
            command=self.toggle_filter_panel,
            corner_radius=14,
        )
        self.widgets["button_toggle_filters"].grid(row=0, column=4)
        self.widgets["button_toggle_details"] = ctk.CTkButton(
            controls,
            text=_("Show details"),
            width=105,
            command=self.toggle_compact_view,
            corner_radius=14,
        )

    def _build_workspace_columns(self) -> None:
        self.filter_frame = ctk.CTkScrollableFrame(self.parent, corner_radius=12, width=390)
        self.filter_frame.grid(row=1, column=0, sticky="nsew", padx=(20, 8), pady=(4, 16))
        self.results_frame = ctk.CTkFrame(self.parent, corner_radius=12)
        self.results_frame.grid(row=1, column=1, sticky="nsew", padx=8, pady=(4, 16))
        self.results_frame.grid_rowconfigure(1, weight=1)
        self.results_frame.grid_columnconfigure(0, weight=1)

        self.inspector_frame = ctk.CTkFrame(
            self.parent, corner_radius=12, width=_INSPECTOR_WIDTH
        )
        self.inspector_frame.grid(row=1, column=2, sticky="nsew", padx=(8, 20), pady=(4, 16))
        self.inspector_frame.grid_propagate(flag=False)
        self.inspector_frame.grid_columnconfigure(0, weight=1)

    def _build_inspector(self) -> None:
        frame = self.inspector_frame
        if frame is None:
            return

        self.widgets["inspector_title"] = ctk.CTkLabel(
            frame,
            text=_("Selected supernova"),
            font=ctk.CTkFont(size=16, weight="bold"),
        )
        self.widgets["inspector_title"].grid(row=0, column=0, sticky="w", padx=16, pady=(18, 12))

        self.widgets["selected_name"] = ctk.CTkLabel(
            frame,
            text=_("Select a result to see its details."),
            font=ctk.CTkFont(size=18, weight="bold"),
            justify="left",
            anchor="w",
            wraplength=_INSPECTOR_TEXT_WRAP_LENGTH,
        )
        self.widgets["selected_name"].grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))

        self.widgets["selected_summary"] = ctk.CTkLabel(
            frame,
            text="",
            justify="left",
            anchor="nw",
            wraplength=_INSPECTOR_TEXT_WRAP_LENGTH,
        )
        self.widgets["selected_summary"].grid(row=2, column=0, sticky="new", padx=16, pady=4)

        self.widgets["selected_visibility"] = ctk.CTkLabel(
            frame,
            text=_("Select a result to inspect visibility."),
            justify="left",
            anchor="nw",
            wraplength=_INSPECTOR_TEXT_WRAP_LENGTH,
            text_color=("gray40", "gray70"),
        )
        self.widgets["selected_visibility"].grid(
            row=3, column=0, sticky="new", padx=16, pady=(8, 8)
        )
        self.widgets["visibility_chart_title"] = ctk.CTkLabel(
            frame,
            text=_("Visibility graph"),
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self.widgets["visibility_chart_title"].grid(
            row=4, column=0, sticky="w", padx=16, pady=(0, 4)
        )
        self.widgets["visibility_chart"] = ctk.CTkLabel(
            frame,
            text=_("Select a result to see its visibility graph."),
            width=_INSPECTOR_CONTENT_WIDTH,
            height=_VISIBILITY_THUMBNAIL_DISPLAY_SIZE[1],
            corner_radius=12,
            fg_color=("gray95", "gray15"),
            wraplength=_INSPECTOR_TEXT_WRAP_LENGTH,
            justify="center",
        )
        self.widgets["visibility_chart"].grid(
            row=5, column=0, sticky="ew", padx=16, pady=(0, 12)
        )
        ctk.CTkLabel(
            frame,
            text=_("Actions"),
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=6, column=0, sticky="w", padx=16, pady=(4, 0))
        self.widgets["button_dss_image"] = ctk.CTkButton(
            frame,
            text=_("Open DSS image"),
            command=self._open_selected_galaxy_dss_image,
            state=tk.DISABLED,
            corner_radius=14,
        )
        self.widgets["button_dss_image"].grid(
            row=7, column=0, sticky="ew", padx=16, pady=(4, 12)
        )
        self.widgets["button_dss_image"].grid_remove()
        self.widgets["button_generate_sky_chart"] = ctk.CTkButton(
            frame,
            text=_("Generate SkyChart"),
            command=self._generate_selected_sky_chart,
            state=tk.DISABLED,
            corner_radius=14,
        )
        self.widgets["button_generate_sky_chart"].grid(
            row=7, column=0, sticky="ew", padx=16, pady=(4, 12)
        )
        self.widgets["button_generate_sky_chart"].grid_remove()

    def _open_selected_galaxy_dss_image(self) -> None:
        """Forward the selected galaxy to the DSS image callback."""
        galaxy = self.selected_galaxy
        if self.on_open_dss_image is not None and galaxy is not None:
            self.on_open_dss_image(galaxy)

    def _set_dss_image_action(self, galaxy: Any = None) -> None:
        """Enable the DSS link only when a selected galaxy has coordinates."""
        coordinates = getattr(galaxy, "coordinates", None)
        state = (
            tk.NORMAL
            if self.on_open_dss_image is not None and coordinates is not None
            else tk.DISABLED
        )
        self.widgets["button_dss_image"].configure(state=state)
        if galaxy is None:
            self.widgets["button_dss_image"].grid_remove()
        else:
            self.widgets["button_dss_image"].grid()

    def _generate_selected_sky_chart(self) -> None:
        """Forward the selected supernova to the on-demand chart callback."""
        supernova = self.selected_supernova
        if self.on_create_sky_chart is not None and supernova is not None:
            self.on_create_sky_chart(supernova)

    def _set_sky_chart_action(self, supernova: Any = None) -> None:
        """Enable SkyChart generation only for a selected supernova with coordinates."""
        state = (
            tk.NORMAL
            if self.on_create_sky_chart is not None
            and supernova is not None
            and getattr(supernova, "coordinates", None) is not None
            else tk.DISABLED
        )
        self.widgets["button_generate_sky_chart"].configure(state=state)
        if supernova is None:
            self.widgets["button_generate_sky_chart"].grid_remove()
        else:
            self.widgets["button_generate_sky_chart"].grid()

    def toggle_filter_panel(self) -> None:
        """Collapse or restore the filter rail."""
        if self.filter_frame is None:
            return

        self.filter_visible = not self.filter_visible
        if self.filter_visible:
            self.filter_frame.grid()
            self.widgets["button_toggle_filters"].configure(text=_("Hide filters"))
        else:
            self.filter_frame.grid_remove()
            self.widgets["button_toggle_filters"].configure(text=_("Show filters"))

    def select_target(self, target: str) -> None:
        """Switch the active discovery target and notify the application."""
        if target not in {"supernovae", "galaxies"} or target == self.active_target:
            return
        self.active_target = target
        self.widgets["inspector_title"].configure(
            text=_("Selected galaxy") if target == "galaxies" else _("Selected supernova")
        )
        self._style_target_buttons()
        if self.on_target_change is not None:
            self.on_target_change(target)

    def _style_target_buttons(self) -> None:
        """Visually distinguish the selected target button."""
        for target, key in (
            ("supernovae", "target_supernovae"),
            ("galaxies", "target_galaxies"),
        ):
            selected = target == self.active_target
            self.widgets[key].configure(
                fg_color=("#d9eaff", "#183c60") if selected else ("gray85", "gray20"),
                text_color=("#174b7a", "#dceeff") if selected else ("gray25", "gray80"),
            )

    def _on_parent_configure(self, event: tk.Event) -> None:
        if event.widget is self.parent:
            self._set_compact_mode(event.width < 1320)

    def _set_compact_mode(self, enabled: bool) -> None:
        """Switch between side-by-side panels and a compact results/details view."""
        if (
            enabled == self.compact_mode
            or self.results_frame is None
            or self.inspector_frame is None
        ):
            return

        self.compact_mode = enabled
        button = self.widgets["button_toggle_details"]
        if enabled:
            self.showing_details = False
            button.grid(row=0, column=5, padx=(8, 0))
            self.inspector_frame.grid_remove()
            self.results_frame.grid_configure(columnspan=2, padx=(8, 20))
            return

        button.grid_remove()
        self.showing_details = False
        self.inspector_frame.configure(width=_INSPECTOR_WIDTH)
        self.inspector_frame.grid_propagate(flag=False)
        self.results_frame.grid_configure(columnspan=1, padx=8)
        self.results_frame.grid()
        self.inspector_frame.grid(
            row=1, column=2, sticky="nsew", padx=(8, 20), pady=(4, 16)
        )

    def toggle_compact_view(self) -> None:
        """Show either the results or selected-object inspector in compact mode."""
        if not self.compact_mode or self.results_frame is None or self.inspector_frame is None:
            return

        self.showing_details = not self.showing_details
        if self.showing_details:
            self.results_frame.grid_remove()
            self.inspector_frame.configure(width=0)
            self.inspector_frame.grid_propagate(flag=True)
            self.inspector_frame.grid(
                row=1, column=1, columnspan=2, sticky="nsew", padx=8, pady=(4, 16)
            )
            text = _("Show results")
        else:
            self.inspector_frame.grid_remove()
            self.results_frame.grid_configure(column=1, columnspan=2, padx=(8, 20))
            self.results_frame.grid()
            text = _("Show details")
        self.widgets["button_toggle_details"].configure(text=text)

    def show_selected_supernova(self, supernova: Any = None) -> None:
        """Update the inspector with details already available on a result."""
        self.selected_supernova = supernova
        self.selected_galaxy = None
        self._set_dss_image_action()
        self._set_sky_chart_action(supernova)
        if supernova is None:
            self.widgets["selected_name"].configure(text=_("Select a result to see its details."))
            self.widgets["selected_summary"].configure(text="")
            self.widgets["selected_visibility"].configure(
                text=_("Select a result to inspect visibility.")
            )
            self._update_visibility_chart(None)
            return

        name = getattr(supernova, "name", None) or _("Unnamed supernova")
        magnitude = getattr(supernova, "mag", None)
        details = [
            _("Type: {value}").format(value=getattr(supernova, "type", None) or _("Unknown")),
            _("Magnitude: {value}").format(
                value=magnitude if magnitude is not None else _("Unknown")
            ),
            _("Host: {value}").format(value=getattr(supernova, "host", None) or _("Unknown")),
            _("Constellation: {value}").format(
                value=getattr(supernova, "constellation", None) or _("Unknown")
            ),
        ]
        coordinates = getattr(supernova, "coordinates", None)
        if coordinates is not None:
            try:
                details.extend(
                    (
                        _("RA: {value}").format(
                            value=coordinates.ra.to_string(
                                unit="hour", sep=":", precision=1
                            )
                        ),
                        _("Dec: {value}").format(
                            value=coordinates.dec.to_string(
                                unit="degree", sep=":", precision=1, alwayssign=True
                            )
                        ),
                    )
                )
            except (AttributeError, TypeError, ValueError):
                log_exception(logger, "Failed to format selected supernova coordinates")

        visibility = getattr(supernova, "visibility", None)
        if visibility is None:
            visibility_text = _("Visibility data is unavailable.")
        else:
            visible = bool(getattr(visibility, "visible", False))
            visibility_text = _("Visible during this observation") if visible else _(
                "Not visible during this observation"
            )
            max_altitude = getattr(visibility, "max_alt", None)
            if max_altitude is not None:
                try:
                    visibility_text += _("\nMaximum altitude: {value:.1f}°").format(
                        value=float(max_altitude)
                    )
                except (TypeError, ValueError):
                    log_exception(logger, "Failed to format selected supernova maximum altitude")

        self.widgets["selected_name"].configure(text=str(name))
        self.widgets["selected_summary"].configure(text="\n".join(details))
        self.widgets["selected_visibility"].configure(text=visibility_text)
        self._update_visibility_chart(supernova)

    def show_selected_galaxy(self, galaxy: Any = None) -> None:
        """Update the inspector with catalog and observing details for a galaxy."""
        self.selected_galaxy = galaxy
        self.selected_supernova = None
        self._set_sky_chart_action()
        if galaxy is None:
            self._set_dss_image_action()
            self.widgets["selected_name"].configure(text=_("Select a result to see its details."))
            self.widgets["selected_summary"].configure(text="")
            self.widgets["selected_visibility"].configure(
                text=_("Select a result to inspect visibility.")
            )
            self._update_visibility_chart(None)
            return

        self._set_dss_image_action(galaxy)
        magnitude = getattr(galaxy, "magnitude", None)
        distance_mpc = getattr(galaxy, "distance_mpc", None)
        major = getattr(galaxy, "major_axis_arcmin", None)
        minor = getattr(galaxy, "minor_axis_arcmin", None)
        size = _("Unknown")
        if major is not None:
            size = f"{major:g}′"
            if minor is not None:
                size += f" × {minor:g}′"
        distance_source = getattr(galaxy, "distance_source", None)
        if distance_mpc is None:
            distance_text = _("Unknown")
        else:
            if distance_source == "catalog":
                source_label = _("Catalog measurement")
            elif distance_source == "redshift":
                source_label = _("Redshift estimate")
            else:
                source_label = _("Unknown source")
            distance_text = _(
                "{mpc:.2f} Mpc ({mly:.2f} million light-years; {source})"
            ).format(
                mpc=float(distance_mpc),
                mly=distance_mpc_to_mly(float(distance_mpc)),
                source=source_label,
            )
        details = [
            _("Alternative names: {value}").format(
                value=", ".join(getattr(galaxy, "alternative_names", []) or [])
                or _("Unknown")
            ),
            _("Magnitude (V): {value}").format(
                value=magnitude if magnitude is not None else _("Unknown")
            ),
            _("Distance: {value}").format(value=distance_text),
            _("Size: {value}").format(value=size),
            _("Morphology: {value}").format(
                value=getattr(galaxy, "morphology", None) or _("Unknown")
            ),
            _("Hubble type: {value}").format(
                value=getattr(galaxy, "hubble_type", None) or _("Unknown")
            ),
            _("Constellation: {value}").format(
                value=getattr(galaxy, "constellation", None) or _("Unknown")
            ),
        ]
        altitude = getattr(galaxy, "altitude", None)
        if altitude is not None:
            details.append(_("Maximum altitude: {value:.1f}°").format(value=float(altitude)))
        self.widgets["selected_name"].configure(text=str(getattr(galaxy, "name", "") or ""))
        self.widgets["selected_summary"].configure(text="\n".join(details))
        self.widgets["selected_visibility"].configure(
            text=_("Visible during this observation")
        )
        self._update_visibility_chart(galaxy)

    def _update_visibility_chart(self, supernova: Any = None) -> None:
        """Render the selected supernova's visibility curve in the inspector."""
        label = self.widgets["visibility_chart"]
        if supernova is None:
            self._set_visibility_chart_message(
                _("Select a result to see its visibility graph.")
            )
            return

        if self.get_visibility_chart is None:
            self._set_visibility_chart_message(
                _("Visibility graph is unavailable for this result.")
            )
            return

        try:
            image_data = self.get_visibility_chart(supernova)
            if not image_data:
                self._set_visibility_chart_message(
                    _("Visibility graph is unavailable for this result.")
                )
                return

            with Image.open(BytesIO(image_data)) as chart_data:
                chart = chart_data.convert("RGBA")
            chart.thumbnail(_VISIBILITY_THUMBNAIL_SIZE, Image.Resampling.LANCZOS)
            thumbnail = Image.new("RGBA", _VISIBILITY_THUMBNAIL_SIZE, "white")
            thumbnail.alpha_composite(
                chart,
                (
                    (_VISIBILITY_THUMBNAIL_SIZE[0] - chart.width) // 2,
                    (_VISIBILITY_THUMBNAIL_SIZE[1] - chart.height) // 2,
                ),
            )
            image = ctk.CTkImage(
                light_image=thumbnail,
                dark_image=thumbnail,
                size=_VISIBILITY_THUMBNAIL_DISPLAY_SIZE,
            )
            label.configure(image=image, text="")
            self.visibility_photo = image
        except (OSError, ValueError, TypeError, RuntimeError) as error:
            log_exception(logger, f"Failed to render selected-object visibility graph: {error}")
            self._set_visibility_chart_message(
                _("Visibility graph is unavailable for this result.")
            )

    def _set_visibility_chart_message(self, message: str) -> None:
        """Clear the native Tk image before releasing its retained CTkImage."""
        label = self.widgets["visibility_chart"]
        # CTkLabel does not clear its backing Tk label when configured with image=None.
        label._label.configure(image="")
        label.configure(image=None, text=message)
        self.visibility_photo = None

    def refresh_labels(self) -> None:
        """Refresh workspace chrome after the application language changes."""
        self.widgets["workspace_title"].configure(text=_("Discovery workspace"))
        self.widgets["workspace_subtitle"].configure(
            text=_("Find targets suited to your observing conditions.")
        )
        self.widgets["target_supernovae"].configure(text=_("Supernovae"))
        self.widgets["target_galaxies"].configure(text=_("Galaxies"))
        self._style_target_buttons()
        self.widgets["button_configuration"].configure(text=_("Configuration"))
        self.widgets["toggle_dark_mode"].configure(text=_("Dark mode"))
        self.widgets["inspector_title"].configure(
            text=(
                _("Selected galaxy")
                if self.active_target == "galaxies"
                else _("Selected supernova")
            )
        )
        self.widgets["visibility_chart_title"].configure(text=_("Visibility graph"))
        self.widgets["button_generate_sky_chart"].configure(text=_("Generate SkyChart"))
        self.widgets["button_toggle_filters"].configure(
            text=_("Hide filters") if self.filter_visible else _("Show filters")
        )
        self.widgets["button_toggle_details"].configure(
            text=_("Show results") if self.showing_details else _("Show details")
        )
        if self.active_target == "galaxies":
            self.show_selected_galaxy(self.selected_galaxy)
        else:
            self.show_selected_supernova(self.selected_supernova)
        if self.visibility_photo is None:
            self.widgets["visibility_chart"].configure(
                text=(
                    _("Select a result to see its visibility graph.")
                    if self.selected_supernova is None
                    else _("Visibility graph is unavailable for this result.")
                )
            )
