"""Tests for the shared discovery workspace shell."""

from io import BytesIO
import tkinter as tk
from types import SimpleNamespace
from unittest.mock import Mock

import customtkinter as ctk
from PIL import Image

from app.ui.discovery_workspace import DiscoveryWorkspaceManager


def build_workspace(root, get_visibility_chart=None):
    workspace = DiscoveryWorkspaceManager(
        parent=root,
        dark_mode=tk.BooleanVar(master=root, value=True),
        on_dark_mode_toggle=Mock(),
        on_configuration=Mock(),
        get_visibility_chart=get_visibility_chart,
    )
    workspace.build()
    return workspace


def test_workspace_exposes_supernova_mode_and_planned_galaxy_mode():
    root = ctk.CTk()
    try:
        workspace = build_workspace(root)
        assert workspace.widgets["target_supernovae"].cget("text") == "Supernovae"
        assert workspace.widgets["target_galaxies"].cget("text") == "Galaxies · planned"
        assert workspace.widgets["target_galaxies"].cget("state") == "disabled"
    finally:
        root.destroy()


def test_filter_panel_can_collapse_and_restore():
    root = ctk.CTk()
    try:
        workspace = build_workspace(root)

        workspace.toggle_filter_panel()
        assert workspace.filter_frame.grid_info() == {}
        assert workspace.widgets["button_toggle_filters"].cget("text") == "Show filters"

        workspace.toggle_filter_panel()
        assert workspace.filter_frame.grid_info()
        assert workspace.widgets["button_toggle_filters"].cget("text") == "Hide filters"
    finally:
        root.destroy()


def test_compact_layout_switches_between_results_and_inspector():
    root = ctk.CTk()
    try:
        workspace = build_workspace(root)
        workspace._set_compact_mode(True)

        assert workspace.widgets["button_toggle_details"].winfo_manager() == "grid"
        assert workspace.inspector_frame.grid_info() == {}
        assert workspace.results_frame.grid_info()["columnspan"] == 2

        workspace.toggle_compact_view()
        assert workspace.results_frame.grid_info() == {}
        assert workspace.inspector_frame.grid_info()["columnspan"] == 2

        workspace.toggle_compact_view()
        assert workspace.results_frame.grid_info()["columnspan"] == 2
        assert workspace.inspector_frame.grid_info() == {}

        workspace._set_compact_mode(False)
        assert workspace.inspector_frame.grid_info()["column"] == 2
        assert workspace.results_frame.grid_info()["columnspan"] == 1
    finally:
        root.destroy()


def test_inspector_shows_selected_supernova_and_visibility():
    root = ctk.CTk()
    try:
        workspace = build_workspace(root)
        supernova = SimpleNamespace(
            name="SN 2026abc",
            type="Ia",
            mag=14.8,
            host="NGC 1234",
            constellation="Andromeda",
            coordinates=None,
            visibility=SimpleNamespace(visible=True, max_alt=52.5),
        )

        workspace.show_selected_supernova(supernova)

        assert workspace.widgets["selected_name"].cget("text") == "SN 2026abc"
        summary = workspace.widgets["selected_summary"].cget("text")
        assert "Type: Ia" in summary
        assert "Magnitude: 14.8" in summary
        visibility = workspace.widgets["selected_visibility"].cget("text")
        assert "Visible during this observation" in visibility
        assert "52.5°" in visibility
    finally:
        root.destroy()


def test_inspector_clears_when_no_object_is_selected():
    root = ctk.CTk()
    try:
        workspace = build_workspace(root)
        workspace.show_selected_supernova(SimpleNamespace(name="SN 2026abc"))

        workspace.show_selected_supernova()

        assert workspace.widgets["selected_name"].cget("text") == (
            "Select a result to see its details."
        )
        assert workspace.widgets["selected_summary"].cget("text") == ""
    finally:
        root.destroy()


def test_inspector_renders_and_retains_visibility_graph():
    root = ctk.CTk()
    try:
        image_buffer = BytesIO()
        Image.new("RGB", (320, 180), color="white").save(image_buffer, format="PNG")
        chart_renderer = Mock(return_value=image_buffer.getvalue())
        workspace = build_workspace(root, get_visibility_chart=chart_renderer)

        supernova = SimpleNamespace(name="SN 2026abc")
        workspace.show_selected_supernova(supernova)

        chart_renderer.assert_called_once_with(supernova)
        assert workspace.visibility_photo is not None
        assert workspace.widgets["visibility_chart"].cget("text") == ""

        workspace.show_selected_supernova()

        assert workspace.visibility_photo is None
        assert workspace.widgets["visibility_chart"].cget("text") == (
            "Select a result to see its visibility graph."
        )
    finally:
        root.destroy()


def test_inspector_shows_unavailable_message_when_chart_has_no_data():
    root = ctk.CTk()
    try:
        workspace = build_workspace(root, get_visibility_chart=Mock(return_value=None))

        workspace.show_selected_supernova(SimpleNamespace(name="SN 2026abc"))

        assert workspace.visibility_photo is None
        assert workspace.widgets["visibility_chart"].cget("text") == (
            "Visibility graph is unavailable for this result."
        )
    finally:
        root.destroy()
