"""Filter Panel Manager

This module manages the left filter panel UI components for the supernova application.
Follows SOLID principles by isolating UI creation, event handling, and state management
for the filter controls.
"""

import os
import tkinter as tk
from dataclasses import dataclass
from datetime import date
from tkinter import messagebox
from typing import Any, Callable, Dict, Optional

import customtkinter as ctk

from app.config.ui_constants import (
    THEME_COLORS,
    UI_CONSTANTS,
    UI_STRINGS,
)
from app.i18n import _, get_language, set_language
from app.models.equipment_profile import EquipmentProfile
from app.services.observation_time_service import ObservationTimeService
from app.ui.date_time_picker import DateTimePickerDialog
from app.utils.logger import get_logger, log_exception
from app.utils.time_utils import to_local_time

logger = get_logger(__name__)


@dataclass
class FilterPanelCallbacks:
    """Callbacks for filter panel interactions."""

    on_clear_results: Callable[[], None]
    on_persist_prefs: Callable[[], None]
    on_update_visibility_ui: Callable[[], None]
    on_language_change: Callable[[], None]
    on_add_site: Callable[[], None]
    on_add_visibility_window: Callable[[], None]


class FilterPanelManager:
    """Manages the filter panel UI components and their interactions.

    This class is responsible for:
    - Creating all filter panel widgets (labels, entries, comboboxes)
    - Setting up event bindings
    - Managing widget state (enable/disable)
    - Coordinating with callbacks for business logic

    Follows Single Responsibility Principle by focusing only on UI management.
    """

    def __init__(
        self,
        parent: Any,
        variables: Dict[str, tk.Variable],
        sites: Dict[str, Any],
        visibility_windows: Dict[str, Dict[str, float]],
        callbacks: FilterPanelCallbacks,
        dark_mode: Optional[tk.BooleanVar] = None,
        equipment_profile_names: Optional[list[str]] = None,
        equipment_profiles: Optional[Dict[str, EquipmentProfile]] = None,
    ):
        """Initialize the filter panel manager.

        Args:
            parent: Parent widget to contain the filter panel
            variables: Dictionary of tk.StringVar objects for form fields
            sites: Dictionary of available observation sites
            visibility_windows: Dictionary of visibility window configurations
            callbacks: FilterPanelCallbacks object with event handlers
            dark_mode: Optional BooleanVar for dark mode state
        """
        self.parent = parent
        self.variables = variables
        self.sites = sites
        self.visibility_windows = visibility_windows
        self.callbacks = callbacks
        self.dark_mode = dark_mode
        self.equipment_profile_names = equipment_profile_names or []
        self.equipment_profiles = equipment_profiles or {}
        self.active_target = "supernovae"

        # Widget references
        self.frame: Optional[ctk.CTkFrame] = None
        self.widgets: Dict[str, Any] = {}

    def build(self) -> ctk.CTkFrame:
        """Build and return the filter panel frame with all widgets.

        Returns:
            CTkFrame containing all filter panel widgets
        """
        self.frame = ctk.CTkFrame(self.parent, fg_color="transparent")
        self.frame.grid(column=0, row=0, sticky="nsew", padx=8, pady=8)

        # Configure columns
        try:
            self.frame.grid_columnconfigure(0, weight=1)
            self.frame.grid_columnconfigure(1, weight=1)
            self.frame.grid_columnconfigure(2, weight=0)
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to configure filter panel grid columns")

        self._ensure_galaxy_variables()

        # Build shared observing controls.
        self._build_section_heading(
            _("Observation setup"), row=0, key="label_observation_section"
        )
        self._build_observation_datetime_control(row=1)
        self._build_duration_control(row=3, column=0)
        self._build_min_latitude_control(row=3, column=1)
        self._build_site_control(row=5)
        self._build_equipment_profile_control(row=7)
        self._build_visibility_window_control(row=10)
        self._build_visibility_values_label(row=12)

        criteria_frame = ctk.CTkFrame(self.frame, fg_color="transparent")
        criteria_frame.grid(column=0, row=13, columnspan=3, sticky="ew")
        criteria_frame.grid_columnconfigure(0, weight=1)
        self.supernova_criteria_frame = ctk.CTkFrame(criteria_frame, fg_color="transparent")
        self.galaxy_criteria_frame = ctk.CTkFrame(criteria_frame, fg_color="transparent")
        for column in range(2):
            self.supernova_criteria_frame.grid_columnconfigure(column, weight=1)
            self.galaxy_criteria_frame.grid_columnconfigure(column, weight=1)
        self.supernova_criteria_frame.grid(row=0, column=0, sticky="ew")
        self.galaxy_criteria_frame.grid(row=0, column=0, sticky="ew")
        self._build_section_heading(
            _("Supernova criteria"),
            row=0,
            key="label_criteria_section",
            parent=self.supernova_criteria_frame,
        )
        self._build_magnitude_control(
            row=1, column=0, parent=self.supernova_criteria_frame
        )
        self._build_days_to_search_control(
            row=1, column=1, parent=self.supernova_criteria_frame
        )
        self._build_galaxy_controls(self.galaxy_criteria_frame)
        self._build_language_control(row=14)
        self._build_rochester_attribution(row=16)
        self.set_target("supernovae")

        # Set up change callbacks
        self._setup_variable_traces()

        return self.frame

    def _build_section_heading(
        self, text: str, row: int, key: str, parent: Optional[Any] = None
    ) -> None:
        heading = ctk.CTkLabel(
            parent or self.frame,
            text=text,
            font=ctk.CTkFont(size=15, weight="bold"),
        )
        heading.grid(column=0, row=row, columnspan=3, padx=5, pady=(8, 2), sticky=tk.W)
        self.widgets[key] = heading

    def _build_field_label(
        self,
        key: str,
        text: str,
        row: int,
        column: int,
        parent: Optional[Any] = None,
    ) -> None:
        label = ctk.CTkLabel(
            parent or self.frame,
            text=text,
            anchor=tk.W,
            justify=tk.LEFT,
            wraplength=155,
        )
        label.grid(column=column, row=row, padx=5, pady=(5, 1), sticky="w")
        self.widgets[key] = label

    def _build_magnitude_control(
        self, row: int, column: int, parent: Optional[Any] = None
    ) -> None:
        """Build magnitude input control."""
        parent = parent or self.frame
        self._build_field_label(
            "label_magnitude", _("Max. magnitude: "), row, column, parent
        )

        entry = ctk.CTkEntry(
            parent,
            textvariable=self.variables["magnitude"],
            width=150,
            corner_radius=14,
        )
        entry.grid(column=column, row=row + 1, padx=5, pady=(1, 5), sticky="ew")
        self.widgets["entry_magnitude"] = entry

    def _build_days_to_search_control(
        self, row: int, column: int, parent: Optional[Any] = None
    ) -> None:
        """Build days to search input control."""
        parent = parent or self.frame
        self._build_field_label(
            "label_days_to_search",
            _("Find the n previous days: "),
            row,
            column,
            parent,
        )

        entry = ctk.CTkEntry(
            parent,
            textvariable=self.variables["days_to_search"],
            width=150,
            corner_radius=14,
        )
        entry.grid(column=column, row=row + 1, padx=5, pady=(1, 5), sticky="ew")
        self.widgets["entry_days_to_search"] = entry

    def _ensure_galaxy_variables(self) -> None:
        """Create default galaxy filter variables for legacy manager callers."""
        defaults = {
            "galaxy_min_magnitude": "",
            "galaxy_max_magnitude": "",
            "galaxy_min_size": "",
            "galaxy_max_size": "",
            "galaxy_morphology": "Any",
        }
        for key, value in defaults.items():
            if key not in self.variables:
                self.variables[key] = tk.StringVar(master=self.parent, value=value)
        if "equipment_profile" not in self.variables:
            self.variables["equipment_profile"] = tk.StringVar(master=self.parent, value="")
        if "search_simbad" not in self.variables:
            self.variables["search_simbad"] = tk.BooleanVar(
                master=self.parent, value=False
            )

    def _build_galaxy_controls(self, parent: Any) -> None:
        """Build galaxy magnitude, angular-size, morphology, and source filters."""
        self._build_section_heading(
            _("Galaxy criteria"), row=0, key="label_galaxy_criteria", parent=parent
        )
        for key, text, row, column in (
            ("label_galaxy_min_magnitude", _("Min. V magnitude:"), 1, 0),
            ("label_galaxy_max_magnitude", _("Max. V magnitude:"), 1, 1),
            ("label_galaxy_min_size", _("Min. major axis (arcmin):"), 3, 0),
            ("label_galaxy_max_size", _("Max. major axis (arcmin):"), 3, 1),
        ):
            self._build_field_label(key, text, row, column, parent)

        for key, variable, row, column in (
            ("entry_galaxy_min_magnitude", "galaxy_min_magnitude", 2, 0),
            ("entry_galaxy_max_magnitude", "galaxy_max_magnitude", 2, 1),
            ("entry_galaxy_min_size", "galaxy_min_size", 4, 0),
            ("entry_galaxy_max_size", "galaxy_max_size", 4, 1),
        ):
            entry = ctk.CTkEntry(
                parent,
                textvariable=self.variables[variable],
                width=150,
                corner_radius=14,
            )
            entry.grid(column=column, row=row, padx=5, pady=(1, 5), sticky="ew")
            self.widgets[key] = entry

        self._build_field_label(
            "label_galaxy_morphology", _("Morphology:"), 5, 0, parent
        )
        morphology = ctk.CTkComboBox(
            parent,
            values=["Any", "Spiral", "Elliptical", "Irregular"],
            variable=self.variables["galaxy_morphology"],
            width=150,
            corner_radius=14,
        )
        morphology.grid(
            column=0, row=6, columnspan=2, padx=5, pady=(1, 5), sticky="ew"
        )
        self.widgets["combobox_galaxy_morphology"] = morphology

        simbad_check = ctk.CTkCheckBox(
            parent,
            text=_("Search SIMBAD online"),
            variable=self.variables["search_simbad"],
            corner_radius=14,
        )
        simbad_check.grid(
            column=0, row=7, columnspan=2, padx=5, pady=(5, 8), sticky="w"
        )
        self.widgets["checkbutton_search_simbad"] = simbad_check

    def set_target(self, target: str) -> None:
        """Show the active target's criteria, sharing the observing context."""
        self.active_target = "galaxies" if target == "galaxies" else "supernovae"
        if target == "galaxies":
            self.supernova_criteria_frame.grid_remove()
            self.galaxy_criteria_frame.grid()
        else:
            self.galaxy_criteria_frame.grid_remove()
            self.supernova_criteria_frame.grid()
        self._update_attribution_label()

    def _attribution_text(self) -> str:
        if self.active_target == "galaxies":
            if self.variables["search_simbad"].get():
                return _("Galaxy data is queried online from SIMBAD.")
            return _(
                "Offline galaxy catalog: OpenNGC (CC BY-SA 4.0). "
                "See github.com/mattiaverga/OpenNGC."
            )
        return _(
            "All data is obtained from https://www.rochesterastronomy.org/snimages/ . "
            "Please collaborate with Latest Supernovae Site."
        )

    def _update_attribution_label(self) -> None:
        label = self.widgets.get("text_rochester")
        if label is not None:
            label.configure(text=self._attribution_text())

    def _build_observation_datetime_control(self, row: int) -> None:
        """Build the combined observation date and start-time picker control."""
        self._build_field_label(
            "label_observation_datetime",
            _("Observation date and start time (local): "),
            row,
            0,
        )
        self.widgets["label_observation_datetime"].grid_configure(columnspan=3)
        button = ctk.CTkButton(
            self.frame,
            text="",
            width=300,
            corner_radius=14,
            command=self._open_observation_datetime_picker,
        )
        button.grid(column=0, row=row + 1, columnspan=2, padx=5, pady=(1, 5), sticky="ew")
        self.widgets["button_observation_datetime"] = button
        self._update_observation_datetime_button()

    def _open_observation_datetime_picker(self) -> None:
        """Open the date/time picker and apply its selection to the filter variables."""
        try:
            selected_date = date.fromisoformat(
                str(self.variables["observation_date"].get())
            )
            selected_time = ObservationTimeService.normalize_time(
                str(self.variables["observation_time"].get())
            )
        except (KeyError, ValueError, tk.TclError):
            messagebox.showerror(
                _("Invalid date or time"),
                _("Choose a valid observation date and start time."),
                parent=self.parent.winfo_toplevel(),
            )
            return

        frame = self.frame
        if frame is None:
            logger.error("Cannot open date/time picker before the filter panel is built")
            return

        dialog = DateTimePickerDialog(frame, selected_date, selected_time)
        frame.wait_window(dialog)
        if dialog.result is None:
            return

        observation_date, observation_time = dialog.result
        self.variables["observation_date"].set(observation_date)
        self.variables["observation_time"].set(observation_time)

    def _update_observation_datetime_button(self, *_args) -> None:
        """Show the currently selected date and start time on the picker button."""
        button = self.widgets.get("button_observation_datetime")
        if button is None:
            return
        selected_date = str(self.variables["observation_date"].get())
        selected_time = str(self.variables["observation_time"].get())
        button.configure(text=f"{selected_date} {selected_time}".strip())

    def _build_duration_control(self, row: int, column: int) -> None:
        """Build observation duration input control."""
        self._build_field_label(
            "label_duration", _("Hours of observation: "), row, column
        )

        entry = ctk.CTkEntry(
            self.frame,
            textvariable=self.variables["observation_duration"],
            width=150,
            corner_radius=14,
        )
        entry.grid(column=column, row=row + 1, padx=5, pady=(1, 5), sticky="ew")
        self.widgets["entry_duration"] = entry

    def _build_site_control(self, row: int) -> None:
        """Build site selection control with edit button."""
        self._build_field_label("label_site", _("Site: "), row, 0)
        self.widgets["label_site"].grid_configure(columnspan=3)

        site_values = sorted(list(self.sites.keys()))
        combobox = ctk.CTkComboBox(
            self.frame,
            values=site_values,
            variable=self.variables["site"],
            width=150,
            corner_radius=14,
        )
        combobox.grid(column=0, row=row + 1, columnspan=2, padx=5, pady=(1, 5), sticky="ew")
        self.widgets["combobox_site"] = combobox

        button = ctk.CTkButton(
            self.frame,
            text=UI_STRINGS.EDIT_ICON,
            width=32,
            height=32,
            corner_radius=14,
            command=self.callbacks.on_add_site,
        )
        button.grid(column=2, row=row + 1, padx=(2, 10), pady=(1, 5), sticky=tk.W)
        self.widgets["button_add_site"] = button

    def _build_equipment_profile_control(self, row: int) -> None:
        """Build the telescope-camera profile selector."""
        self._build_field_label("label_equipment_profile", _("Equipment profile:"), row, 0)
        self.widgets["label_equipment_profile"].grid_configure(columnspan=3)
        combobox = ctk.CTkComboBox(
            self.frame,
            values=[""] + sorted(self.equipment_profile_names),
            variable=self.variables["equipment_profile"],
            width=150,
            corner_radius=14,
        )
        combobox.grid(
            column=0, row=row + 1, columnspan=3, padx=5, pady=(1, 5), sticky="ew"
        )
        self.widgets["combobox_equipment_profile"] = combobox
        fov_label = ctk.CTkLabel(
            self.frame,
            text=_("FOV: —"),
            anchor=tk.W,
            font=ctk.CTkFont(size=11),
            text_color=("gray40", "gray70"),
        )
        fov_label.grid(
            column=0, row=row + 2, columnspan=3, padx=8, pady=(0, 5), sticky=tk.W
        )
        self.widgets["label_equipment_profile_fov"] = fov_label

    def _build_visibility_window_control(self, row: int) -> None:
        """Build visibility window selection control with edit button."""
        self._build_field_label("label_visibility", _("Visibility window:"), row, 0)
        self.widgets["label_visibility"].grid_configure(columnspan=3)

        vis_values = [""] + sorted(list(self.visibility_windows.keys()))
        combobox = ctk.CTkComboBox(
            self.frame,
            values=vis_values,
            variable=self.variables["visibility_window"],
            width=150,
            corner_radius=14,
        )
        combobox.grid(column=0, row=row + 1, columnspan=2, padx=5, pady=(1, 5), sticky="ew")
        self.widgets["combobox_visibility"] = combobox

        # Bind selection event
        try:
            combobox.bind(
                "<<ComboboxSelected>>", lambda ev: self.callbacks.on_update_visibility_ui()
            )
        except (AttributeError, tk.TclError):
            try:
                self.variables["visibility_window"].trace_add(
                    "write", lambda *a: self.callbacks.on_update_visibility_ui()
                )
            except (AttributeError, tk.TclError, TypeError):
                log_exception(logger, "Failed to bind visibility window updates")

        button = ctk.CTkButton(
            self.frame,
            text=UI_STRINGS.EDIT_ICON,
            width=32,
            height=32,
            corner_radius=14,
            command=self.callbacks.on_add_visibility_window,
        )
        button.grid(column=2, row=row + 1, padx=(2, 10), pady=(1, 5), sticky=tk.W)
        self.widgets["button_add_visibility"] = button

    def _build_min_latitude_control(self, row: int, column: int) -> None:
        """Build minimum latitude input control."""
        self._build_field_label("label_min_latitude", _("Min height: "), row, column)

        entry = ctk.CTkEntry(
            self.frame,
            textvariable=self.variables["min_latitude"],
            width=150,
            corner_radius=14,
        )
        entry.grid(column=column, row=row + 1, padx=5, pady=(1, 5), sticky="ew")
        self.widgets["entry_min_latitude"] = entry

    def _build_visibility_values_label(self, row: int) -> None:
        """Build label to display visibility window values."""
        label = ctk.CTkLabel(self.frame, text="", justify=tk.LEFT, anchor=tk.W)
        label.grid(column=0, row=row, padx=5, columnspan=3, pady=(0, 6), sticky=tk.W)
        self.widgets["label_visibility_values"] = label

    def _build_language_control(self, row: int) -> None:
        """Build language selection control."""
        label = ctk.CTkLabel(self.frame, text=_("Language:"))
        label.grid(column=0, row=row, padx=5, pady=(5, 1), sticky=tk.W)
        self.widgets["label_language"] = label

        # Get available languages
        try:
            locales_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "locales"
            )
            lang_values = [
                d for d in os.listdir(locales_dir) if os.path.isdir(os.path.join(locales_dir, d))
            ]
        except (OSError, IOError, AttributeError):
            lang_values = ["en", "es"]

        if "en" not in lang_values:
            lang_values.append("en")

        current_lang = get_language()
        if not current_lang:
            try:
                set_language("en")
                current_lang = "en"
            except (ImportError, AttributeError, ValueError):
                current_lang = "en"

        lang_var = tk.StringVar(value=current_lang)
        self.variables["language"] = lang_var

        try:
            combobox = ctk.CTkComboBox(
                self.frame,
                values=sorted(lang_values),
                variable=lang_var,
                command=lambda _language: self.callbacks.on_language_change(),
                width=90,
                corner_radius=14,
            )
        except (AttributeError, tk.TclError, TypeError):
            combobox = ctk.CTkComboBox(
                self.frame,
                values=sorted(lang_values),
                command=lambda _language: self.callbacks.on_language_change(),
                width=90,
                corner_radius=14,
            )

        combobox.grid(column=0, row=row + 1, padx=5, pady=(1, 5), sticky="w")
        self.widgets["combobox_language"] = combobox

        try:
            combobox.set(lang_var.get() or "en")
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to set language combobox initial value")

    def _build_rochester_attribution(self, row: int) -> None:
        """Build Rochester attribution text."""
        try:
            rochester_text = self._attribution_text()
            text_widget = ctk.CTkLabel(
                self.frame,
                text=rochester_text,
                wraplength=320,
                height=UI_CONSTANTS.ROCHESTER_TEXT_HEIGHT * 18,
                width=340,
                justify=tk.LEFT,
                anchor=tk.W,
                corner_radius=6,
                padx=8,
                pady=6,
            )

            text_widget.configure(
                fg_color=(
                    THEME_COLORS.LIGHT_ROCHESTER_BG,
                    THEME_COLORS.DARK_ROCHESTER_BG,
                )
            )

            text_widget.grid(
                column=0, row=row, columnspan=3, padx=5, pady=(2, 6), sticky="ew"
            )
            self.widgets["text_rochester"] = text_widget
        except (AttributeError, tk.TclError, TypeError, ImportError):
            log_exception(logger, "Failed to build Rochester attribution text")

    def _setup_variable_traces(self) -> None:
        """Set up traces on variables to trigger callbacks."""
        try:
            # Callback that clears results and persists prefs
            # Note: tkinter trace callbacks receive (var, index, mode) arguments
            def clear_and_persist(*_a):
                self.callbacks.on_clear_results(*_a)
                self.callbacks.on_persist_prefs(*_a)
                self._update_attribution_label()

            # Trace key variables
            self._safe_trace_add(self.variables["magnitude"], clear_and_persist)
            self._safe_trace_add(self.variables["days_to_search"], clear_and_persist)
            self._safe_trace_add(self.variables["observation_date"], clear_and_persist)
            self._safe_trace_add(self.variables["observation_time"], clear_and_persist)
            self._safe_trace_add(
                self.variables["observation_date"],
                self._update_observation_datetime_button,
            )
            self._safe_trace_add(
                self.variables["observation_time"],
                self._update_observation_datetime_button,
            )
            self._safe_trace_add(self.variables["observation_duration"], clear_and_persist)
            self._safe_trace_add(self.variables["site"], clear_and_persist)
            self._safe_trace_add(self.variables["min_latitude"], clear_and_persist)
            self._safe_trace_add(
                self.variables["equipment_profile"],
                lambda *_a: self._update_equipment_profile_fov(),
            )
            for key in (
                "galaxy_min_magnitude",
                "galaxy_max_magnitude",
                "galaxy_min_size",
                "galaxy_max_size",
                "galaxy_morphology",
                "search_simbad",
            ):
                self._safe_trace_add(self.variables[key], clear_and_persist)

            # Visibility window needs extra update
            def vis_callback(*_a):
                self.callbacks.on_clear_results(*_a)
                self.callbacks.on_persist_prefs(*_a)
                self.callbacks.on_update_visibility_ui()

            self._safe_trace_add(self.variables["visibility_window"], vis_callback)

            # Language only persists
            try:
                if "language" in self.variables:
                    self._safe_trace_add(
                        self.variables["language"], self.callbacks.on_persist_prefs
                    )
            except (AttributeError, TypeError):
                log_exception(logger, "Failed to add language trace callback")
            self._update_equipment_profile_fov()
        except (AttributeError, TypeError):
            log_exception(logger, "Failed to setup filter panel variable traces")

    def _safe_trace_add(self, var: tk.Variable, callback: Callable) -> None:
        """Safely add a trace to a variable, handling exceptions."""
        try:
            var.trace_add("write", callback)
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to add variable trace callback")

    def update_visibility_values_label(self, text: str) -> None:
        """Update the visibility values label text.

        Args:
            text: Text to display in the visibility values label
        """
        try:
            if "label_visibility_values" in self.widgets:
                widget = self.widgets["label_visibility_values"]
                widget.configure(text=text)
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to update visibility values label")

    def set_min_latitude_state(self, state: str) -> None:
        """Enable or disable the min latitude entry.

        Args:
            state: "normal" to enable, "disabled" to disable
        """
        try:
            if "entry_min_latitude" in self.widgets:
                self.widgets["entry_min_latitude"].configure(state=state)
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to update min latitude entry state")

    def update_site_values(self, site_values: list) -> None:
        """Update the site combobox values.

        Args:
            site_values: List of site names
        """
        try:
            if "combobox_site" in self.widgets:
                self.widgets["combobox_site"].configure(values=site_values)
        except (AttributeError, tk.TclError, TypeError, KeyError):
            log_exception(logger, "Failed to update site combobox values")

    def update_visibility_window_values(self, vis_values: list) -> None:
        """Update the visibility window combobox values.

        Args:
            vis_values: List of visibility window names
        """
        try:
            if "combobox_visibility" in self.widgets:
                self.widgets["combobox_visibility"].configure(values=vis_values)
        except (AttributeError, tk.TclError, TypeError, KeyError):
            log_exception(logger, "Failed to update visibility combobox values")

    def update_equipment_profile_values(
        self,
        profile_names: list[str],
        profiles: Optional[Dict[str, EquipmentProfile]] = None,
    ) -> None:
        """Update profile selector values after configuration changes."""
        self.equipment_profile_names = profile_names
        if profiles is not None:
            self.equipment_profiles = profiles
        try:
            if "combobox_equipment_profile" in self.widgets:
                self.widgets["combobox_equipment_profile"].configure(
                    values=[""] + sorted(profile_names)
                )
            self._update_equipment_profile_fov()
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to update equipment profile values")

    def _update_equipment_profile_fov(self) -> None:
        """Show the selected profile's horizontal and vertical FOV in arcminutes."""
        label = self.widgets.get("label_equipment_profile_fov")
        variable = self.variables.get("equipment_profile")
        if label is None or variable is None:
            return

        profile_name = str(variable.get() or "")
        profile = self.equipment_profiles.get(profile_name)
        if profile is None:
            text = _("FOV: —")
        else:
            width, height = profile.field_of_view_degrees()
            text = _("FOV: {width:.2f}′ × {height:.2f}′").format(
                width=width * 60, height=height * 60
            )
        label.configure(text=text)

    def refresh_labels(self) -> None:
        """Refresh all label texts after language change."""
        try:
            if "label_criteria_section" in self.widgets:
                self.widgets["label_criteria_section"].configure(
                    text=_("Supernova criteria")
                )
            if "label_magnitude" in self.widgets:
                widget = self.widgets["label_magnitude"]
                widget.configure(text=_("Max. magnitude: "))
            if "label_days_to_search" in self.widgets:
                widget = self.widgets["label_days_to_search"]
                widget.configure(text=_("Find the n previous days: "))
            if "label_observation_datetime" in self.widgets:
                self.widgets["label_observation_datetime"].configure(
                    text=_("Observation date and start time (local): ")
                )
            if "label_duration" in self.widgets:
                widget = self.widgets["label_duration"]
                widget.configure(text=_("Hours of observation: "))
            if "label_site" in self.widgets:
                self.widgets["label_site"].configure(text=_("Site: "))
            if "label_visibility" in self.widgets:
                widget = self.widgets["label_visibility"]
                widget.configure(text=_("Visibility window:"))
            if "label_equipment_profile" in self.widgets:
                self.widgets["label_equipment_profile"].configure(
                    text=_("Equipment profile:")
                )
            self._update_equipment_profile_fov()
            if "label_min_latitude" in self.widgets:
                widget = self.widgets["label_min_latitude"]
                widget.configure(text=_("Min height: "))
            for key, text in (
                ("label_galaxy_criteria", _("Galaxy criteria")),
                ("label_galaxy_min_magnitude", _("Min. V magnitude:")),
                ("label_galaxy_max_magnitude", _("Max. V magnitude:")),
                ("label_galaxy_min_size", _("Min. major axis (arcmin):")),
                ("label_galaxy_max_size", _("Max. major axis (arcmin):")),
                ("label_galaxy_morphology", _("Morphology:")),
            ):
                if key in self.widgets:
                    self.widgets[key].configure(text=text)
            if "checkbutton_search_simbad" in self.widgets:
                self.widgets["checkbutton_search_simbad"].configure(
                    text=_("Search SIMBAD online")
                )
            if "label_language" in self.widgets:
                widget = self.widgets["label_language"]
                widget.configure(text=_("Language:"))

            # Update Rochester attribution text
            if "text_rochester" in self.widgets:
                text_widget = self.widgets["text_rochester"]
                text_widget.configure(text=self._attribution_text())
        except (AttributeError, tk.TclError, ImportError):
            log_exception(logger, "Failed to refresh filter panel labels")

    def apply_theme(self, dark_mode: bool) -> None:
        """Reapply paired theme colors to the attribution label.

        Args:
            dark_mode: True for dark mode, False for light mode
        """
        _ = dark_mode
        try:
            if "text_rochester" in self.widgets:
                self.widgets["text_rochester"].configure(
                    fg_color=(
                        THEME_COLORS.LIGHT_ROCHESTER_BG,
                        THEME_COLORS.DARK_ROCHESTER_BG,
                    )
                )
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to apply filter panel theme")
