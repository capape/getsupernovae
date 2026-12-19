"""Results Panel Manager

This module manages the results panel UI components for the supernova application.
Follows SOLID principles by isolating UI creation, event handling, and state management
for the results display and associated controls.
"""

import tkinter as tk
from dataclasses import dataclass
from datetime import datetime
from tkinter import ttk
from typing import Any, Callable, Dict, Optional

import customtkinter as ctk

from app.config.ui_constants import (
    UI_CONSTANTS,
    UI_STRINGS,
)
from app.i18n import _
from app.utils.logger import get_logger, log_exception

logger = get_logger(__name__)


@dataclass
class ResultsPanelCallbacks:
    """Callbacks for results panel interactions."""

    on_sort_column: Callable[[str, bool], None]
    on_double_click: Callable[[Any], None]
    on_motion: Callable[[Any], None]
    on_leave: Callable[[Any], None]
    on_selection_change: Callable[[Any], None]
    on_pdf: Callable[[], None]
    on_txt: Callable[[], None]
    on_refresh: Callable[[], None]
    on_exit: Callable[[], None]
    on_visibility_chart: Callable[[], None] = lambda: None
    on_pdf_with_skychart: Optional[Callable[[bool], None]] = None


class ResultsPanelManager:
    """Manages the results panel UI components and their interactions.

    This class is responsible for:
    - Creating the results label and treeview
    - Creating bottom action buttons (PDF, TXT, Visibility chart, Refresh, Exit)
    - Setting up event bindings for tree interactions
    - Managing widget state (enable/disable)
    - Coordinating with callbacks for business logic

    Note: Toolbar (Find Stars, Ignore SN, Edit Old, Dark Mode) is managed by ToolbarManager.

    Follows Single Responsibility Principle by focusing only on UI management.
    """

    def __init__(
        self,
        parent: Any,
        callbacks: ResultsPanelCallbacks,
        dark_mode: Optional[tk.BooleanVar] = None,
    ):
        """Initialize the results panel manager.

        Args:
            parent: Parent widget to contain the results panel
            callbacks: ResultsPanelCallbacks object with event handlers
            dark_mode: Optional BooleanVar for dark mode state
        """
        self.parent = parent
        self.callbacks = callbacks
        self.dark_mode = dark_mode
        self.force_download_var = tk.BooleanVar(master=parent, value=False)
        self.with_skychart_var = tk.BooleanVar(master=parent, value=False)

        # Widget references
        self.widgets: Dict[str, Any] = {}

        # Data storage
        self.supernova_data: Dict[str, Any] = {}
        self.tooltip_window: Optional[ctk.CTkToplevel] = None
        self.tooltip_item: Optional[str] = None

        # Sort state
        self.sort_column: Optional[str] = None
        self.sort_reverse: bool = False
        self.result_count = 0
        self.data_downloaded_at: Optional[datetime] = None
        self.active_target = "supernovae"

    def build(self) -> None:
        """Build all results panel components."""
        self._build_results_label()
        self._build_results_tree()
        self._build_action_buttons()
        self._build_progress_bar()

        # Configure grid weights for resizing
        try:
            self.parent.grid_columnconfigure(0, weight=1)
            self.parent.grid_rowconfigure(1, weight=1)
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to configure results panel grid weights")

    def _build_results_label(self) -> None:
        """Build the results label."""
        try:
            header = ctk.CTkFrame(self.parent, fg_color="transparent")
            header.grid(column=0, row=0, columnspan=5, padx=8, pady=(12, 4), sticky="ew")
            header.grid_columnconfigure(1, weight=1)
            self.widgets["results_header"] = header

            label = ctk.CTkLabel(header, text=_("Results: "))
            label.grid(column=0, row=0, padx=(4, 8), sticky=tk.W)
            self.widgets["label_results"] = label
            summary = ctk.CTkLabel(
                header,
                text="",
                corner_radius=6,
                fg_color=("gray90", "gray20"),
                text_color=("gray35", "gray75"),
                anchor="e",
            )
            summary.grid(column=1, row=0, padx=(8, 4), sticky="e")
            self.widgets["label_filter_summary"] = summary
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build results label")

    def _build_results_tree(self) -> None:
        """Build the results treeview with scrollbars."""
        try:
            # Create frame to hold treeview and scrollbars
            results_frame = ctk.CTkFrame(self.parent, fg_color="transparent")
            results_frame.grid(
                column=0, row=1, columnspan=5, sticky="nsew", padx=8, pady=4
            )
            results_frame.grid_propagate(flag=False)
            results_frame.grid_rowconfigure(0, weight=1)
            results_frame.grid_columnconfigure(0, weight=1)
            self.widgets["results_frame"] = results_frame

            # Define columns
            columns = (
                "name",
                "type",
                "magnitude",
                "date",
                "observation_time",
                "host",
                "constellation",
                "ra",
                "dec",
                "rochester",
                "tns",
            )

            # Create treeview
            tree = ttk.Treeview(
                results_frame,
                columns=columns,
                show="headings",
                selectmode="browse",
                style=UI_STRINGS.RESULTS_TREE_STYLE,
            )
            self.widgets["results_tree"] = tree

            # Configure column headings with sort commands
            tree.heading(
                "name", text=_("Name"), command=lambda: self.callbacks.on_sort_column("name", False)
            )
            tree.heading(
                "type", text=_("Type"), command=lambda: self.callbacks.on_sort_column("type", False)
            )
            tree.heading(
                "magnitude",
                text=_("Mag"),
                command=lambda: self.callbacks.on_sort_column("magnitude", True),
            )
            tree.heading(
                "date", text=_("Date"), command=lambda: self.callbacks.on_sort_column("date", False)
            )
            tree.heading(
                "observation_time",
                text=_("Observation time"),
                command=lambda: self.callbacks.on_sort_column("observation_time", False),
            )
            tree.heading(
                "host", text=_("Host"), command=lambda: self.callbacks.on_sort_column("host", False)
            )
            tree.heading(
                "constellation",
                text=_("Constellation"),
                command=lambda: self.callbacks.on_sort_column("constellation", False),
            )
            tree.heading(
                "ra", text=_("RA"), command=lambda: self.callbacks.on_sort_column("ra", False)
            )
            tree.heading(
                "dec", text=_("Dec"), command=lambda: self.callbacks.on_sort_column("dec", False)
            )
            tree.heading(
                "rochester",
                text=_("Rochester"),
                command=lambda: self.callbacks.on_sort_column("rochester", False),
            )
            tree.heading(
                "tns", text=_("TNS"), command=lambda: self.callbacks.on_sort_column("tns", False)
            )

            # Configure column widths
            tree.column("name", width=UI_CONSTANTS.COL_WIDTH_NAME, anchor=tk.W)
            tree.column("type", width=UI_CONSTANTS.COL_WIDTH_TYPE, anchor=tk.W)
            tree.column("magnitude", width=UI_CONSTANTS.COL_WIDTH_MAGNITUDE, anchor=tk.E)
            tree.column("date", width=UI_CONSTANTS.COL_WIDTH_DATE, anchor=tk.E)
            tree.column("observation_time", width=UI_CONSTANTS.COL_WIDTH_OBS_TIME, anchor=tk.E)
            tree.column("host", width=UI_CONSTANTS.COL_WIDTH_HOST, anchor=tk.W)
            tree.column("constellation", width=UI_CONSTANTS.COL_WIDTH_CONSTELLATION, anchor=tk.W)
            tree.column("ra", width=UI_CONSTANTS.COL_WIDTH_RA, anchor=tk.E)
            tree.column("dec", width=UI_CONSTANTS.COL_WIDTH_DEC, anchor=tk.E)
            tree.column("rochester", width=UI_CONSTANTS.COL_WIDTH_ROCHESTER, anchor=tk.CENTER)
            tree.column("tns", width=UI_CONSTANTS.COL_WIDTH_TNS, anchor=tk.CENTER)

            # Create scrollbars
            vsb = ctk.CTkScrollbar(results_frame, orientation="vertical", command=tree.yview)
            hsb = ctk.CTkScrollbar(results_frame, orientation="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

            # Grid layout
            tree.grid(column=0, row=0, sticky="nsew")
            vsb.grid(column=1, row=0, sticky="ns")
            hsb.grid(column=0, row=1, sticky="ew")

            self.widgets["scrollbar_vertical"] = vsb
            self.widgets["scrollbar_horizontal"] = hsb

            # Bind events
            tree.bind("<Double-Button-1>", self.callbacks.on_double_click)
            tree.bind("<Motion>", self.callbacks.on_motion)
            tree.bind("<Leave>", self.callbacks.on_leave)
            tree.bind("<<TreeviewSelect>>", self.callbacks.on_selection_change)

        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build results tree")

    def _build_action_buttons(self) -> None:
        """Build bottom action buttons (PDF, TXT, Refresh, Exit)."""
        try:
            for column in range(6):
                self.parent.grid_columnconfigure(column, weight=1)

            pdf_controls = ctk.CTkFrame(self.parent, fg_color="transparent")
            pdf_controls.grid(
                column=1,
                row=2,
                columnspan=2,
                sticky=tk.EW,
                padx=(4, 0),
                pady=(6, 12),
            )
            self.widgets["frame_pdf_controls"] = pdf_controls
            pdf_controls.grid_columnconfigure(0, weight=1)

            pdf_btn = ctk.CTkButton(
                pdf_controls,
                text=_("PDF"),
                command=self._on_pdf_clicked,
                corner_radius=14,
            )
            pdf_btn.grid(column=0, row=0, sticky=tk.EW, padx=(0, 4))
            self.widgets["button_pdf"] = pdf_btn

            with_skychart_check = ctk.CTkCheckBox(
                pdf_controls,
                text=_("With SkyChart"),
                variable=self.with_skychart_var,
            )
            with_skychart_check.grid(column=1, row=0, sticky=tk.W)
            self.widgets["checkbutton_with_skychart"] = with_skychart_check

            # TXT button
            txt_btn = ctk.CTkButton(
                self.parent, text=_("TXT"), command=self.callbacks.on_txt, corner_radius=14
            )
            txt_btn.grid(column=3, row=2, sticky=tk.EW, padx=(4, 0), pady=(6, 12))
            self.widgets["button_txt"] = txt_btn

            visibility_chart_btn = ctk.CTkButton(
                self.parent,
                text=_("Visibility chart"),
                command=self.callbacks.on_visibility_chart,
                corner_radius=14,
            )
            visibility_chart_btn.grid(
                column=4, row=2, sticky=tk.EW, padx=(4, 0), pady=(6, 12)
            )
            self.widgets["button_visibility_chart"] = visibility_chart_btn

            # Refresh Search button
            refresh_btn = ctk.CTkButton(
                self.parent,
                text=_("Refresh Search"),
                command=self.callbacks.on_refresh,
                corner_radius=14,
            )
            refresh_btn.grid(column=0, row=2, sticky=tk.EW, padx=(0, 4), pady=(6, 12))
            self.widgets["button_refresh"] = refresh_btn

            force_download_check = ctk.CTkCheckBox(
                self.parent,
                text=_("Force download"),
                variable=self.force_download_var,
            )
            force_download_check.grid(column=0, row=3, sticky=tk.W, padx=8, pady=(0, 12))
            self.widgets["checkbutton_force_download"] = force_download_check
            refreshed = ctk.CTkLabel(
                self.parent,
                text="",
                text_color=("gray35", "gray75"),
                anchor="w",
                wraplength=650,
            )
            refreshed.grid(
                column=1, row=3, columnspan=4, padx=(4, 8), pady=(0, 12), sticky="w"
            )
            self.widgets["label_data_refreshed"] = refreshed

            # Exit button
            exit_btn = ctk.CTkButton(
                self.parent, text=_("Exit"), command=self.callbacks.on_exit, corner_radius=14
            )

            exit_btn.grid(
                column=5,
                row=2,
                padx=(4, 8),
                pady=(6, 12),
                sticky=tk.EW,
            )
            self.widgets["button_exit"] = exit_btn

        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build results action buttons")

    def _on_pdf_clicked(self) -> None:
        """Forward the PDF action with the selected SkyChart option."""
        if self.callbacks.on_pdf_with_skychart is None:
            self.callbacks.on_pdf()
            return
        self.callbacks.on_pdf_with_skychart(self.with_skychart_var.get())

    def _build_progress_bar(self) -> None:
        """Build progress bar (initially hidden)."""
        try:
            progress = ctk.CTkProgressBar(
                self.parent, mode="indeterminate", width=UI_CONSTANTS.PROGRESS_BAR_LENGTH
            )
            self.widgets["progress_bar"] = progress
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build progress bar")

    def get_tree(self) -> Optional[ttk.Treeview]:
        """Get the results treeview widget.

        Returns:
            The treeview widget or None if not built
        """
        return self.widgets.get("results_tree")

    def set_target(self, target: str) -> None:
        """Switch result columns and actions between supernovae and galaxies."""
        self.active_target = "galaxies" if target == "galaxies" else "supernovae"
        tree = self.get_tree()
        if tree is not None:
            self._configure_columns()
        galaxy_mode = self.active_target == "galaxies"
        for key in ("button_pdf", "button_txt", "button_visibility_chart"):
            self._set_widget_visibility(key, not galaxy_mode)
        self._set_widget_visibility("frame_pdf_controls", not galaxy_mode)
        self._set_widget_visibility("checkbutton_with_skychart", not galaxy_mode)
        self._set_widget_visibility("checkbutton_force_download", not galaxy_mode)
        self._set_widget_visibility("label_data_refreshed", not galaxy_mode)
        if "button_refresh" in self.widgets:
            self.widgets["button_refresh"].configure(
                text=_("Search Galaxies") if galaxy_mode else _("Refresh Search")
            )
        self.update_result_count(self.result_count)

    def _configure_columns(self) -> None:
        """Set active target-specific columns and their sortable headings."""
        tree = self.get_tree()
        if tree is None:
            return

        if self.active_target == "galaxies":
            columns = (
                ("name", _("Object"), 180, tk.W, False),
                ("alternative_names", _("Alternative names"), 220, tk.W, False),
                ("magnitude", _("V mag"), 75, tk.E, True),
                ("distance", _("Distance (Mpc)"), 100, tk.E, True),
                ("size", _("Size"), 125, tk.E, False),
                ("morphology", _("Morphology"), 100, tk.W, False),
                ("hubble", _("Hubble type"), 110, tk.W, False),
                ("constellation", _("Constellation"), 110, tk.W, False),
                ("altitude", _("Altitude (°)"), 80, tk.E, True),
                ("transit", _("Transit"), 80, tk.E, False),
            )
        else:
            columns = (
                ("name", _("Name"), UI_CONSTANTS.COL_WIDTH_NAME, tk.W, False),
                ("type", _("Type"), UI_CONSTANTS.COL_WIDTH_TYPE, tk.W, False),
                ("magnitude", _("Mag"), UI_CONSTANTS.COL_WIDTH_MAGNITUDE, tk.E, True),
                ("date", _("Date"), UI_CONSTANTS.COL_WIDTH_DATE, tk.E, False),
                (
                    "observation_time",
                    _("Observation time"),
                    UI_CONSTANTS.COL_WIDTH_OBS_TIME,
                    tk.E,
                    False,
                ),
                ("host", _("Host"), UI_CONSTANTS.COL_WIDTH_HOST, tk.W, False),
                (
                    "constellation",
                    _("Constellation"),
                    UI_CONSTANTS.COL_WIDTH_CONSTELLATION,
                    tk.W,
                    False,
                ),
                ("ra", _("RA"), UI_CONSTANTS.COL_WIDTH_RA, tk.E, False),
                ("dec", _("Dec"), UI_CONSTANTS.COL_WIDTH_DEC, tk.E, False),
                (
                    "rochester",
                    _("Rochester"),
                    UI_CONSTANTS.COL_WIDTH_ROCHESTER,
                    tk.CENTER,
                    False,
                ),
                ("tns", _("TNS"), UI_CONSTANTS.COL_WIDTH_TNS, tk.CENTER, False),
            )

        tree["columns"] = tuple(column[0] for column in columns)
        for column, heading, width, anchor, numeric in columns:
            tree.heading(
                column,
                text=heading,
                command=lambda col=column, is_numeric=numeric: self.callbacks.on_sort_column(
                    col, is_numeric
                ),
            )
            tree.column(column, width=width, anchor=anchor)

    def _set_widget_visibility(self, key: str, visible: bool) -> None:
        widget = self.widgets.get(key)
        if widget is None:
            return
        if visible:
            widget.grid()
        else:
            widget.grid_remove()

    def clear_tree(self) -> None:
        """Clear all items from the results tree."""
        try:
            tree = self.get_tree()
            if tree:
                for item in tree.get_children():
                    tree.delete(item)
            self.supernova_data.clear()
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to clear results tree")

    def add_tree_item(self, values: tuple, tags: tuple = ()) -> Optional[str]:
        """Add an item to the results tree.

        Args:
            values: Tuple of values for the tree columns
            tags: Tuple of tags to apply to the item

        Returns:
            The item ID or None if failed
        """
        try:
            tree = self.get_tree()
            if tree:
                return tree.insert("", "end", values=values, tags=tags)
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to add item to results tree")
        return None

    def set_button_state(self, button_name: str, state: str) -> None:
        """Set the state of a button.

        Args:
            button_name: Name of the button widget (e.g., 'button_pdf')
            state: State to set ('normal', 'disabled', etc.)
        """
        try:
            if button_name in self.widgets:
                self.widgets[button_name].configure(state=state)
        except (AttributeError, tk.TclError, TypeError, KeyError):
            log_exception(logger, f"Failed to set button state: {button_name}")

    def update_result_count(self, count: int) -> None:
        """Display the current number of target rows."""
        self.result_count = count
        if "label_results" in self.widgets:
            self.widgets["label_results"].configure(
                text=_("Galaxy results: {count}").format(count=count)
                if self.active_target == "galaxies"
                else _("Results: {count}").format(count=count)
            )

    def update_filter_summary(self, text: str) -> None:
        """Display a concise summary of the active search criteria."""
        if "label_filter_summary" in self.widgets:
            self.widgets["label_filter_summary"].configure(text=text)

    def update_data_refreshed(self, downloaded_at: Optional[datetime]) -> None:
        """Display when the Rochester source cache was last downloaded."""
        self.data_downloaded_at = downloaded_at
        label = self.widgets.get("label_data_refreshed")
        if label is None:
            return

        text = ""
        if downloaded_at is not None:
            date = downloaded_at.astimezone().strftime("%Y-%m-%d %H:%M")
            text = _(
                "Refreshed on {date}. Force download to get last updates."
            ).format(date=date)
        label.configure(text=text)

    def start_progress_bar(self) -> None:
        """Show and start the progress bar animation."""
        try:
            if "progress_bar" in self.widgets:
                progress = self.widgets["progress_bar"]
                progress.grid(column=0, row=4, columnspan=5, sticky="ew", padx=8, pady=(0, 8))
                progress.start()  # type: ignore[attr-defined]
        except (AttributeError, tk.TclError, KeyError):
            log_exception(logger, "Failed to start progress bar")

    def stop_progress_bar(self) -> None:
        """Stop and hide the progress bar."""
        try:
            if "progress_bar" in self.widgets:
                progress = self.widgets["progress_bar"]
                progress.stop()  # type: ignore[attr-defined]
                progress.grid_forget()
        except (AttributeError, tk.TclError, KeyError):
            log_exception(logger, "Failed to stop progress bar")

    def get_selection(self) -> list:
        """Get the currently selected items in the tree.

        Returns:
            List of selected item IDs
        """
        try:
            tree = self.get_tree()
            if tree:
                return list(tree.selection())
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to get tree selection")
        return []

    def get_tree_children(self) -> tuple:
        """Get all child items in the tree.

        Returns:
            Tuple of item IDs
        """
        try:
            tree = self.get_tree()
            if tree:
                return tree.get_children("")
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to get tree children")
        return ()

    def refresh_labels(self) -> None:
        """Refresh all label texts after language change."""
        try:
            if "label_results" in self.widgets:
                widget = self.widgets["label_results"]
                widget.configure(
                    text=_("Galaxy results: {count}").format(count=self.result_count)
                    if self.active_target == "galaxies"
                    else _("Results: {count}").format(count=self.result_count)
                )
            self.update_data_refreshed(self.data_downloaded_at)

            # Action buttons
            if "button_pdf" in self.widgets:
                self.widgets["button_pdf"].configure(text=_("PDF"))
            if "button_txt" in self.widgets:
                self.widgets["button_txt"].configure(text=_("TXT"))
            if "button_visibility_chart" in self.widgets:
                self.widgets["button_visibility_chart"].configure(
                    text=_("Visibility chart")
                )
            if "checkbutton_with_skychart" in self.widgets:
                self.widgets["checkbutton_with_skychart"].configure(
                    text=_("With SkyChart")
                )
            if "button_refresh" in self.widgets:
                widget = self.widgets["button_refresh"]
                widget.configure(
                    text=(
                        _("Search Galaxies")
                        if self.active_target == "galaxies"
                        else _("Refresh Search")
                    )
                )
            if "checkbutton_force_download" in self.widgets:
                widget = self.widgets["checkbutton_force_download"]
                widget.configure(text=_("Force download"))
            if "button_exit" in self.widgets:
                self.widgets["button_exit"].configure(text=_("Exit"))

            self._configure_columns()

        except (AttributeError, tk.TclError, TypeError, KeyError):
            log_exception(logger, "Failed to refresh results panel labels")

    def update_idletasks(self) -> None:
        """Update widget idletasks."""
        try:
            for widget in self.widgets.values():
                if hasattr(widget, "update_idletasks"):
                    widget.update_idletasks()
        except (AttributeError, TypeError):
            log_exception(logger, "Failed to update results panel idletasks")
