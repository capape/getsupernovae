#!/usr/bin/env python3
"""Get Supernovae - Desktop application for tracking supernova discoveries.

This is the main entry point for the Get Supernovae application, a CustomTkinter-based
desktop application that fetches and displays supernova data from online sources,
calculates visibility windows, and generates observation reports.
"""

# Check supernova data
#

import math
import os
import sys
import tkinter as tk
import webbrowser
from datetime import datetime, timedelta
from io import BytesIO
from tkinter import messagebox
from typing import TYPE_CHECKING, Any, Optional

import customtkinter as ctk
import astropy.units as u
from astropy.coordinates import EarthLocation
from astropy.time import Time

# ensure local modules in this directory can be imported when script run directly
sys.path.insert(0, os.path.dirname(__file__))

from app.config.snconfig import (
    bootstrap_config,
    load_old_supernovae,
    load_pdf_settings,
    load_sites,
    load_visibility_windows,
)
from app.config.ui_constants import DEFAULT_VALUES, UI_STRINGS
from app.models.galaxy import Galaxy, GalaxySearchCriteria
from app.models.equipment_profile import EquipmentProfile
from app.coordinators.results_tree_coordinator import ResultsTreeCoordinator
from app.i18n import _
from app.reports.plotutils import make_visibility_overview_png
from app.services.galaxy_search_service import format_galaxy_size, format_transit_time
from app.services.dss_image_service import build_dss_image_url
from app.services.observation_time_service import ObservationTimeService
from app.ui.discovery_workspace import DiscoveryWorkspaceManager
from app.ui.filter_panel_manager import FilterPanelCallbacks, FilterPanelManager
from app.ui.results_panel_manager import ResultsPanelCallbacks, ResultsPanelManager
from app.ui.skychart_window import SkyChartWindow
from app.ui.toolbar_manager import ToolbarCallbacks, ToolbarManager
from app.ui.visibility_chart_window import VisibilityChartWindow
from app.utils.skychart import make_sky_chart
from app.utils.logger import get_logger, log_exception

ctk.set_default_color_theme("blue")
ctk.set_appearance_mode("dark")

if TYPE_CHECKING:
    from app.coordinators.dialog_coordinator import DialogCoordinator
    from app.coordinators.galaxy_search_coordinator import GalaxySearchCoordinator
    from app.coordinators.language_coordinator import LanguageCoordinator
    from app.coordinators.preferences_coordinator import PreferencesCoordinator
    from app.services.galaxy_search_service import GalaxySearchService
    from app.coordinators.report_coordinator import ReportCoordinator
    from app.coordinators.search_coordinator import SearchCoordinator
    from app.coordinators.theme_coordinator import ThemeCoordinator
    from app.services.gaia_query_service import GaiaQueryService
    from app.ui.results_presenter import ResultsPresenter

bootstrap_config()
old_supernovae = load_old_supernovae()
sites = load_sites()
visibility_windows = load_visibility_windows()
logger = get_logger(__name__)


class SupernovaCallBackData:  # pylint: disable=too-few-public-methods
    """Data container for supernova observation search parameters.

    This class holds the search criteria and observation parameters
    needed for supernova queries and visibility calculations.
    """

    def __init__(
        self,
        magnitude,
        observation_date,
        observation_time,
        observation_hours,
        days_to_search,
        site,
        min_latitude,
        visibility_window_name=None,
    ):
        """Initialize supernova callback data with search parameters.

        Args:
            magnitude: Maximum magnitude threshold for filtering
            observation_date: Date of observation (YYYY-MM-DD format)
            observation_time: Time of observation (HH:MM:SS format)
            observation_hours: Duration of observation window in hours
            days_to_search: Number of days to search back from observation date
            site: EarthLocation object for observation site
            min_latitude: Minimum altitude threshold in degrees
            visibility_window_name: Optional name of visibility window configuration
        """
        self.magnitude = magnitude
        self.observation_date = observation_date
        self.observation_time = ObservationTimeService.normalize_time(observation_time)
        self.observation_hours = observation_hours
        self.days_to_search = days_to_search
        self.site = site
        self.min_latitude = min_latitude
        # Convert local UI-provided date/time to an astropy Time (UTC)
        self.observation_start = ObservationTimeService.get_astropy_time(
            self.observation_date, self.observation_time
        )
        self.from_date_time = self.observation_start - timedelta(days=int(days_to_search))
        self.from_date = self.from_date_time.strftime("%Y-%m-%d")
        self.visibility_window_name = visibility_window_name


class SearchFilters:  # pylint: disable=too-few-public-methods
    """Data class to hold supernova search filter parameters."""

    def __init__(
        self,
        magnitude: str,
        days_to_search: int,
        observation_date: datetime,
        observation_time: str,
        observation_hours: int,
        site: str,
        min_latitude: float,
        visibility_window_name: str | None = None,
    ):
        """Initialize search filter parameters.

        Args:
            magnitude: Maximum magnitude threshold as string
            days_to_search: Number of days to search back
            observation_date: Date of observation
            observation_time: Time of observation as string (HH:MM:SS)
            observation_hours: Duration of observation window in hours
            site: Name of observation site (key in sites dictionary)
            min_latitude: Minimum altitude threshold in degrees
            visibility_window_name: Optional name of visibility window configuration
        """
        self.magnitude = magnitude
        self.days_to_search = days_to_search
        self.observation_date = observation_date
        self.observation_time = observation_time
        self.observation_hours = observation_hours
        self.site = site
        self.min_latitude = min_latitude
        self.visibility_window_name = visibility_window_name


