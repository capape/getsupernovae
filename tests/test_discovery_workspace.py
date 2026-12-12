"""Tests for the shared discovery workspace shell."""

from io import BytesIO
import tkinter as tk
from types import SimpleNamespace
from unittest.mock import Mock, patch

import customtkinter as ctk
from PIL import Image

from app.ui.discovery_workspace import DiscoveryWorkspaceManager


def build_workspace(
    root,
    get_visibility_chart=None,
    on_target_change=None,
    on_open_dss_image=None,
    on_create_sky_chart=None,
):
    workspace = DiscoveryWorkspaceManager(
        parent=root,
        dark_mode=tk.BooleanVar(master=root, value=True),
        on_dark_mode_toggle=Mock(),
        on_configuration=Mock(),
        get_visibility_chart=get_visibility_chart,
        on_target_change=on_target_change,
        on_open_dss_image=on_open_dss_image,
        on_create_sky_chart=on_create_sky_chart,
    )
    workspace.build()
    return workspace


def test_workspace_exposes_switchable_supernova_and_galaxy_modes():
    root = ctk.CTk()
    try:
        on_target_change = Mock()
        workspace = build_workspace(root, on_target_change=on_target_change)
        assert workspace.widgets["target_supernovae"].cget("text") == "Supernovae"
        assert workspace.widgets["target_galaxies"].cget("text") == "Galaxies"
        assert workspace.widgets["target_galaxies"].cget("state") == "normal"

        workspace.select_target("galaxies")

        assert workspace.active_target == "galaxies"
        on_target_change.assert_called_once_with("galaxies")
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
        assert workspace.inspector_frame.cget("width") == 600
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


def test_sky_chart_action_is_available_for_selected_supernova_only():
    root = ctk.CTk()
    try:
        create_sky_chart = Mock()
        workspace = build_workspace(root, on_create_sky_chart=create_sky_chart)
        button = workspace.widgets["button_generate_sky_chart"]
        assert button.cget("state") == "disabled"
        assert button.winfo_manager() == ""

        supernova = SimpleNamespace(name="SN 2026abc", coordinates=object())
        workspace.show_selected_supernova(supernova)

        assert button.cget("state") == "normal"
        assert button.winfo_manager() == "grid"
        button.invoke()
        create_sky_chart.assert_called_once_with(supernova)

        workspace.show_selected_galaxy(SimpleNamespace(name="M 31"))

        assert button.cget("state") == "disabled"
        assert button.winfo_manager() == ""
        assert workspace.widgets["button_dss_image"].winfo_manager() == "grid"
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
        Image.new("RGB", (900, 525), color="white").save(image_buffer, format="PNG")
        chart_renderer = Mock(return_value=image_buffer.getvalue())
        with patch(
            "app.ui.discovery_workspace.ctk.CTkImage",
            wraps=ctk.CTkImage,
        ) as image:
            workspace = build_workspace(root, get_visibility_chart=chart_renderer)

            supernova = SimpleNamespace(name="SN 2026abc")
            workspace.show_selected_supernova(supernova)

            chart_renderer.assert_called_once_with(supernova)
            assert workspace.visibility_photo is not None
            assert workspace.widgets["visibility_chart"].cget("text") == ""
            assert image.call_args.kwargs["light_image"].size == (640, 480)
            assert image.call_args.kwargs["size"] == (568, 426)

            galaxy = SimpleNamespace(name="M 31", alternative_names=[])
            workspace.show_selected_galaxy(galaxy)

            chart_renderer.assert_called_with(galaxy)
            assert image.call_count == 2
            assert image.call_args.kwargs["light_image"].size == (640, 480)
            assert image.call_args.kwargs["size"] == (568, 426)

            workspace.show_selected_supernova()

            assert workspace.visibility_photo is None
            assert workspace.widgets["visibility_chart"].cget("text") == (
                "Select a result to see its visibility graph."
            )
            workspace.widgets["visibility_chart"].configure(text="Updated after clearing")
            assert workspace.widgets["visibility_chart"].cget("text") == (
                "Updated after clearing"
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


def test_inspector_shows_selected_galaxy_metadata():
    root = ctk.CTk()
    try:
        workspace = build_workspace(root)
        galaxy = SimpleNamespace(
            name="M 31",
            alternative_names=["NGC 224", "UGC 454"],
            magnitude=3.4,
            major_axis_arcmin=199.5,
            minor_axis_arcmin=70.8,
            morphology="Spiral",
            hubble_type="SA(s)b",
            constellation="Andromeda",
            altitude=52.5,
            distance_mpc=0.761,
            distance_source="catalog",
        )

        workspace.show_selected_galaxy(galaxy)

        assert workspace.widgets["selected_name"].cget("text") == "M 31"
        summary = workspace.widgets["selected_summary"].cget("text")
        assert "Alternative names: NGC 224, UGC 454" in summary
        assert "Magnitude (V): 3.4" in summary
        assert "0.76 Mpc (2.48 million light-years; Catalog measurement)" in summary
        assert "199.5′ × 70.8′" in summary
        assert "Morphology: Spiral" in summary
        assert "Hubble type: SA(s)b" in summary
        assert "Constellation: Andromeda" in summary
        assert "52.5°" in summary
    finally:
        root.destroy()


def test_galaxy_inspector_opens_dss_image_for_selected_coordinates():
    root = ctk.CTk()
    try:
        open_image = Mock()
        workspace = build_workspace(root, on_open_dss_image=open_image)
        galaxy = SimpleNamespace(
            name="M 31",
            coordinates=SimpleNamespace(ra="ra", dec="dec"),
            alternative_names=[],
        )

        workspace.show_selected_galaxy(galaxy)

        button = workspace.widgets["button_dss_image"]
        assert button.cget("state") == "normal"
        button.invoke()
        open_image.assert_called_once_with(galaxy)

        workspace.show_selected_supernova(SimpleNamespace(name="SN 2026abc"))
        assert button.cget("state") == "disabled"
    finally:
        root.destroy()
