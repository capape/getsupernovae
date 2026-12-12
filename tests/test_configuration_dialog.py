"""Tests for the tabbed application configuration dialog."""

import os
import sys
import tkinter as tk
import unittest
from unittest.mock import patch

import customtkinter as ctk

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config.snconfig import DEFAULT_API_URLS
from app.ui.configuration_dialog import ConfigurationDialog


class TestConfigurationDialog(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.load_profiles_patch = patch(
            "app.ui.configuration_dialog.load_equipment_profiles",
            return_value=[],
        )
        self.save_profiles_patcher = patch(
            "app.ui.configuration_dialog.save_equipment_profiles"
        )
        self.load_pdf_settings_patch = patch(
            "app.ui.configuration_dialog.load_pdf_settings",
            return_value={"sky_chart_fov_arcmin": 30.0},
        )
        self.save_pdf_settings_patcher = patch(
            "app.ui.configuration_dialog.save_pdf_settings"
        )
        self.load_profiles_patch.start()
        self.save_profiles_mock = self.save_profiles_patcher.start()
        self.load_pdf_settings_patch.start()
        self.save_pdf_settings_mock = self.save_pdf_settings_patcher.start()

    def tearDown(self):
        self.root.destroy()
        self.load_profiles_patch.stop()
        self.save_profiles_patcher.stop()
        self.load_pdf_settings_patch.stop()
        self.save_pdf_settings_patcher.stop()

    @patch("app.ui.configuration_dialog.load_api_urls", return_value=DEFAULT_API_URLS)
    def test_dialog_has_third_party_api_tab(self, _load_api_urls):
        dialog = ConfigurationDialog(self.root)
        api_section = dialog.tabs.tab("3rd Party APIs")
        heading = next(
            widget
            for widget in api_section.winfo_children()
            if isinstance(widget, ctk.CTkLabel) and widget.cget("text") == "3rd Party APIs"
        )

        self.assertIsInstance(dialog, ctk.CTkToplevel)
        self.assertEqual(heading.cget("text"), "3rd Party APIs")
        dialog.destroy()

    @patch("app.ui.configuration_dialog.load_api_urls", return_value=DEFAULT_API_URLS)
    def test_dialog_has_pdf_skychart_fov_setting(self, _load_api_urls):
        dialog = ConfigurationDialog(self.root)

        self.assertIsNotNone(dialog.tabs.tab("PDF"))
        self.assertEqual(dialog.pdf_sky_chart_fov_entry.get(), "30.0")
        dialog.destroy()

    @patch("app.ui.configuration_dialog.load_api_urls", return_value=DEFAULT_API_URLS)
    @patch("app.ui.configuration_dialog.save_api_urls")
    def test_save_persists_entered_urls(self, save_urls, _load_api_urls):
        dialog = ConfigurationDialog(self.root)
        entered_urls = {
            **DEFAULT_API_URLS,
            "rochester": "https://mirror.example.org/snactive.html",
        }
        entry = dialog.entries["rochester"]
        entry.delete(0, tk.END)
        entry.insert(0, entered_urls["rochester"])
        dialog.pdf_sky_chart_fov_entry.delete(0, tk.END)
        dialog.pdf_sky_chart_fov_entry.insert(0, "45")

        dialog._save()

        save_urls.assert_called_once_with(entered_urls)
        self.save_profiles_mock.assert_called_once_with([])
        self.save_pdf_settings_mock.assert_called_once_with(
            {"sky_chart_fov_arcmin": 45.0}
        )
        self.assertEqual(dialog.result, entered_urls)
        self.assertEqual(
            dialog.pdf_settings_result, {"sky_chart_fov_arcmin": 45.0}
        )

    @patch("app.ui.configuration_dialog.load_api_urls", return_value=DEFAULT_API_URLS)
    @patch("app.ui.configuration_dialog.save_api_urls")
    def test_default_button_resets_only_its_url(self, save_urls, _load_api_urls):
        dialog = ConfigurationDialog(self.root)
        custom_urls = {
            name: f"https://mirror.example.org/{name}"
            for name, _label in dialog.URL_FIELDS
        }
        for name, value in custom_urls.items():
            dialog.entries[name].delete(0, tk.END)
            dialog.entries[name].insert(0, value)

        dialog.default_buttons["simbad"].invoke()

        self.assertEqual(dialog.entries["simbad"].get(), DEFAULT_API_URLS["simbad"])
        self.assertEqual(dialog.entries["rochester"].get(), custom_urls["rochester"])
        self.assertEqual(len(dialog.default_buttons), len(dialog.URL_FIELDS))
        save_urls.assert_not_called()
        dialog.destroy()

    @patch("app.ui.configuration_dialog.load_api_urls", return_value=DEFAULT_API_URLS)
    @patch("app.ui.configuration_dialog.save_api_urls")
    def test_cancel_does_not_save_urls(self, save_urls, _load_api_urls):
        dialog = ConfigurationDialog(self.root)
        button_frame = dialog.winfo_children()[-1]
        cancel_button = next(
            widget
            for widget in button_frame.winfo_children()
            if isinstance(widget, ctk.CTkButton) and widget.cget("text") == "Cancel"
        )

        cancel_button.invoke()

        save_urls.assert_not_called()
        self.save_profiles_mock.assert_not_called()
        self.save_pdf_settings_mock.assert_not_called()
        self.assertFalse(dialog.winfo_exists())

    @patch("app.ui.configuration_dialog.load_api_urls", return_value=DEFAULT_API_URLS)
    @patch("app.ui.configuration_dialog.save_api_urls")
    def test_equipment_tab_adds_and_persists_paired_profile(self, _save_urls, _load_api_urls):
        dialog = ConfigurationDialog(self.root)
        values = {
            "name": "Wide field",
            "telescope_name": "Telescope",
            "aperture_mm": "200",
            "focal_length_mm": "800",
            "camera_name": "Camera",
            "pixel_size_um": "3.76",
            "sensor_width_px": "6000",
            "sensor_height_px": "4000",
        }
        for field_name, value in values.items():
            dialog.profile_fields[field_name].insert(0, value)

        dialog._save_profile()
        dialog._save()

        profiles = self.save_profiles_mock.call_args.args[0]
        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0].name, "Wide field")
        self.assertEqual(dialog.equipment_profiles_result, profiles)


if __name__ == "__main__":
    unittest.main()