class SupernovasApp(ctk.CTk):
    """Main application class for Get Supernovae.

    Many attributes are initialized by InitializationBuilder.build().
    """

    # Type hints for attributes set by InitializationBuilder
    presenter: "ResultsPresenter"
    report_coordinator: "ReportCoordinator"
    search_coordinator: "SearchCoordinator"
    galaxy_search_coordinator: "GalaxySearchCoordinator"
    galaxy_search_service: "GalaxySearchService"
    site: tk.StringVar
    visibility_window: tk.StringVar

    # State management
    _initializing: bool
    refreshing: bool
    supernova_data: dict
    supernovas_found: list | None
    galaxies_found: list | None
    active_target: str

    # Tk variables
    dark_mode: tk.BooleanVar
    days_to_search: tk.StringVar
    lang_var: tk.StringVar
    magnitude: tk.StringVar
    min_latitud: tk.StringVar
    observation_date: tk.StringVar
    observation_duration: tk.StringVar
    observation_time: tk.StringVar
    results: tk.StringVar
    galaxy_min_magnitude: tk.StringVar
    galaxy_max_magnitude: tk.StringVar
    galaxy_min_size: tk.StringVar
    galaxy_max_size: tk.StringVar
    galaxy_morphology: tk.StringVar
    search_simbad: tk.BooleanVar
    equipment_profile: tk.StringVar
    equipment_profiles: dict[str, EquipmentProfile]
    gaia_query_service: "GaiaQueryService"
    sky_chart_image_cache: dict[tuple[str, str], bytes]
    sky_chart_cache_settings: Optional[tuple[float, float, float]]
    sky_chart_window: Any

    # UI managers
    filter_panel_manager: "FilterPanelManager"
    results_panel_manager: "ResultsPanelManager"
    toolbar_manager: "ToolbarManager"
    workspace_manager: "DiscoveryWorkspaceManager"

    # Coordinators (in addition to report_coordinator and search_coordinator above)
    dialog_coordinator: "DialogCoordinator"
    language_coordinator: "LanguageCoordinator"
    preferences_coordinator: "PreferencesCoordinator"
    theme_coordinator: "ThemeCoordinator"
    tree_coordinator: "ResultsTreeCoordinator"

    # Widget references from FilterPanelManager
    cb_lang: Any
    cb_site: Any
    cb_visibility: Any
    entry_latitud: Any
    label_days_to_search: Any
    label_duration: Any
    label_init_time: Any
    label_lang: Any
    label_latitud: Any
    label_magnitude: Any
    label_observation_date: Any
    label_site: Any
    label_visibility: Any
    rochester_text: Any
    visibility_values_label: Any

    # Widget references from ResultsPanelManager
    exit_button: Any
    label_results: Any
    pdf_button: Any
    progress_bar: Any
    results_tree: Any
    search_button: Any
    txt_button: Any

    # Widget references from ToolbarManager
    dark_toggle: Any
    edit_old_button: Any
    find_stars_button: Any
    ignore_selected_button: Any

    #
    # Create object with filters to search
    #
    def _safe_trace_add(self, var, callback):
        """Add a trace callback to a Tk variable, with fallbacks for
        environments with different `trace_add` signatures.
        """
        try:
            var.trace_add(["write", "unset"], callback)
            return
        except (TypeError, AttributeError, RuntimeError):
            log_exception(logger, "Failed to add combined trace callback")
        try:
            var.trace_add("write", callback)
            return
        except (TypeError, AttributeError, RuntimeError):
            log_exception(logger, "Failed to add write trace callback")
        try:
            var.trace_add("unset", callback)
        except (TypeError, AttributeError, RuntimeError):
            log_exception(logger, "Failed to add unset trace callback")

    def get_data_to_search(self):
        """Retrieve current search filter parameters from UI variables."""
        try:
            callback_data = SupernovaCallBackData(
                self.magnitude.get(),
                self.observation_date.get(),
                self.observation_time.get(),
                self.observation_duration.get(),
                self.days_to_search.get(),
                sites[self.site.get()],
                self.min_latitud.get(),
                getattr(self, "visibility_window", None) and self.visibility_window.get(),
            )
            return callback_data
        except (ValueError, AttributeError, TypeError) as ex:
            messagebox.showerror(
                _("Invalid input"),
                _(
                    "Invalid observation time. Use HH, HH:MM or HH:MM:SS.\n\nDetails: {error}"
                ).format(error=str(ex)),
            )
            return None

    #
    # Check if there is already a search done with current filters
    #
    def has_results(self):
        """Check if there are search results available."""
        if self.supernovas_found is None:
            return False
        return True

    #
    # PDF button callback
    #
    def on_pdf_export_clicked(
        self, e: SupernovaCallBackData, include_sky_chart: bool = False
    ):
        """Generate PDF report using report coordinator."""
        self.report_coordinator.generate_pdf_report(
            e, include_sky_chart=include_sky_chart
        )

    def on_visibility_chart_clicked(self, criteria: Optional[SupernovaCallBackData]):
        """Display the all-supernova visibility overview in a new window."""
        if criteria is None:
            return
        if not self.supernovas_found:
            self._show_info_dialog(_("No results"), _("Search for supernovae first."))
            return

        try:
            window_name = criteria.visibility_window_name
            if window_name:
                window = load_visibility_windows().get(window_name, {})
                min_altitude = float(window.get("min_alt", 0.0))
            else:
                min_altitude = float(criteria.min_latitude)

            observation_end = criteria.observation_start + timedelta(
                hours=int(criteria.observation_hours)
            )
            image_data = make_visibility_overview_png(
                self.supernovas_found,
                criteria.site,
                min_altitude=min_altitude,
                observation_start=criteria.observation_start,
                observation_end=observation_end,
            )
            if image_data is None:
                self._show_info_dialog(
                    _("Visibility chart"),
                    _("No visibility data is available to plot."),
                )
                return

            self.visibility_chart_window = VisibilityChartWindow(
                self, _("Supernova visibility"), image_data
            )
        except (AttributeError, TypeError, ValueError, OSError, RuntimeError, tk.TclError) as error:
            log_exception(logger, "Failed to display all-supernova visibility chart")
            self._show_error_dialog(
                _("Visibility chart"),
                _("Could not create visibility chart: {error}").format(error=str(error)),
            )

    def _get_sky_chart_settings(self) -> tuple[float, float, float]:
        """Return selected FOV dimensions and its radius-based Gaia magnitude limit."""
        selected_fov = self._get_selected_equipment_fov() or (0.5, 0.5)
        fov_radius_arcmin = math.hypot(*selected_fov) * 30
        if fov_radius_arcmin <= 15:
            magnitude_limit = 21.0
        elif fov_radius_arcmin <= 30:
            magnitude_limit = 19.0
        elif fov_radius_arcmin <= 60:
            magnitude_limit = 16.5
        elif fov_radius_arcmin <= 90:
            magnitude_limit = 16.0
        else:
            magnitude_limit = 15.0
        return selected_fov[0], selected_fov[1], magnitude_limit

    def _invalidate_sky_chart_cache_for_search(self) -> None:
        """Discard rendered charts when the selected FOV changes."""
        settings = self._get_sky_chart_settings()
        cached_settings = getattr(self, "sky_chart_cache_settings", None)
        if cached_settings is not None and settings != cached_settings:
            self.sky_chart_image_cache.clear()
        self.sky_chart_cache_settings = settings

    def _generate_sky_chart_for_target(self, target: Any) -> None:
        """Generate or display a cached on-demand SkyChart for one supernova."""
        try:
            coordinates = getattr(target, "coordinates", None)
            if coordinates is None:
                raise ValueError("Selected supernova has no coordinates")

            fov_width_deg, fov_height_deg, magnitude_limit = (
                self._get_sky_chart_settings()
            )
            settings = (fov_width_deg, fov_height_deg, magnitude_limit)
            if self.sky_chart_cache_settings != settings:
                self.sky_chart_image_cache = {}
                self.sky_chart_cache_settings = settings

            name = str(getattr(target, "name", "") or _("Supernova"))
            coordinate_key = str(coordinates.icrs.to_string("decimal", precision=12))
            cache_key = (name, coordinate_key)
            image_data = self.sky_chart_image_cache.get(cache_key)
            if image_data is None:
                image_data = make_sky_chart(
                    target,
                    fov_deg=max(fov_width_deg, fov_height_deg),
                    mag_limit=magnitude_limit,
                    fmt="svg",
                    gaia_query_service=self.gaia_query_service,
                    chart_fov_deg=(fov_width_deg, fov_height_deg),
                )
                if image_data is None:
                    self._show_info_dialog(
                        _("SkyChart unavailable"),
                        _("No Gaia sources were returned for this supernova."),
                    )
                    return
                if not isinstance(image_data, BytesIO):
                    raise TypeError("SkyChart renderer did not return an SVG buffer")
                image_data = image_data.getvalue()
                self.sky_chart_image_cache[cache_key] = image_data

            self.sky_chart_window = SkyChartWindow(
                self,
                _("SkyChart for {name}").format(name=name),
                image_data,
                min_width=1024,
            )
        except (
            AttributeError,
            ImportError,
            OSError,
            TypeError,
            ValueError,
            RuntimeError,
            tk.TclError,
        ) as error:
            log_exception(logger, "Failed to generate selected-supernova SkyChart")
            self._show_error_dialog(
                _("SkyChart"),
                _("Could not create SkyChart: {error}").format(error=str(error)),
            )

    #
    # TXT button callback
    #
    def on_text_export_clicked(self, e: SupernovaCallBackData):
        """Generate TXT report using report coordinator."""
        self.report_coordinator.generate_txt_report(e)

    #
    #  Refresh button callback
    #
    def on_refresh_clicked(self, e: Optional[SupernovaCallBackData]):
        """Refresh search results using the search coordinator."""
        if self.active_target == "galaxies":
            criteria = self._get_galaxy_search_criteria()
            if criteria is not None:
                self.galaxy_search_coordinator.search_async(criteria)
            return
        if e is None:
            e = self.get_data_to_search()
        if e is None:
            return
        force_download = self.results_panel_manager.force_download_var.get()
        self.search_coordinator.refresh_search(e, force_download=force_download)

    @staticmethod
    def _optional_float(variable: tk.StringVar, label: str) -> Optional[float]:
        """Parse a blank-or-numeric galaxy bound and reject non-finite values."""
        value = variable.get().strip()
        if not value:
            return None
        try:
            number = float(value)
        except ValueError as error:
            raise ValueError(f"{label} must be a number") from error
        if not math.isfinite(number):
            raise ValueError(f"{label} must be finite")
        return number

    def _get_galaxy_search_criteria(self) -> Optional[GalaxySearchCriteria]:
        """Build validated galaxy criteria from shared and galaxy-specific controls."""
        try:
            window_name = self.visibility_window.get()
            visibility = load_visibility_windows().get(window_name, {})
            if window_name and visibility:
                min_altitude = float(visibility.get("min_alt", 0.0))
                max_altitude = float(visibility.get("max_alt", 90.0))
                min_azimuth = float(visibility.get("min_az", 0.0))
                max_azimuth = float(visibility.get("max_az", 360.0))
            else:
                min_altitude = float(self.min_latitud.get())
                max_altitude = 90.0
                min_azimuth = 0.0
                max_azimuth = 360.0

            morphology = self.galaxy_morphology.get()
            return GalaxySearchCriteria(
                observation_start=ObservationTimeService.get_astropy_time(
                    self.observation_date.get(), self.observation_time.get()
                ),
                duration_hours=float(self.observation_duration.get()),
                site=sites[self.site.get()],
                min_altitude=min_altitude,
                max_altitude=max_altitude,
                min_azimuth=min_azimuth,
                max_azimuth=max_azimuth,
                min_magnitude=self._optional_float(
                    self.galaxy_min_magnitude, _("Minimum V magnitude")
                ),
                max_magnitude=self._optional_float(
                    self.galaxy_max_magnitude, _("Maximum V magnitude")
                ),
                min_size_arcmin=self._optional_float(
                    self.galaxy_min_size, _("Minimum angular size")
                ),
                max_size_arcmin=self._optional_float(
                    self.galaxy_max_size, _("Maximum angular size")
                ),
                morphology=None if morphology == "Any" else morphology,
                search_simbad=self.search_simbad.get(),
            )
        except (AttributeError, KeyError, TypeError, ValueError) as error:
            self._show_error_dialog(
                _("Invalid input"),
                _("Check the galaxy filters and observing setup: {error}").format(
                    error=str(error)
                ),
            )
            return None

    def _make_visibility_chart_for_target(self, target: Any) -> Optional[bytes]:
        """Render one target using the shared visibility-overview styling."""
        try:
            window_name = self.visibility_window.get()
            visibility = load_visibility_windows().get(window_name, {})
            min_altitude = (
                float(visibility.get("min_alt", 0.0))
                if window_name and visibility
                else float(self.min_latitud.get())
            )
            observation_start = ObservationTimeService.get_astropy_time(
                self.observation_date.get(), self.observation_time.get()
            )
            observation_end = observation_start + timedelta(
                hours=float(self.observation_duration.get())
            )
            return make_visibility_overview_png(
                [target],
                sites[self.site.get()],
                min_altitude=min_altitude,
                observation_start=observation_start,
                observation_end=observation_end,
                show_observation_interval=True,
                figsize=(6.0, 3.5),
                title=f"{getattr(target, 'name', None) or _('Object')}",
            )
        except (
            AttributeError,
            KeyError,
            OSError,
            OverflowError,
            RuntimeError,
            TypeError,
            ValueError,
        ) as error:
            log_exception(logger, f"Failed to render selected-object visibility chart: {error}")
            return None

    #
    # Do a async search
    #
    def on_search_async(self, e: SupernovaCallBackData, source="SEARCH"):
        """Execute async search using the search coordinator."""
        self._invalidate_sky_chart_cache_for_search()
        self.search_coordinator.search_async(e, source)

    def _handle_search_results(self, results, error_text):
        """Handle search results from coordinator.

        Args:
            results: List of supernovae or None if error
            error_text: Error message if any, or empty string
        """
        try:
            self.supernovas_found = results
            if results:
                fov_arcmin = load_pdf_settings()["sky_chart_fov_arcmin"]
                self.gaia_query_service.prefetch_for_supernovae(
                    results,
                    fov_deg=fov_arcmin / 60.0,
                )
            self.results_panel_manager.update_data_refreshed(
                self.search_coordinator.downloaded_at
            )
            if self.active_target != "supernovae":
                return

            # Update results display
            if error_text:
                self.set_results_text(error_text)
            elif results:
                self.set_results_text("")
            else:
                self.set_results_text("ERROR: No results")
        except (AttributeError, TypeError, KeyError):
            log_exception(logger, "Failed to handle search results")

    def _handle_galaxy_results(self, galaxies, error_text):
        """Render galaxy search results or an explicit provider error."""
        self.galaxies_found = galaxies
        if self.active_target != "galaxies":
            return
        tree = self.results_tree
        if tree is None:
            return
        try:
            for item in tree.get_children():
                tree.delete(item)
            self.supernova_data.clear()
            if error_text:
                tree.insert(
                    "",
                    "end",
                    values=(f"ERROR: {error_text}",) + ("",) * (len(tree["columns"]) - 1),
                )
                self.results_panel_manager.update_result_count(0)
                return

            for index, galaxy in enumerate(galaxies or []):
                magnitude = (
                    f"{galaxy.magnitude:.1f}" if galaxy.magnitude is not None else ""
                )
                distance = (
                    f"{galaxy.distance_mpc:.2f}"
                    if galaxy.distance_mpc is not None
                    else ""
                )
                altitude = (
                    f"{galaxy.altitude:.1f}" if galaxy.altitude is not None else ""
                )
                values = (
                    galaxy.name,
                    ", ".join(galaxy.alternative_names),
                    magnitude,
                    distance,
                    format_galaxy_size(galaxy),
                    galaxy.morphology,
                    galaxy.hubble_type or "",
                    galaxy.constellation,
                    altitude,
                    format_transit_time(galaxy.transit_time),
                )
                tag = (
                    UI_STRINGS.TAG_EVEN_ROW
                    if index % 2 == 0
                    else UI_STRINGS.TAG_ODD_ROW
                )
                item_id = tree.insert("", "end", values=values, tags=(tag,))
                self.supernova_data[item_id] = galaxy
            self.results_panel_manager.update_result_count(len(self.supernova_data))
            self.workspace_manager.show_selected_galaxy()
        except (AttributeError, TypeError, ValueError, tk.TclError) as error:
            log_exception(logger, f"Failed to render galaxy search results: {error}")
            self._show_error_dialog(
                _("Galaxy search"),
                _("Could not display galaxy results: {error}").format(error=str(error)),
            )

    def _set_button_state(self, button_name: str, state: str):
        """Set button state from coordinator.

        Args:
            button_name: Button identifier ("pdf", "txt", "refresh")
            state: Button state ("normal", "disabled")
        """
        try:
            tk_state = tk.NORMAL if state == "normal" else tk.DISABLED
            if button_name == "pdf" and hasattr(self, "pdfButton"):
                self.pdf_button["state"] = tk_state
            elif button_name == "txt" and hasattr(self, "txtButton"):
                self.txt_button["state"] = tk_state
            elif button_name == "refresh" and hasattr(self, "searchButton"):
                self.search_button["state"] = tk_state
        except (AttributeError, KeyError, tk.TclError):
            log_exception(logger, f"Failed to set {button_name} button state to {state}")

    def start_progress_bar(self):
        """Start the progress bar animation."""
        self.results_panel_manager.start_progress_bar()

    def end_progress_bar(self):
        """Stop the progress bar animation."""
        self.results_panel_manager.stop_progress_bar()

    def _set_galaxy_search_button_state(self, searching: bool) -> None:
        """Disable repeat galaxy searches while the current query is running."""
        try:
            self.results_panel_manager.set_button_state(
                "button_refresh", tk.DISABLED if searching else tk.NORMAL
            )
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to update galaxy search button state")

    def _show_yes_no_dialog(self, title: str, message: str, icon_type: str = "question") -> bool:
        """Show a yes/no dialog and return the user's choice.

        Args:
            title: Dialog title
            message: Dialog message
            icon_type: Icon type for the dialog

        Returns:
            True if user clicked Yes, False otherwise
        """
        return messagebox.askyesno(title, message, icon=icon_type)

    def _show_warning_dialog(self, title: str, message: str):
        """Show a warning dialog.

        Args:
            title: Dialog title
            message: Dialog message
        """
        messagebox.showwarning(title, message)

    def _show_info_dialog(self, title: str, message: str):
        """Show an info dialog.

        Args:
            title: Dialog title
            message: Dialog message
        """
        messagebox.showinfo(title, message)

    def _show_error_dialog(self, title: str, message: str):
        """Show an error dialog.

        Args:
            title: Dialog title
            message: Dialog message
        """
        messagebox.showerror(title, message)

    def _get_selected_supernova(self):
        """Get the currently selected supernova from the results tree.

        Returns:
            Supernova object if one is selected, None otherwise
        """
        try:
            selection = self.results_tree.selection()
            if not selection:
                return None

            item = selection[0]
            if item not in self.supernova_data:
                return None

            return self.supernova_data[item]
        except (KeyError, AttributeError):
            return None

    def _update_sites_combobox(self, values: list, selected: str | None = None):
        """Update site combobox with new values.

        Args:
            values: List of site names
            selected: Site name to select
        """
        try:
            self.filter_panel_manager.update_site_values(values)
            if selected:
                self.site.set(selected)
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to update sites combobox")

    def _update_visibility_windows_combobox(self, values: list, selected: str | None = None):
        """Update visibility window combobox with new values.

        Args:
            values: List of visibility window names
            selected: Visibility window name to select
        """
        try:
            self.filter_panel_manager.update_visibility_window_values(values)
            if selected:
                self.visibility_window.set(selected)
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to update visibility windows combobox")

    def _enable_find_stars_button(self, _button_name: str):
        """Enable selected-supernova actions.

        Args:
            _button_name: Button name (not used, kept for interface compatibility)
        """
        try:
            if hasattr(self, "find_stars_button") and self.find_stars_button:
                self.find_stars_button.configure(state=tk.NORMAL)
            if hasattr(self, "open_dss_image_button") and self.open_dss_image_button:
                self.open_dss_image_button.configure(state=tk.NORMAL)
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to enable selected-supernova actions")

    def _disable_find_stars_button(self, _button_name: str):
        """Disable selected-supernova actions.

        Args:
            _button_name: Button name (not used, kept for interface compatibility)
        """
        try:
            if hasattr(self, "find_stars_button") and self.find_stars_button:
                self.find_stars_button.configure(state=tk.DISABLED)
            if hasattr(self, "open_dss_image_button") and self.open_dss_image_button:
                self.open_dss_image_button.configure(state=tk.DISABLED)
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to disable selected-supernova actions")

    def on_clear_results(self, _var, _index, _mode):
        """Clear the active target's results when one of its filters changes.

        Args:
            _var: Variable that changed (unused, required by trace callback)
            _index: Index (unused, required by trace callback)
            _mode: Mode (unused, required by trace callback)
        """
        if getattr(self, "active_target", "supernovae") == "galaxies":
            self.galaxies_found = None
            try:
                self.results_panel_manager.clear_tree()
                self.results_panel_manager.update_result_count(0)
                self.workspace_manager.show_selected_galaxy()
            except (AttributeError, tk.TclError):
                log_exception(logger, "Failed to clear galaxy results after filter change")
        else:
            self.supernovas_found = None
        self._update_filter_summary()

    def set_results_text(self, datatxt: str):
        """Helper to update the results table from supernova data."""
        # Clear existing tree entries
        try:
            for item in self.results_tree.get_children():
                self.results_tree.delete(item)
            self.supernova_data.clear()
            self.results_panel_manager.update_result_count(0)
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to clear existing results tree entries")
        if hasattr(self, "workspace_manager"):
            self.workspace_manager.show_selected_supernova()

        # If datatxt is an error message, show it
        if datatxt and (datatxt.startswith("ERROR") or self.supernovas_found is None):
            try:
                # Insert error as a single row
                self.results_tree.insert(
                    "", "end", values=(datatxt, "", "", "", "", "", "", "", "", "", "")
                )
            except (AttributeError, tk.TclError):
                log_exception(logger, "Failed to render error row in results tree")
            return

        # Populate tree from self.supernovas_found
        try:
            if self.supernovas_found:
                for idx, sn in enumerate(self.supernovas_found):
                    presenter = self.presenter
                    try:
                        row = presenter.present(sn)
                    except (AttributeError, TypeError, ValueError):
                        # Fallback to minimal row on presenter error
                        row = (
                            getattr(sn, "name", ""),
                            getattr(sn, "type", ""),
                            getattr(sn, "mag", "") or "",
                            getattr(sn, "date", "") or "",
                            "",
                            getattr(sn, "host", ""),
                            getattr(sn, "constellation", ""),
                            "",
                            "",
                            "🔗",
                            "🔗",
                        )

                    # Determine brightness tag based on numeric magnitude
                    mag_val = None
                    try:
                        mag_attr = getattr(sn, "mag", None)
                        if mag_attr is not None:
                            mag_val = float(mag_attr)
                    except (ValueError, TypeError):
                        mag_val = None

                    is_bright = (
                        mag_val is not None and mag_val < DEFAULT_VALUES.BRIGHT_MAGNITUDE_THRESHOLD
                    )
                    tag = (
                        (
                            UI_STRINGS.TAG_EVEN_ROW_BRIGHT
                            if idx % 2 == 0
                            else UI_STRINGS.TAG_ODD_ROW_BRIGHT
                        )
                        if is_bright
                        else (UI_STRINGS.TAG_EVEN_ROW if idx % 2 == 0 else UI_STRINGS.TAG_ODD_ROW)
                    )

                    item_id = self.results_tree.insert("", "end", values=row, tags=(tag,))
                    self.supernova_data[item_id] = sn
            self.results_panel_manager.update_result_count(len(self.supernova_data))
        except (AttributeError, TypeError, KeyError, tk.TclError) as e:
            # If population fails, show error
            try:
                self.results_tree.insert(
                    "", "end", values=(f"Error: {str(e)}", "", "", "", "", "", "", "", "", "", "")
                )
            except (AttributeError, tk.TclError):
                log_exception(logger, "Failed to render exception row in results tree")

    def build_left_panel(self):
        """Build the discovery header and observation/search filter rail."""
        try:
            self.workspace_manager = DiscoveryWorkspaceManager(
                parent=self,
                dark_mode=self.dark_mode,
                on_dark_mode_toggle=self.theme_coordinator.apply_theme,
                on_configuration=self.open_configuration_dialog,
                get_visibility_chart=self._make_visibility_chart_for_target,
                on_target_change=self._on_target_change,
                on_open_dss_image=self._open_dss_image_for_galaxy,
                on_create_sky_chart=self._generate_sky_chart_for_target,
            )
            self.workspace_manager.build()

            # Prepare variables dictionary for the filter panel
            filter_variables = {
                "magnitude": self.magnitude,
                "days_to_search": self.days_to_search,
                "observation_date": self.observation_date,
                "observation_time": self.observation_time,
                "observation_duration": self.observation_duration,
                "site": self.site,
                "visibility_window": self.visibility_window,
                "min_latitude": self.min_latitud,
                "galaxy_min_magnitude": self.galaxy_min_magnitude,
                "galaxy_max_magnitude": self.galaxy_max_magnitude,
                "galaxy_min_size": self.galaxy_min_size,
                "galaxy_max_size": self.galaxy_max_size,
                "galaxy_morphology": self.galaxy_morphology,
                "search_simbad": self.search_simbad,
                "equipment_profile": self.equipment_profile,
            }
            from app.config.snconfig import load_equipment_profiles

            self.equipment_profiles = {
                profile.name: profile for profile in load_equipment_profiles()
            }

            # Create callbacks for the filter panel
            callbacks = FilterPanelCallbacks(
                on_clear_results=self.on_clear_results,
                on_persist_prefs=self.preferences_coordinator.persist_prefs,
                on_update_visibility_ui=self.preferences_coordinator.update_visibility_ui,
                on_language_change=self.language_coordinator.on_language_change,
                on_add_site=self.on_add_site,
                on_add_visibility_window=self.on_add_visibility_window,
            )

            # Create and build the filter panel manager
            self.filter_panel_manager = FilterPanelManager(
                parent=self.workspace_manager.filter_frame,
                variables=filter_variables,
                sites=sites,
                visibility_windows=visibility_windows,
                callbacks=callbacks,
                dark_mode=self.dark_mode,
                equipment_profile_names=list(self.equipment_profiles),
                equipment_profiles=self.equipment_profiles,
            )

            self.filter_panel_manager.build()

            # Store references to commonly accessed widgets for backward compatibility
            self.cb_site = self.filter_panel_manager.widgets.get("combobox_site")
            self.cb_visibility = self.filter_panel_manager.widgets.get("combobox_visibility")
            self.entry_latitud = self.filter_panel_manager.widgets.get("entry_min_latitude")
            self.visibility_values_label = self.filter_panel_manager.widgets.get(
                "label_visibility_values"
            )

            # Store widget references for language change updates
            self.label_magnitude = self.filter_panel_manager.widgets.get("label_magnitude")
            self.label_days_to_search = self.filter_panel_manager.widgets.get(
                "label_days_to_search"
            )
            self.label_observation_date = self.filter_panel_manager.widgets.get(
                "label_observation_date"
            )
            self.label_init_time = self.filter_panel_manager.widgets.get("label_init_time")
            self.label_duration = self.filter_panel_manager.widgets.get("label_duration")
            self.label_site = self.filter_panel_manager.widgets.get("label_site")
            self.label_lang = self.filter_panel_manager.widgets.get("label_language")
            self.label_visibility = self.filter_panel_manager.widgets.get("label_visibility")
            self.label_latitud = self.filter_panel_manager.widgets.get("label_min_latitude")
            self.rochester_text = self.filter_panel_manager.widgets.get("text_rochester")
            self.cb_lang = self.filter_panel_manager.widgets.get("combobox_language")

            # Get lang_var from filter panel manager
            if "language" in filter_variables:
                self.lang_var = filter_variables["language"]
            self._update_filter_summary()

            # Apply persisted prefs if present (best-effort)
            try:
                self.preferences_coordinator.load_and_apply_prefs()
            except (OSError, ValueError, KeyError, AttributeError):
                log_exception(
                    logger, "Failed to load and apply preferences while building left panel"
                )

            # Initialization complete, enable preference persistence
            self._initializing = False
        except (AttributeError, TypeError, tk.TclError):
            log_exception(logger, "Failed to build left panel")

    def build_results_panel(self):
        """Build the results panel using ResultsPanelManager."""
        try:
            # Store references first (needed for coordinator initialization)
            # These will be properly set after building the panel
            self.supernova_data = {}

            # Placeholder callbacks - will be replaced with coordinator methods
            callbacks = ResultsPanelCallbacks(
                on_sort_column=lambda col, is_numeric: None,
                on_double_click=lambda e: None,
                on_motion=lambda e: None,
                on_leave=lambda e: None,
                on_selection_change=lambda e: None,
                on_pdf=lambda: self.on_pdf_export_clicked(self.get_data_to_search()),
                on_pdf_with_skychart=lambda include: self.on_pdf_export_clicked(
                    self.get_data_to_search(), include_sky_chart=include
                ),
                on_visibility_chart=lambda: self.on_visibility_chart_clicked(
                    self.get_data_to_search()
                ),
                on_txt=lambda: self.on_text_export_clicked(self.get_data_to_search()),
                on_refresh=lambda: self.on_refresh_clicked(None),
                on_exit=self.quit,
            )

            # Create and build the results panel manager
            self.results_panel_manager = ResultsPanelManager(
                parent=self.workspace_manager.results_frame,
                callbacks=callbacks,
                dark_mode=self.dark_mode,
            )

            self.results_panel_manager.build()

            # Store references to commonly accessed widgets for backward compatibility
            self.results_tree = self.results_panel_manager.get_tree()
            self.label_results = self.results_panel_manager.widgets.get("label_results")
            self.pdf_button = self.results_panel_manager.widgets.get("button_pdf")
            self.txt_button = self.results_panel_manager.widgets.get("button_txt")
            self.search_button = self.results_panel_manager.widgets.get("button_refresh")
            self.exit_button = self.results_panel_manager.widgets.get("button_exit")
            self.progress_bar = self.results_panel_manager.widgets.get("progress_bar")

            # Use manager's data storage
            self.supernova_data = self.results_panel_manager.supernova_data

            # Initialize ResultsTreeCoordinator to handle all tree interactions
            self.tree_coordinator = ResultsTreeCoordinator(
                tree_widget=self.results_tree,
                supernova_data=self.supernova_data,
                get_dark_mode=lambda: self.dark_mode.get() if hasattr(self, "dark_mode") else False,
                on_enable_button=self._enable_find_stars_button,
                on_disable_button=self._disable_find_stars_button,
                on_show_error=self._show_error_dialog,
                get_visibility_chart=self._make_visibility_chart_for_target,
                get_search_fov_degrees=self._get_selected_equipment_fov,
            )

            # Update callbacks to use coordinator
            updated_callbacks = ResultsPanelCallbacks(
                on_sort_column=self.tree_coordinator.sort_column,
                on_double_click=self.tree_coordinator.on_double_click,
                on_motion=self.tree_coordinator.on_motion,
                on_leave=self.tree_coordinator.on_leave,
                on_selection_change=self.tree_coordinator.on_selection_change,
                on_pdf=lambda: self.on_pdf_export_clicked(self.get_data_to_search()),
                on_pdf_with_skychart=lambda include: self.on_pdf_export_clicked(
                    self.get_data_to_search(), include_sky_chart=include
                ),
                on_visibility_chart=lambda: self.on_visibility_chart_clicked(
                    self.get_data_to_search()
                ),
                on_txt=lambda: self.on_text_export_clicked(self.get_data_to_search()),
                on_refresh=lambda: self.on_refresh_clicked(None),
                on_exit=self.quit,
            )

            # Update callbacks and manually rebind tree events
            self.results_panel_manager.callbacks = updated_callbacks
            self.results_panel_manager.set_target(self.active_target)

            # Rebind tree events with coordinator methods
            try:
                self.results_tree.bind("<Double-Button-1>", self.tree_coordinator.on_double_click)
                self.results_tree.bind("<Motion>", self.tree_coordinator.on_motion)
                self.results_tree.bind("<Leave>", self.tree_coordinator.on_leave)
                self.results_tree.bind(
                    "<<TreeviewSelect>>", self.tree_coordinator.on_selection_change
                )
                self.results_tree.bind(
                    "<<TreeviewSelect>>", self._on_selected_result_change, add="+"
                )
            except (AttributeError, tk.TclError):
                log_exception(logger, "Failed to rebind tree events with coordinator")

            # Create toolbar manager callbacks
            toolbar_callbacks = ToolbarCallbacks(
                on_find_stars=self.tree_coordinator.find_stars_in_simbad,
                on_open_dss_image=self.tree_coordinator.open_dss_image_for_selected_supernova,
                on_ignore_selected=self.on_ignore_selected,
                on_edit_old=self.on_edit_old_supernovae,
                on_dark_mode_toggle=self.theme_coordinator.apply_theme,
                on_configuration=self.open_configuration_dialog,
            )

            # Create and build toolbar manager
            self.toolbar_manager = ToolbarManager(
                parent=self.workspace_manager.inspector_frame,
                callbacks=toolbar_callbacks,
                dark_mode=self.dark_mode,
                grid_column=0,
                grid_row=8,
                columnspan=1,
                vertical=True,
                include_settings=False,
            )

            self.toolbar_manager.build()

            # Store toolbar widget references
            self.find_stars_button = self.toolbar_manager.get_widget("button_find_stars")
            self.open_dss_image_button = self.toolbar_manager.get_widget(
                "button_open_dss_image"
            )
            self.ignore_selected_button = self.toolbar_manager.get_widget("button_ignore_selected")
            self.edit_old_button = self.toolbar_manager.get_widget("button_edit_old")
            self.dark_toggle = self.workspace_manager.widgets.get("toggle_dark_mode")
            self.configuration_button = self.workspace_manager.widgets.get(
                "button_configuration"
            )
            self.results_panel_manager.update_result_count(0)
            self._update_filter_summary()

            # Configure results tree styling
            self.theme_coordinator.configure_results_tree_styling()
        except (AttributeError, TypeError, tk.TclError):
            log_exception(logger, "Failed to build results panel")

    def _get_selected_equipment_fov(self) -> Optional[tuple[float, float]]:
        """Return the selected profile's horizontal and vertical FOV in degrees."""
        profile = self.equipment_profiles.get(self.equipment_profile.get())
        return profile.field_of_view_degrees() if profile else None

    def _open_dss_image_for_galaxy(self, galaxy: Galaxy) -> None:
        """Open the DSS image search for a galaxy in the default browser."""
        try:
            image_url = build_dss_image_url(
                galaxy.coordinates, self._get_selected_equipment_fov()
            )
            if not webbrowser.open(image_url):
                raise OSError("No browser accepted the DSS image URL")
        except (AttributeError, OSError, TypeError, ValueError) as error:
            self._show_error_dialog(
                _("Could not open DSS image"),
                _("The DSS image could not be opened: {error}").format(error=error),
            )

    def open_configuration_dialog(self):
        """Open configuration and refresh available equipment profiles after saving."""
        dialog = self.dialog_coordinator.open_configuration_dialog()
        profiles = getattr(dialog, "equipment_profiles_result", None)
        if profiles is None:
            return

        self.equipment_profiles = {profile.name: profile for profile in profiles}
        self.filter_panel_manager.update_equipment_profile_values(
            list(self.equipment_profiles), self.equipment_profiles
        )
        if self.equipment_profile.get() not in self.equipment_profiles:
            self.equipment_profile.set("")

    def _on_selected_result_change(self, _event=None):
        """Show the selected result in the workspace inspector."""
        try:
            selected = self._get_selected_supernova()
            if self.active_target == "galaxies":
                self.workspace_manager.show_selected_galaxy(selected)
            else:
                self.workspace_manager.show_selected_supernova(selected)
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to update selected supernova inspector")

    def _on_target_change(self, target: str) -> None:
        """Switch target controls and restore that target's previous search results."""
        self.active_target = target
        self.filter_panel_manager.set_target(target)
        self.results_panel_manager.set_target(target)
        self.results_panel_manager.clear_tree()
        self.results_panel_manager.update_result_count(0)
        if target == "galaxies":
            self._handle_galaxy_results(self.galaxies_found, "")
        else:
            self.set_results_text("")
        for key in (
            "button_find_stars",
            "button_open_dss_image",
            "button_ignore_selected",
            "button_edit_old",
        ):
            button = self.toolbar_manager.get_widget(key)
            if button is None:
                continue
            if target == "galaxies":
                button.grid_remove()
            else:
                button.grid()
        self._disable_find_stars_button("find_stars")
        self._update_filter_summary()

    def _update_filter_summary(self):
        """Render the active target's criteria in the results panel."""
        panel = getattr(self, "results_panel_manager", None)
        if panel is None:
            return

        try:
            if self.active_target == "galaxies":
                magnitude = "-".join(
                    value
                    for value in (
                        self.galaxy_min_magnitude.get(),
                        self.galaxy_max_magnitude.get(),
                    )
                    if value
                )
                size = "-".join(
                    value
                    for value in (self.galaxy_min_size.get(), self.galaxy_max_size.get())
                    if value
                )
                morphology = self.galaxy_morphology.get()
                source = _("SIMBAD") if self.search_simbad.get() else _("OpenNGC")
                summary = " · ".join(
                    value
                    for value in (
                        _("V magnitude: {value}").format(value=magnitude)
                        if magnitude
                        else "",
                        _("Major axis: {value} arcmin").format(value=size) if size else "",
                        _("Morphology: {value}").format(value=morphology)
                        if morphology != "Any"
                        else "",
                        source,
                    )
                    if value
                )
            else:
                summary = " · ".join(
                    (
                        _("Magnitude ≤ {value}").format(value=self.magnitude.get()),
                        _("Previous {value} days").format(value=self.days_to_search.get()),
                    )
                )
            panel.update_filter_summary(summary)
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to update active filter summary")

    def refilter_from_cache(self, source="REFRESH"):
        """Re-run selection/filtering on the cached data (if available).

        Uses the search coordinator to refilter without re-downloading.
        If no cached data exists, falls back to a full network download.
        """
        try:
            self.search_coordinator.refilter_from_cache(self.get_data_to_search(), source)
        except (AttributeError, TypeError):
            log_exception(logger, f"Failed to refilter from cache for source={source}")

    def on_ignore_selected(self):
        """Add the currently selected SN to the ignore list."""
        self.dialog_coordinator.ignore_selected_supernova()

    def on_edit_old_supernovae(self):
        """Open the old supernovae editor dialog."""
        self.dialog_coordinator.edit_old_supernovae()

    def on_add_site(self):
        """Open the sites configuration dialog."""
        self.dialog_coordinator.open_sites_dialog()

    def on_add_visibility_window(self):
        """Open the visibility window configuration dialog."""
        self.dialog_coordinator.open_visibility_window_dialog()

    def __init__(
        self, filters, presenter=None, visibility_factory=None, provider_factory=None, reporter=None
    ):
        """Initialize the main Get Supernovae application.

        Args:
            filters: SearchFilters instance with initial filter values
            presenter: Optional custom ResultsPresenter for formatting results
            visibility_factory: Optional factory for creating visibility calculators
            provider_factory: Optional factory for creating data providers
            reporter: Optional custom reporter for generating reports
        """
        super().__init__()
        self.active_target = "supernovae"
        self.galaxies_found = None

        # Use InitializationBuilder to handle complex setup
        from app.ui.initialization_builder import InitializationBuilder

        builder = InitializationBuilder(self, filters)
        builder.build(
            old_supernovae=old_supernovae,
            sites=sites,
            visibility_windows=visibility_windows,
            presenter=presenter,
            visibility_factory=visibility_factory,
            provider_factory=provider_factory,
            reporter=reporter,
        )


