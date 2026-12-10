"""Toolbar Manager

This module manages toolbar UI components for the supernova application.
Follows SOLID principles by isolating toolbar creation, event handling, and state management.
"""

import tkinter as tk
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

import customtkinter as ctk

from app.config.ui_constants import UI_CONSTANTS
from app.i18n import _
from app.utils.logger import get_logger, log_exception

logger = get_logger(__name__)


@dataclass
class ToolbarCallbacks:
    """Callbacks for toolbar interactions."""

    on_find_stars: Callable[[], None]
    on_ignore_selected: Callable[[], None]
    on_edit_old: Callable[[], None]
    on_dark_mode_toggle: Callable[[], None]
    on_configuration: Callable[[], None] = lambda: None
    on_open_dss_image: Callable[[], None] = lambda: None


class ToolbarManager:
    """Manages toolbar UI components and their interactions.

    This class is responsible for:
    - Creating the toolbar with selected-target and application action buttons
    - Managing button states (enable/disable)
    - Coordinating with callbacks for business logic

    Follows Single Responsibility Principle by focusing only on toolbar UI management.
    """

    def __init__(
        self,
        parent: Any,
        callbacks: ToolbarCallbacks,
        dark_mode: Optional[tk.BooleanVar] = None,
        grid_column: int = 3,
        grid_row: int = 11,
        columnspan: int = 2,
        vertical: bool = False,
        include_settings: bool = True,
    ):
        """Initialize the toolbar manager.

        Args:
            parent: Parent widget to contain the toolbar
            callbacks: ToolbarCallbacks object with event handlers
            dark_mode: Optional BooleanVar for dark mode state
            grid_column: Column position for toolbar placement (default: 3)
            grid_row: Row position for toolbar placement (default: 11)
            columnspan: Number of columns to span (default: 2)
        """
        self.parent = parent
        self.callbacks = callbacks
        self.dark_mode = dark_mode
        self.grid_column = grid_column
        self.grid_row = grid_row
        self.columnspan = columnspan
        self.vertical = vertical
        self.include_settings = include_settings

        # Widget references
        self.widgets: Dict[str, Any] = {}
        self.toolbar_frame: Optional[ctk.CTkFrame] = None

    def build(self) -> None:
        """Build the toolbar with all its components."""
        try:
            # Create toolbar frame
            self.toolbar_frame = ctk.CTkFrame(self.parent, fg_color="transparent")
            self.toolbar_frame.grid(
                column=self.grid_column,
                row=self.grid_row,
                columnspan=self.columnspan,
                padx=5,
                pady=5,
                sticky="ew",
            )

            # Configure grid weights
            try:
                self.toolbar_frame.grid_columnconfigure(0, weight=1)
            except (AttributeError, tk.TclError):
                log_exception(logger, "Failed to configure toolbar grid column")

            # Build toolbar buttons
            self._build_find_stars_button()
            self._build_open_dss_image_button()
            self._build_ignore_selected_button()
            self._build_edit_old_button()
            if self.include_settings:
                self._build_configuration_button()
                self._build_dark_mode_toggle()

        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build toolbar")

    def _build_find_stars_button(self) -> None:
        """Build the Find Stars button."""
        try:
            button = ctk.CTkButton(
                self.toolbar_frame,
                text=_("Find stars"),
                command=self.callbacks.on_find_stars,
                state=tk.DISABLED,
                corner_radius=14,
            )
            self._grid_action_button(button, "find")
            self.widgets["button_find_stars"] = button
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build Find Stars button")

    def _build_open_dss_image_button(self) -> None:
        """Build the Open DSS Image button."""
        try:
            button = ctk.CTkButton(
                self.toolbar_frame,
                text=_("Open DSS image"),
                command=self.callbacks.on_open_dss_image,
                state=tk.DISABLED,
                corner_radius=14,
            )
            self._grid_action_button(button, "dss")
            self.widgets["button_open_dss_image"] = button
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build Open DSS Image button")

    def _build_ignore_selected_button(self) -> None:
        """Build the Ignore Selected SN button."""
        try:
            button = ctk.CTkButton(
                self.toolbar_frame,
                text=_("Ignore selected SN"),
                command=self.callbacks.on_ignore_selected,
                corner_radius=14,
            )
            self._grid_action_button(button, "ignore")
            self.widgets["button_ignore_selected"] = button
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build Ignore Selected SN button")

    def _build_edit_old_button(self) -> None:
        """Build the Edit Ignored SN button."""
        try:
            button = ctk.CTkButton(
                self.toolbar_frame,
                text=_("Edit Ignored SN"),
                command=self.callbacks.on_edit_old,
                corner_radius=14,
            )
            self._grid_action_button(button, "edit")
            self.widgets["button_edit_old"] = button
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build Edit Ignored SN button")

    def _build_dark_mode_toggle(self) -> None:
        """Build the Dark Mode toggle."""
        try:
            if self.dark_mode is not None:
                toggle = ctk.CTkCheckBox(
                    self.toolbar_frame,
                    text=_("Dark mode"),
                    variable=self.dark_mode,
                    command=self.callbacks.on_dark_mode_toggle,
                )
                toggle.grid(column=4, row=0, sticky=tk.E, padx=UI_CONSTANTS.BUTTON_PADX)
                self.widgets["toggle_dark_mode"] = toggle
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build Dark Mode toggle")

    def _build_configuration_button(self) -> None:
        """Build the Configuration button."""
        try:
            button = ctk.CTkButton(
                self.toolbar_frame,
                text=_("Configuration"),
                command=self.callbacks.on_configuration,
            )
            button.grid(column=3, row=0, sticky=tk.W, padx=UI_CONSTANTS.BUTTON_PADX)
            self.widgets["button_configuration"] = button
        except (AttributeError, tk.TclError, TypeError):
            log_exception(logger, "Failed to build Configuration button")

    def _grid_action_button(self, button: ctk.CTkButton, action: str) -> None:
        """Place an action in a horizontal toolbar or a compact vertical stack."""
        if self.vertical:
            row = {"find": 0, "dss": 1, "ignore": 2, "edit": 3}[action]
            button.grid(column=0, row=row, sticky="ew", padx=UI_CONSTANTS.BUTTON_PADX, pady=3)
            return

        column = {"find": 0, "dss": 1, "ignore": 2, "edit": 3}[action]
        button.grid(column=column, row=0, sticky=tk.W, padx=UI_CONSTANTS.BUTTON_PADX)

    def get_widget(self, name: str) -> Optional[tk.Widget]:
        """Get a specific toolbar widget by name.

        Args:
            name: Widget identifier (e.g., 'button_find_stars', 'toggle_dark_mode')

        Returns:
            The widget if found, None otherwise
        """
        return self.widgets.get(name)

    def get_all_widgets(self) -> Dict[str, tk.Widget]:
        """Get all toolbar widgets.

        Returns:
            Dictionary mapping widget names to widget instances
        """
        return self.widgets.copy()

    def set_find_stars_state(self, state: str) -> None:
        """Set the state of the Find Stars button.

        Args:
            state: Button state (tk.NORMAL, tk.DISABLED, etc.)
        """
        button = self.widgets.get("button_find_stars")
        if button:
            try:
                button.configure(state=state)
            except (AttributeError, tk.TclError):
                log_exception(logger, "Failed to set Find Stars button state")

    def set_open_dss_image_state(self, state: str) -> None:
        """Set the state of the Open DSS image button."""
        button = self.widgets.get("button_open_dss_image")
        if button:
            try:
                button.configure(state=state)
            except (AttributeError, tk.TclError):
                log_exception(logger, "Failed to set Open DSS Image button state")

    def set_ignore_selected_state(self, state: str) -> None:
        """Set the state of the Ignore Selected SN button.

        Args:
            state: Button state (tk.NORMAL, tk.DISABLED, etc.)
        """
        button = self.widgets.get("button_ignore_selected")
        if button:
            try:
                button.configure(state=state)
            except (AttributeError, tk.TclError):
                log_exception(logger, "Failed to set Ignore Selected SN button state")

    def set_edit_old_state(self, state: str) -> None:
        """Set the state of the Edit Ignored SN button.

        Args:
            state: Button state (tk.NORMAL, tk.DISABLED, etc.)
        """
        button = self.widgets.get("button_edit_old")
        if button:
            try:
                button.configure(state=state)
            except (AttributeError, tk.TclError):
                log_exception(logger, "Failed to set Edit Ignored SN button state")

    def set_all_buttons_state(self, state: str) -> None:
        """Set the state of all toolbar buttons.

        Args:
            state: Button state to apply to all buttons
        """
        for name, widget in self.widgets.items():
            if name.startswith("button_") and isinstance(widget, ctk.CTkButton):
                try:
                    widget.configure(state=state)
                except (AttributeError, tk.TclError):
                    log_exception(logger, f"Failed to set toolbar widget state: {name}")

    def refresh_labels(self) -> None:
        """Refresh all button labels with current translations."""
        try:
            # Update Find Stars button
            button = self.widgets.get("button_find_stars")
            if button:
                button.configure(text=_("Find stars"))

            button = self.widgets.get("button_open_dss_image")
            if button:
                button.configure(text=_("Open DSS image"))

            # Update Ignore Selected SN button
            button = self.widgets.get("button_ignore_selected")
            if button:
                button.configure(text=_("Ignore selected SN"))

            # Update Edit Ignored SN button
            button = self.widgets.get("button_edit_old")
            if button:
                button.configure(text=_("Edit Ignored SN"))

            button = self.widgets.get("button_configuration")
            if button:
                button.configure(text=_("Configuration"))

            # Update Dark Mode toggle
            toggle = self.widgets.get("toggle_dark_mode")
            if toggle:
                toggle.configure(text=_("Dark mode"))

        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to refresh toolbar labels")

    def destroy(self) -> None:
        """Destroy the toolbar and clean up resources."""
        try:
            if self.toolbar_frame:
                self.toolbar_frame.destroy()
                self.toolbar_frame = None
            self.widgets.clear()
        except (AttributeError, tk.TclError):
            log_exception(logger, "Failed to destroy toolbar")
