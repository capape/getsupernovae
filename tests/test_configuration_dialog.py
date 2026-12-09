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

    def tearDown(self):
        self.root.destroy()

    @patch("app.ui.configuration_dialog.load_api_urls", return_value=DEFAULT_API_URLS)
    def test_dialog_has_third_party_api_tab(self, _load_api_urls):
        dialog = ConfigurationDialog(self.root)
        api_section = dialog.winfo_children()[0]
        heading = next(
            widget
            for widget in api_section.winfo_children()
            if isinstance(widget, ctk.CTkLabel) and widget.cget("text") == "3rd Party APIs"
        )

        self.assertIsInstance(dialog, ctk.CTkToplevel)
        self.assertEqual(heading.cget("text"), "3rd Party APIs")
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

        dialog._save()

        save_urls.assert_called_once_with(entered_urls)
        self.assertEqual(dialog.result, entered_urls)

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
        button_frame = dialog.winfo_children()[1]
        cancel_button = next(
            widget
            for widget in button_frame.winfo_children()
            if isinstance(widget, ctk.CTkButton) and widget.cget("text") == "Cancel"
        )

        cancel_button.invoke()

        save_urls.assert_not_called()
        self.assertFalse(dialog.winfo_exists())


if __name__ == "__main__":
    unittest.main()