def represents_int(s):
    """Check if a string represents an integer."""
    try:
        int(s)
        return True
    except ValueError:
        return False


def main():
    """Main entry point for the application."""
    if len(sys.argv) > 3:
        raise ValueError(_("Usage: getsupernovae.py maxMag lastDays"))

    mag = DEFAULT_VALUES.MAGNITUDE
    days_to_search = DEFAULT_VALUES.DAYS_TO_SEARCH

    if len(sys.argv) == 3:
        if represents_int(sys.argv[2]):
            days_to_search = int(sys.argv[2])
            mag = sys.argv[1]
    elif len(sys.argv) == 2:
        if represents_int(sys.argv[1]):
            mag = sys.argv[1]

    site = EarthLocation(lat=41.55 * u.deg, lon=2.09 * u.deg, height=224 * u.m)

    site = list(sites.keys())[0]

    filters = SearchFilters(
        mag,
        days_to_search,
        datetime.now(),
        DEFAULT_VALUES.OBSERVATION_TIME,
        DEFAULT_VALUES.OBSERVATION_HOURS,
        site,
        DEFAULT_VALUES.MIN_LATITUDE,
    )
    app = SupernovasApp(filters)
    app.mainloop()


# `_parse_row_safe` is provided by `snparser.py` and imported at the top of this file.


if __name__ == "__main__":
    main()
