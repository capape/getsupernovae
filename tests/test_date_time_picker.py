"""Tests for the observation date/time picker dialog."""

import os
import sys
import tkinter as tk
import unittest
from datetime import date

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.ui.date_time_picker import DateTimePickerDialog


class TestDateTimePickerDialog(unittest.TestCase):
    """Test date and 24-hour time selection."""

    def setUp(self):
        self.root = tk.Tk()

    def tearDown(self):
        self.root.destroy()

    def test_apply_returns_iso_date_and_padded_24_hour_time(self):
        dialog = DateTimePickerDialog(self.root, date(2026, 12, 19), "22:30")
        dialog._select_day(date(2026, 12, 20))
        dialog.hour_var.set("3")
        dialog.minute_var.set("5")

        dialog.apply()

        self.assertEqual(dialog.result, ("2026-12-20", "03:05"))

    def test_cancel_does_not_return_a_selection(self):
        dialog = DateTimePickerDialog(self.root, date(2026, 12, 19), "22:30")

        dialog.cancel()

        self.assertIsNone(dialog.result)

    def test_minute_options_are_in_five_minute_increments(self):
        dialog = DateTimePickerDialog(self.root, date(2026, 12, 19), "22:30")

        self.assertEqual(
            list(dialog.minute_menu.cget("values")),
            [f"{minute:02d}" for minute in range(0, 60, 5)],
        )

        dialog.cancel()

    def test_month_navigation_handles_year_boundaries(self):
        dialog = DateTimePickerDialog(self.root, date(2026, 12, 19), "22:30")

        dialog._shift_month(1)
        self.assertEqual((dialog.displayed_year, dialog.displayed_month), (2027, 1))

        dialog._shift_month(-2)
        self.assertEqual((dialog.displayed_year, dialog.displayed_month), (2026, 11))

        dialog.cancel()


if __name__ == "__main__":
    unittest.main()
