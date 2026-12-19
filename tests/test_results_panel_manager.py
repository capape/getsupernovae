"""Tests for ResultsPanelManager

Tests the results panel UI manager functionality, including widget creation,
tree operations, and callback integration.
"""

import os
import sys
from types import SimpleNamespace

# Ensure the parent directory is in the path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk
import unittest
from datetime import datetime, timezone
from tkinter import ttk
from unittest.mock import Mock, call, patch

from astropy.time import Time
import customtkinter as ctk

from app.coordinators.results_tree_coordinator import ResultsTreeCoordinator
from app.ui.results_panel_manager import ResultsPanelCallbacks, ResultsPanelManager


class TestResultsPanelManager(unittest.TestCase):
    """Test suite for ResultsPanelManager."""

    def setUp(self):
        """Set up test fixtures."""
        # Create root window for tests
        self.root = tk.Tk()

        # Create mock callbacks
        self.callbacks = ResultsPanelCallbacks(
            on_sort_column=Mock(),
            on_double_click=Mock(),
            on_motion=Mock(),
            on_leave=Mock(),
            on_selection_change=Mock(),
            on_pdf=Mock(),
            on_txt=Mock(),
            on_refresh=Mock(),
            on_exit=Mock(),
            on_visibility_chart=Mock(),
        )

        # Create dark mode variable
        self.dark_mode = tk.BooleanVar(value=False)

    def tearDown(self):
        """Clean up after tests."""
        try:
            self.root.destroy()
        except Exception:
            pass

    def test_initialization(self):
        """Test ResultsPanelManager initialization."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        self.assertIsNotNone(manager)
        self.assertEqual(manager.parent, self.root)
        self.assertEqual(manager.callbacks, self.callbacks)
        self.assertEqual(manager.dark_mode, self.dark_mode)
        self.assertEqual(manager.widgets, {})
        self.assertEqual(manager.supernova_data, {})
        self.assertIsNone(manager.tooltip_window)
        self.assertIsNone(manager.tooltip_item)
        self.assertIsNone(manager.sort_column)
        self.assertFalse(manager.sort_reverse)

    def test_build_creates_all_components(self):
        """Test that build() creates all expected components."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        # Check that all expected widgets were created
        expected_widgets = [
            "label_results",
            "label_data_refreshed",
            "results_frame",
            "results_tree",
            "scrollbar_vertical",
            "scrollbar_horizontal",
            "button_pdf",
            "checkbutton_with_skychart",
            "button_txt",
            "button_visibility_chart",
            "button_refresh",
            "checkbutton_force_download",
            "button_exit",
            "progress_bar",
        ]

        for widget_name in expected_widgets:
            self.assertIn(widget_name, manager.widgets, f"Missing widget: {widget_name}")

    def test_results_label_created(self):
        """Test that results label is created."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        self.assertIn("label_results", manager.widgets)
        label = manager.widgets["label_results"]
        self.assertIsInstance(label, ctk.CTkLabel)

    def test_result_count_and_filter_summary_update(self):
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )
        manager.build()

        manager.update_result_count(12)
        refreshed_at = datetime(2026, 12, 18, 8, 30, tzinfo=timezone.utc)
        manager.update_data_refreshed(refreshed_at)
        manager.update_filter_summary("Magnitude ≤ 17 · Previous 21 days")

        self.assertEqual(manager.widgets["label_results"].cget("text"), "Results: 12")
        date = refreshed_at.astimezone().strftime("%Y-%m-%d %H:%M")
        self.assertEqual(
            manager.widgets["label_data_refreshed"].cget("text"),
            f"Data refreshed on {date}. Check force download to get last updates",
        )
        self.assertEqual(
            manager.widgets["label_filter_summary"].cget("text"),
            "Magnitude ≤ 17 · Previous 21 days",
        )
        header_rows = {
            manager.widgets[key].grid_info()["row"]
            for key in ("label_results", "label_filter_summary")
        }
        self.assertEqual(header_rows, {0})
        self.assertEqual(
            manager.widgets["label_results"].master,
            manager.widgets["label_filter_summary"].master,
        )
        self.assertEqual(
            manager.widgets["label_data_refreshed"].grid_info()["row"],
            manager.widgets["checkbutton_force_download"].grid_info()["row"],
        )
        self.assertEqual(
            manager.widgets["label_data_refreshed"].master,
            manager.widgets["checkbutton_force_download"].master,
        )

    def test_results_tree_created_with_columns(self):
        """Test that results tree is created with all columns."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        tree = manager.get_tree()
        self.assertIsNotNone(tree)
        self.assertIsInstance(tree, ttk.Treeview)

        # Check columns
        columns = tree["columns"]
        expected_columns = (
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
        self.assertEqual(columns, expected_columns)

    def test_target_switch_reconfigures_galaxy_columns_and_actions(self):
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )
        manager.build()
        supernova_columns = manager.get_tree()["columns"]

        manager.set_target("galaxies")

        self.assertEqual(
            manager.get_tree()["columns"],
            (
                "name",
                "alternative_names",
                "magnitude",
                "distance",
                "size",
                "morphology",
                "hubble",
                "constellation",
                "altitude",
                "transit",
            ),
        )
        self.assertEqual(manager.widgets["button_refresh"].cget("text"), "Search Galaxies")
        self.assertEqual(manager.widgets["button_pdf"].winfo_manager(), "")
        self.assertEqual(manager.widgets["checkbutton_with_skychart"].winfo_manager(), "")
        self.assertEqual(manager.widgets["checkbutton_force_download"].winfo_manager(), "")

        manager.set_target("supernovae")

        self.assertEqual(manager.get_tree()["columns"], supernova_columns)
        self.assertEqual(manager.widgets["button_refresh"].cget("text"), "Refresh Search")
        self.assertEqual(manager.widgets["button_pdf"].winfo_manager(), "grid")
        self.assertEqual(manager.widgets["checkbutton_with_skychart"].winfo_manager(), "grid")

    def test_galaxy_results_sort_by_name_constellation_altitude_and_transit(self):
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )
        manager.build()
        manager.set_target("galaxies")
        tree = manager.get_tree()
        assert tree is not None
        galaxies = {
            "zeta": SimpleNamespace(
                name="Zeta",
                constellation="Andromeda",
                altitude=20.0,
                transit_time=Time("2026-12-09 22:00:00"),
                magnitude=10.0,
            ),
            "alpha": SimpleNamespace(
                name="Alpha",
                constellation="Pisces",
                altitude=50.0,
                transit_time=Time("2026-12-09 20:00:00"),
                magnitude=10.0,
            ),
        }
        tree.insert(
            "",
            "end",
            iid="zeta",
            values=(
                "Zeta",
                "",
                "10.0",
                "",
                "",
                "",
                "",
                "Andromeda",
                "20.0",
                "22:00",
            ),
        )
        tree.insert(
            "",
            "end",
            iid="alpha",
            values=(
                "Alpha",
                "",
                "10.0",
                "",
                "",
                "",
                "",
                "Pisces",
                "50.0",
                "20:00",
            ),
        )
        manager.supernova_data.update(galaxies)
        coordinator = ResultsTreeCoordinator(
            tree,
            manager.supernova_data,
            get_dark_mode=lambda: False,
            on_enable_button=Mock(),
            on_disable_button=Mock(),
            on_show_error=Mock(),
        )

        coordinator.sort_column("name")
        self.assertEqual(tree.get_children(), ("alpha", "zeta"))
        coordinator.sort_column("constellation")
        self.assertEqual(tree.get_children(), ("zeta", "alpha"))
        coordinator.sort_column("altitude", is_numeric=True)
        self.assertEqual(tree.get_children(), ("zeta", "alpha"))
        coordinator.sort_column("transit")
        self.assertEqual(tree.get_children(), ("alpha", "zeta"))

    def test_scrollbars_created(self):
        """Test that scrollbars are created and configured."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        self.assertIn("scrollbar_vertical", manager.widgets)
        self.assertIn("scrollbar_horizontal", manager.widgets)

    def test_action_buttons_created(self):
        """Test that all action buttons are created."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        # Check action buttons
        self.assertIn("button_pdf", manager.widgets)
        self.assertIn("button_txt", manager.widgets)
        self.assertIn("button_refresh", manager.widgets)
        self.assertIn("checkbutton_force_download", manager.widgets)
        self.assertIn("button_exit", manager.widgets)
        self.assertFalse(manager.force_download_var.get())

    def test_progress_bar_created(self):
        """Test that progress bar is created."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        self.assertIn("progress_bar", manager.widgets)
        progress = manager.widgets["progress_bar"]
        self.assertIsInstance(progress, ctk.CTkProgressBar)

    def test_pdf_button_calls_callback(self):
        """Test that PDF button triggers the callback."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        button = manager.widgets["button_pdf"]
        button.invoke()

        self.callbacks.on_pdf.assert_called_once()

    def test_pdf_button_passes_default_and_selected_skychart_option(self):
        on_pdf_with_skychart = Mock()
        self.callbacks.on_pdf_with_skychart = on_pdf_with_skychart
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )
        manager.build()

        self.assertFalse(manager.with_skychart_var.get())
        self.assertEqual(
            manager.widgets["checkbutton_with_skychart"].cget("text"),
            "With SkyChart",
        )
        manager.widgets["button_pdf"].invoke()
        manager.with_skychart_var.set(True)
        manager.widgets["button_pdf"].invoke()

        self.assertEqual(
            on_pdf_with_skychart.call_args_list,
            [call(False), call(True)],
        )
        self.callbacks.on_pdf.assert_not_called()

    def test_txt_button_calls_callback(self):
        """Test that TXT button triggers the callback."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        button = manager.widgets["button_txt"]
        button.invoke()

        self.callbacks.on_txt.assert_called_once()

    def test_visibility_chart_button_calls_callback(self):
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()
        manager.widgets["button_visibility_chart"].invoke()

        self.callbacks.on_visibility_chart.assert_called_once()

    def test_refresh_button_calls_callback(self):
        """Test that refresh button triggers the callback."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        button = manager.widgets["button_refresh"]
        button.invoke()

        self.callbacks.on_refresh.assert_called_once()

    def test_force_download_checkbox_toggles(self):
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()
        checkbox = manager.widgets["checkbutton_force_download"]

        checkbox.toggle()

        self.assertTrue(manager.force_download_var.get())

    def test_exit_button_calls_callback(self):
        """Test that exit button triggers the callback."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        button = manager.widgets["button_exit"]
        button.invoke()

        self.callbacks.on_exit.assert_called_once()

    def test_get_tree_returns_treeview(self):
        """Test that get_tree returns the treeview widget."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()
        tree = manager.get_tree()

        self.assertIsNotNone(tree)
        self.assertIsInstance(tree, ttk.Treeview)

    def test_clear_tree_removes_all_items(self):
        """Test that clear_tree removes all items from tree."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()
        tree = manager.get_tree()

        # Add some items
        tree.insert("", "end", values=("SN2024A", "Ia", "15.0"))
        tree.insert("", "end", values=("SN2024B", "II", "16.0"))

        # Add to supernova_data
        manager.supernova_data["item1"] = Mock()
        manager.supernova_data["item2"] = Mock()

        # Clear
        manager.clear_tree()

        # Verify cleared
        self.assertEqual(len(tree.get_children()), 0)
        self.assertEqual(len(manager.supernova_data), 0)

    def test_add_tree_item_adds_item(self):
        """Test that add_tree_item adds an item to the tree."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        values = (
            "SN2024A",
            "Ia",
            "15.0",
            "2024-01-01",
            "22:00",
            "NGC1234",
            "Leo",
            "10:20:30",
            "+12:34:56",
            "R",
            "T",
        )
        item_id = manager.add_tree_item(values, tags=("evenrow",))

        self.assertIsNotNone(item_id)

        tree = manager.get_tree()
        children = tree.get_children()
        self.assertEqual(len(children), 1)
        self.assertEqual(children[0], item_id)

    def test_set_button_state_enables_button(self):
        """Test that set_button_state can enable a button."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        # PDF button is normal by default, let's disable then enable it
        button = manager.widgets["button_pdf"]
        manager.set_button_state("button_pdf", "disabled")
        self.assertEqual(button.cget("state"), "disabled")

        # Enable it
        manager.set_button_state("button_pdf", "normal")
        self.assertEqual(button.cget("state"), "normal")

    def test_set_button_state_disables_button(self):
        """Test that set_button_state can disable a button."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        # PDF button is normal by default
        button = manager.widgets["button_pdf"]
        self.assertEqual(button.cget("state"), "normal")

        # Disable it
        manager.set_button_state("button_pdf", "disabled")
        self.assertEqual(button.cget("state"), "disabled")

    def test_start_progress_bar(self):
        """Test that start_progress_bar shows and starts animation."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        # Progress bar should not be visible initially
        progress = manager.widgets["progress_bar"]
        grid_info = progress.grid_info()
        self.assertEqual(grid_info, {})  # Not gridded

        # Start it
        manager.start_progress_bar()

        # Should now be gridded
        grid_info = progress.grid_info()
        self.assertNotEqual(grid_info, {})

    def test_stop_progress_bar(self):
        """Test that stop_progress_bar stops and hides animation."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        # Start progress bar first
        manager.start_progress_bar()
        progress = manager.widgets["progress_bar"]

        # Verify it's visible
        grid_info = progress.grid_info()
        self.assertNotEqual(grid_info, {})

        # Stop it
        manager.stop_progress_bar()

        # Should be hidden now
        grid_info = progress.grid_info()
        self.assertEqual(grid_info, {})

    def test_get_selection_returns_selected_items(self):
        """Test that get_selection returns selected items."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()
        tree = manager.get_tree()

        # Add items
        item1 = tree.insert("", "end", values=("SN2024A",))
        item2 = tree.insert("", "end", values=("SN2024B",))

        # Select first item
        tree.selection_set(item1)

        selection = manager.get_selection()
        self.assertEqual(len(selection), 1)
        self.assertEqual(selection[0], item1)

    def test_get_tree_children_returns_all_items(self):
        """Test that get_tree_children returns all items."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()
        tree = manager.get_tree()

        # Add items
        item1 = tree.insert("", "end", values=("SN2024A",))
        item2 = tree.insert("", "end", values=("SN2024B",))
        item3 = tree.insert("", "end", values=("SN2024C",))

        children = manager.get_tree_children()
        self.assertEqual(len(children), 3)
        self.assertIn(item1, children)
        self.assertIn(item2, children)
        self.assertIn(item3, children)

    def test_refresh_labels_updates_text(self):
        """Test that refresh_labels updates all label texts."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        # Mock the translation function
        with patch("app.ui.results_panel_manager._") as mock_translate:
            mock_translate.side_effect = lambda x: f"TRANSLATED: {x}"

            manager.refresh_labels()

            # Verify at least one label was updated
            label = manager.widgets["label_results"]
            text = label.cget("text")
            self.assertIn("TRANSLATED:", text)
            self.assertEqual(
                manager.widgets["checkbutton_with_skychart"].cget("text"),
                "TRANSLATED: With SkyChart",
            )

    def test_update_idletasks_calls_update(self):
        """Test that update_idletasks updates widgets."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        # Should not raise exception
        manager.update_idletasks()

    def test_handles_missing_widgets_gracefully(self):
        """Test that methods handle missing widgets gracefully."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        # Don't build, so widgets don't exist
        # These should not raise exceptions
        manager.clear_tree()
        manager.add_tree_item(("test",))
        manager.set_button_state("button_pdf", "normal")
        manager.start_progress_bar()
        manager.stop_progress_bar()
        selection = manager.get_selection()
        self.assertEqual(selection, [])
        children = manager.get_tree_children()
        self.assertEqual(children, ())
        manager.refresh_labels()
        manager.update_idletasks()

    def test_tree_event_bindings(self):
        """Test that tree events are bound to callbacks."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()
        tree = manager.get_tree()

        # Verify bindings exist
        bindings = tree.bind()
        self.assertIn("<Double-Button-1>", bindings)
        self.assertIn("<Motion>", bindings)
        self.assertIn("<Leave>", bindings)
        self.assertIn("<<TreeviewSelect>>", bindings)

    def test_supernova_data_storage(self):
        """Test that supernova data can be stored and retrieved."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        manager.build()

        # Store some data
        mock_sn = Mock()
        manager.supernova_data["test_id"] = mock_sn

        # Retrieve it
        self.assertIn("test_id", manager.supernova_data)
        self.assertEqual(manager.supernova_data["test_id"], mock_sn)

    def test_sort_state_initialization(self):
        """Test that sort state is properly initialized."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        self.assertIsNone(manager.sort_column)
        self.assertFalse(manager.sort_reverse)

    def test_tooltip_state_initialization(self):
        """Test that tooltip state is properly initialized."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        self.assertIsNone(manager.tooltip_window)
        self.assertIsNone(manager.tooltip_item)

    def test_get_tree_returns_none_when_not_built(self):
        """Test that get_tree returns None when not built."""
        manager = ResultsPanelManager(
            parent=self.root, callbacks=self.callbacks, dark_mode=self.dark_mode
        )

        tree = manager.get_tree()
        self.assertIsNone(tree)


if __name__ == "__main__":
    unittest.main()
